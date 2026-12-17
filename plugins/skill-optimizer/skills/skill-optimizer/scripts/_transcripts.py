"""Read Claude Code session transcripts (JSONL) into simple records. Local files only; nothing is sent.

Claude Code keeps one JSONL file per session under ~/.claude/projects/<folder>/<session-id>.jsonl.
Other agents' logs work too if they can be converted to the same shape (see references/ab-test.md).
"""
import json
import re
from pathlib import Path

PROJECTS = Path.home() / '.claude' / 'projects'
CHARS_PER_TOKEN = 4.0   # rough; non-Latin text and code with many symbols use more tokens per char


def est_tokens(text):
    return int(len(text or '') / CHARS_PER_TOKEN + 0.5)


def resolve(spec):
    """A path to a .jsonl, or a session id (or its first 8+ characters) found under ~/.claude/projects."""
    p = Path(spec).expanduser()
    if p.is_file():
        return p
    if re.fullmatch(r'[0-9a-f-]{8,36}', spec):
        hits = sorted(PROJECTS.glob('*/%s*.jsonl' % spec))
        if len(hits) == 1:
            return hits[0]
        if len(hits) > 1:
            raise SystemExit('Session id %s is ambiguous: %d matches' % (spec, len(hits)))
    raise SystemExit('No transcript found for %r (give a .jsonl path or a session id)' % spec)


def _text_of(content):
    if isinstance(content, str):
        return content, 0
    text, images = [], 0
    for c in content or []:
        if not isinstance(c, dict):
            continue
        if c.get('type') == 'text':
            text.append(c.get('text', ''))
        elif c.get('type') == 'image':
            images += 1
        elif c.get('type') == 'tool_result':
            t, i = _text_of(c.get('content'))
            text.append(t)
            images += i
    return '\n'.join(text), images


class Session:
    """steps: one per model API call, in order: {usage, tool_uses:[...], text_chars}
    tool_uses: {id, name, input, step}; results: tool_use_id -> {chars, images}."""

    def __init__(self, path, turns=None):
        """turns: keep only the first N user requests (to cut a long session down to one task)."""
        self.path = Path(path)
        self.turns = 0
        self.id = self.path.stem
        self.steps, self.results, self.cwd, self.model, self.first, self.last = [], {}, None, None, None, None
        self.user_images = 0
        by_id = {}
        for line in self.path.open(encoding='utf-8', errors='replace'):
            try:
                e = json.loads(line)
            except ValueError:
                continue
            ts = e.get('timestamp')
            if ts:
                self.first = self.first or ts
                self.last = ts
            self.cwd = self.cwd or e.get('cwd')
            m = e.get('message')
            if not isinstance(m, dict):
                continue
            if e.get('type') == 'assistant':
                mid = m.get('id') or len(self.steps)
                step = by_id.get(mid)
                if step is None:   # one API call can be split over several JSONL lines
                    step = {'usage': m.get('usage') or {}, 'tool_uses': [], 'text_chars': 0}
                    by_id[mid] = step
                    self.steps.append(step)
                    self.model = self.model or m.get('model')
                for c in m.get('content') or []:
                    if not isinstance(c, dict):
                        continue
                    if c.get('type') == 'tool_use':
                        step['tool_uses'].append({'id': c.get('id'), 'name': c.get('name'), 'input': c.get('input') or {},
                                                  'step': self.steps.index(step)})
                    elif c.get('type') == 'text':
                        step['text_chars'] += len(c.get('text', ''))
            elif e.get('type') == 'user':
                content = m.get('content')
                is_prompt = isinstance(content, str) or (isinstance(content, list) and any(
                    isinstance(c, dict) and c.get('type') == 'text' for c in content) and not any(
                    isinstance(c, dict) and c.get('type') == 'tool_result' for c in content))
                if is_prompt and not e.get('isMeta') and not e.get('isSidechain'):
                    self.turns += 1
                    if turns and self.turns > turns:
                        self.turns -= 1
                        break
                if isinstance(content, list):
                    for c in content:
                        if isinstance(c, dict) and c.get('type') == 'tool_result':
                            t, i = _text_of(c.get('content'))
                            self.results[c.get('tool_use_id')] = {'chars': len(t), 'images': i, 'step': len(self.steps)}
                        elif isinstance(c, dict) and c.get('type') == 'image':
                            self.user_images += 1

    @property
    def tool_uses(self):
        return [u for s in self.steps for u in s['tool_uses']]

    def usage(self):
        tot = {'input': 0, 'output': 0, 'cache_read': 0, 'cache_write': 0}
        for s in self.steps:
            u = s['usage']
            tot['input'] += u.get('input_tokens', 0) or 0
            tot['output'] += u.get('output_tokens', 0) or 0
            tot['cache_read'] += u.get('cache_read_input_tokens', 0) or 0
            tot['cache_write'] += u.get('cache_creation_input_tokens', 0) or 0
        return tot


# Relative price weights in "input-token equivalents" (typical Anthropic ratios: cache read 0.1x,
# cache write 1.25x, output 5x of input). Used only to compare runs, never as a bill.
WEIGHTS = {'input': 1.0, 'cache_read': 0.1, 'cache_write': 1.25, 'output': 5.0}


def weighted(usage):
    return int(sum(usage[k] * w for k, w in WEIGHTS.items()))


HEREDOC = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n(.*?)\n\s*\1\b", re.S)


def code_chunks(session):
    """Code the agent wrote itself: Write/Edit content, heredoc bodies and long inline scripts in shell calls."""
    out = []
    for u in session.tool_uses:
        i, name = u['input'], u['name'] or ''
        if name in ('Write', 'Edit', 'MultiEdit', 'NotebookEdit'):
            body = i.get('content') or i.get('new_string') or i.get('new_source') or ''
            if not body and isinstance(i.get('edits'), list):
                body = '\n'.join(e.get('new_string', '') for e in i['edits'])
            f = str(i.get('file_path') or i.get('notebook_path') or '').replace('\\', '/').rsplit('/', 1)[-1]
            out.append({'kind': name.lower(), 'file': f, 'code': body, 'step': u['step']})
        elif name in ('Bash', 'PowerShell'):
            cmd = i.get('command', '')
            bodies = [m.group(2) for m in HEREDOC.finditer(cmd)]
            for b in bodies:
                out.append({'kind': 'heredoc', 'file': '', 'code': b, 'step': u['step']})
            inline = re.findall(r"(?:python[0-9.]*|node)\s+-c\s+(['\"])(.+?)\1", cmd, re.S)
            for _, b in inline:
                if len(b) > 120:
                    out.append({'kind': 'inline', 'file': '', 'code': b, 'step': u['step']})
            rest = HEREDOC.sub('', cmd)
            if len(rest) > 300 and not bodies:
                out.append({'kind': 'command', 'file': '', 'code': rest, 'step': u['step']})
    return out


def scripts_run(session):
    """Which scripts the agent ran (python foo.py, node bar.js, bash x.sh), counted by file name."""
    counts = {}
    for u in session.tool_uses:
        if u['name'] in ('Bash', 'PowerShell'):
            for m in re.finditer(r'(?:python[0-9.]*|py|node|bash|sh)\s+(?:-\w+\s+)*["\']?([^\s"\']+\.(?:py|js|mjs|sh))', u['input'].get('command', '')):
                n = m.group(1).replace('\\', '/').rsplit('/', 1)[-1]
                counts[n] = counts.get(n, 0) + 1
    return counts
