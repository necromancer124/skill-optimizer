"""Find code the agent keeps writing by hand: the best candidates for ready-made scripts.

    python repeats.py <session> <session> ... [--min 2] [--threshold 0.35] [--show 3]

Collects every piece of code the agent wrote (Write/Edit content, shell heredocs, inline scripts,
long one-off commands), groups pieces that do the same job (shared identifier shingles, Jaccard
similarity), and ranks groups by the tokens spent writing them. A group that appears in several
sessions, or several times in one long session, is a strong candidate for a script.
Also counts recurring shell command shapes (e.g. "ffmpeg -i * -filter_complex *").
Code previews are off by default. --show N may expose sensitive code.
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _transcripts import Session, code_chunks, est_tokens, resolve  # noqa: E402

WORD = re.compile(r'[A-Za-z_][A-Za-z0-9_]{2,}')
STOP = set('the and for not with from import def return self true false none null const let var function '
           'print json path open str int float len range list dict else elif while this new'.split())


def shingles(code, k=3):
    words = [w.lower() for w in WORD.findall(code) if w.lower() not in STOP]
    return {' '.join(words[i:i + k]) for i in range(max(0, len(words) - k + 1))}


def jaccard(a, b):
    return len(a & b) / max(1, len(a | b))


TRIVIAL = set('cd ls echo cat head tail grep mkdir rm cp mv sed find wc sleep pwd true export set for do done if then fi '
              'test while printf touch which where date sort uniq cut tr xargs tee type dir'.split())


def command_shapes(cmd):
    """'cd x && ffmpeg -v error -i a.mp4 -vf scale=640:-2 out.png | tail -1' -> ['ffmpeg -v -i -vf']"""
    cmd = re.sub(r'<<-?\s*[\'"]?(\w+)[\'"]?.*?\n\s*\1\b', '', cmd, flags=re.S)
    out = []
    for part in re.split(r'&&|\|\||;|\||\n', cmd):
        toks = re.findall(r'\S+', part.strip())
        while toks and re.match(r'^\w+=', toks[0]):
            toks = toks[1:]
        if not toks:
            continue
        prog = toks[0].strip('"\'').replace('\\', '/').rsplit('/', 1)[-1].lower()
        if prog in TRIVIAL or not re.match(r'^[\w.+-]+$', prog):
            continue
        if prog.startswith(('python', 'node', 'py')) and len(toks) > 1 and re.search(r'\.(py|js|mjs)["\']?$', toks[1]):
            prog = toks[1].strip('"\'').replace('\\', '/').rsplit('/', 1)[-1]   # the script is the program
            toks = toks[1:]
        sub = [toks[1]] if len(toks) > 1 and re.match(r'^[a-z][a-z-]+$', toks[1]) else []
        flags = [t.split('=')[0] for t in toks[1:] if re.match(r'^--?[A-Za-z]', t)][:6]
        if flags or sub:
            out.append(' '.join([prog] + sub + flags))
    return out


def analyze(sessions, min_tokens=60, threshold=0.35):
    """-> pieces, groups ({'sh', 'items'}), shape_runs {shape: n}, shape_sessions {shape: {ids}}"""
    pieces, shape_runs, shape_sessions = [], {}, {}
    for s in sessions:
        for c in code_chunks(s):
            t = est_tokens(c['code'])
            if t >= min_tokens:
                pieces.append(dict(c, session=s.id[:8], tokens=t, sh=shingles(c['code'])))
        for u in s.tool_uses:
            if u['name'] in ('Bash', 'PowerShell'):
                for shape in command_shapes(u['input'].get('command', '')):
                    shape_runs[shape] = shape_runs.get(shape, 0) + 1
                    shape_sessions.setdefault(shape, set()).add(s.id[:8])

    groups = []
    for pc in sorted(pieces, key=lambda x: -x['tokens']):
        best, score = None, 0.0
        for g in groups:
            j = jaccard(pc['sh'], g['sh'])
            if j > score:
                best, score = g, j
        if best is not None and score >= threshold:
            best['items'].append(pc)
            best['sh'] |= pc['sh']
        else:
            groups.append({'sh': set(pc['sh']), 'items': [pc]})

    return pieces, groups, shape_runs, shape_sessions


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('sessions', nargs='+', help='Session ids or .jsonl files')
    p.add_argument('--min', type=int, default=2, help='Smallest group to report (default 2)')
    p.add_argument('--min-tokens', type=int, default=60, help='Ignore pieces smaller than this (default 60)')
    p.add_argument('--threshold', type=float, default=0.35, help='Similarity to join a group (default 0.35)')
    p.add_argument('--show', type=int, default=0, help='Preview lines per group (default none)')
    p.add_argument('--turns', type=int, help='Only the first N user requests of each session')
    p.add_argument('--top', type=int, default=12)
    a = p.parse_args(argv)

    if a.show < 0 or (a.turns is not None and a.turns < 1):
        p.error('Use nonnegative --show and positive --turns')
    sessions = [Session(resolve(x), a.turns) for x in a.sessions]
    pieces, groups, shape_runs, shape_sessions = analyze(sessions, a.min_tokens, a.threshold)
    out = []
    for g in groups:
        items = g['items']
        if len(items) < a.min:
            continue
        sessions = sorted({i['session'] for i in items})
        lead = items[0]
        preview = [ln.strip()[:100] for ln in lead['code'].splitlines() if ln.strip()][:a.show]
        out.append({'times_written': len(items), 'sessions': sessions, 'tokens_spent': sum(i['tokens'] for i in items),
                    'files': sorted({i['file'] for i in items if i['file']})[:6],
                    'kinds': sorted({i['kind'] for i in items}),
                    'key_words': [w for w, _ in Counter(w for i in items for w in WORD.findall(i['code'])
                                                        if w.lower() not in STOP).most_common(10)],
                    'preview': preview})
    out.sort(key=lambda g: (-len(g['sessions']), -g['tokens_spent']))
    cmds = [{'shape': k, 'runs': n, 'sessions': len(shape_sessions[k])} for k, n in shape_runs.items() if n >= 3]
    cmds.sort(key=lambda c: -c['runs'])
    total = sum(pc['tokens'] for pc in pieces)
    print(json.dumps({'pieces': len(pieces), 'tokens_written': total,
                      'repeated_tokens': sum(g['tokens_spent'] for g in out),
                      'groups': out[:a.top], 'command_shapes': cmds[:a.top]}, indent=1, ensure_ascii=False))


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    main()
