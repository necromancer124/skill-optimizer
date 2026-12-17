"""Compare a "before" and an "after" run (the A/B test) and say plainly whether it saved anything.

    python compare.py --before <old-session> --after <new-session> [--md report.md]
    python compare.py --before a1 a2 --after b1 b2          # several runs each: averages are compared

Prints a Markdown table: weighted tokens, each token type, model calls, tool calls, images,
hand-written code. Changes under the noise margin (--noise, default 5%) are called a tie.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _transcripts import Session, resolve  # noqa: E402
from stats import report  # noqa: E402

ROWS = [('Weighted tokens (input-equivalent)', lambda r: r['tokens']['weighted']),
        ('Output tokens', lambda r: r['tokens']['output']),
        ('Cache reads', lambda r: r['tokens']['cache_read']),
        ('Cache writes', lambda r: r['tokens']['cache_write']),
        ('Model calls', lambda r: r['model_calls']),
        ('Tool calls', lambda r: r['tool_calls']),
        ('Images in context', lambda r: r['images_in_context']),
        ('Hand-written code (est. tokens)', lambda r: r['written_tokens'])]


def avg(reports, f):
    return sum(f(r) for r in reports) / len(reports)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--before', nargs='+', required=True)
    p.add_argument('--after', nargs='+', required=True)
    p.add_argument('--turns', type=int, help='Only the first N user requests of each session')
    p.add_argument('--noise', type=float, default=0.05, help='Relative change treated as a tie (default 0.05)')
    p.add_argument('--md', help='Also write the table to this Markdown file')
    a = p.parse_args(argv)
    if not 0 <= a.noise <= 1 or (a.turns is not None and a.turns < 1):
        p.error('Use --noise in [0,1] and positive --turns')
    sessions = [Session(resolve(spec), a.turns) for spec in a.before + a.after]
    if any(not s.steps or any(not step['usage'] for step in s.steps) for s in sessions):
        p.error('Missing usage: supply complete transcripts for both runs')
    if len({s.path.resolve() for s in sessions}) != len(sessions):
        p.error('Use distinct runs')
    reports = [report(s) for s in sessions]
    if any(r['tokens']['weighted'] <= 0 for r in reports):
        p.error('Missing positive token usage')
    before, after = reports[:len(a.before)], reports[len(a.before):]
    lines = ['| | Before | After | Change |', '| --- | ---: | ---: | ---: |']
    data = {}
    for name, f in ROWS:
        b, c = avg(before, f), avg(after, f)
        ch = (c - b) / b if b else 0.0
        data[name] = {'before': b, 'after': c, 'change': round(ch, 3)}
        lines.append('| %s | %s | %s | %+.1f%% |' % (name, format(round(b), ','), format(round(c), ','), ch * 100))
    w = data['Weighted tokens (input-equivalent)']['change']
    if w == 0 or abs(w) < a.noise:
        verdict = 'Tie: weighted tokens changed %+.1f%%, inside the %.0f%% noise margin.' % (w * 100, a.noise * 100)
    elif w < 0:
        verdict = 'Saved: weighted tokens down %.1f%%.' % (-w * 100)
    else:
        verdict = 'Worse: weighted tokens up %.1f%%.' % (w * 100)
    if len(before) == 1 or len(after) == 1:
        verdict += ' One run per side: repeat the test before trusting a small difference.'
    md = '\n'.join(lines) + '\n\n' + verdict + '\n'
    if a.md:
        Path(a.md).write_text(md, encoding='utf-8')
    print(md)
    print(json.dumps({'verdict': verdict, 'rows': data, 'runs': [len(before), len(after)]}, indent=1))


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    main()
