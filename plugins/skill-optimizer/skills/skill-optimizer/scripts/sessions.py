"""Find the Claude Code sessions that used a skill (or mention any text), newest first.

    python sessions.py clapcode                 # sessions whose transcript mentions "clapcode"
    python sessions.py clapcode --days 30 --limit 10
    python sessions.py --dir ~/.claude/projects/<folder> render.py

Prints JSON: session id, file, folder, first/last time, size, model calls and how many times the text appears.
Reads local transcript files only.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _transcripts import PROJECTS, Session  # noqa: E402


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('text', help='Text to look for (a skill name, a script name, a plugin path)')
    p.add_argument('--dir', default=str(PROJECTS), help='Folder of transcripts (default ~/.claude/projects)')
    p.add_argument('--days', type=float, default=90, help='Only files changed in the last N days (default 90)')
    p.add_argument('--limit', type=int, default=20)
    p.add_argument('--min-hits', type=int, default=3, help='Skip sessions that only mention the text in passing (default 3)')
    a = p.parse_args(argv)
    root = Path(a.dir).expanduser()
    cutoff = time.time() - a.days * 86400
    files = [f for f in root.rglob('*.jsonl') if f.stat().st_mtime >= cutoff and 'subagents' not in f.parts]
    files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
    needle = a.text.lower().encode()
    found = []
    for f in files:
        data = f.read_bytes().lower()
        hits = data.count(needle)
        if hits < a.min_hits:
            continue
        s = Session(f)
        found.append({'session': s.id, 'file': str(f), 'folder': s.cwd, 'first': s.first, 'last': s.last,
                      'mb': round(os.path.getsize(f) / 1e6, 2), 'model_calls': len(s.steps), 'hits': hits})
        if len(found) >= a.limit:
            break
    print(json.dumps({'text': a.text, 'searched': len(files), 'sessions': found}, indent=1, ensure_ascii=False))


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    main()
