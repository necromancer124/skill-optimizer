"""Where did one session's tokens go? One compact JSON report per transcript.

    python stats.py <session-id or file.jsonl> [more ...] [--top 8]

Reports, per session:
  tokens      input / output / cache_read / cache_write, and "weighted" (input-token equivalents:
              cache read 0.1x, cache write 1.25x, output 5x) to compare runs fairly
  model_calls every call re-reads the whole conversation, so calls x context size drives cache_read
  tools       tool calls by name, scripts run (python x.py ...), images that entered the context
  written     code the agent wrote itself (files, heredocs, inline scripts) with estimated tokens
  heavy       the tool results that cost most: their size x the number of later calls that re-read them
Token counts for written code and results are estimates (about 4 characters per token).
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _transcripts import Session, code_chunks, est_tokens, resolve, scripts_run, weighted  # noqa: E402


def summary(u):
    i = u['input']
    if u['name'] in ('Bash', 'PowerShell'):
        return (i.get('description') or i.get('command', ''))[:90]
    for k in ('file_path', 'path', 'url', 'pattern', 'query', 'description'):
        if i.get(k):
            return str(i[k]).replace('\\', '/')[-90:]
    return ''


def report(session, top=8):
    usage = session.usage()
    calls = len(session.steps)
    names, images = {}, session.user_images
    heavy = []
    for u in session.tool_uses:
        names[u['name']] = names.get(u['name'], 0) + 1
        r = session.results.get(u['id'])
        if not r:
            continue
        images += r['images']
        tok = est_tokens('x' * r['chars']) + r['images'] * 1500   # an image is roughly 1-2k tokens
        later = max(0, calls - r['step'])
        heavy.append({'tool': u['name'], 'what': summary(u), 'tokens': tok, 'images': r['images'],
                      'later_calls': later, 'carried': tok * later})
    heavy.sort(key=lambda h: h['carried'], reverse=True)
    written, by_file = 0, {}
    for c in code_chunks(session):
        t = est_tokens(c['code'])
        written += t
        key = c['file'] or '(%s)' % c['kind']
        by_file[key] = by_file.get(key, 0) + t
    return {
        'session': session.id, 'folder': session.cwd, 'model': session.model, 'user_requests': session.turns,
        'time': [session.first, session.last], 'model_calls': calls,
        'tokens': dict(usage, weighted=weighted(usage)),
        'avg_context_per_call': int((usage['cache_read'] + usage['cache_write'] + usage['input']) / max(1, calls)),
        'tool_calls': sum(names.values()), 'tools': dict(sorted(names.items(), key=lambda x: -x[1])),
        'scripts_run': scripts_run(session), 'images_in_context': images,
        'written_tokens': written, 'output_share_written': round(written / max(1, usage['output']), 2),
        'written': dict(sorted(by_file.items(), key=lambda x: -x[1])[:top]),
        'heavy': heavy[:top],
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('sessions', nargs='+', help='Session ids or .jsonl files')
    p.add_argument('--turns', type=int, help='Only the first N user requests of each session (one task out of a longer session)')
    p.add_argument('--top', type=int, default=8, help='How many written files and heavy results to list')
    a = p.parse_args(argv)
    out = [report(Session(resolve(s), a.turns), a.top) for s in a.sessions]
    print(json.dumps(out[0] if len(out) == 1 else out, indent=1, ensure_ascii=False))


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    main()
