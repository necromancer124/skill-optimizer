"""Rough saving estimate without running an A/B test: replay the measured sessions as if the new tools existed.

    python estimate.py <session> <session> ...                         # what could be saved, by source
    python estimate.py <ids...> --covers "ffmpeg,ffprobe,python -c" --images 0.5 \
        --skill path/to/new-skill --against path/to/old-skill

Rules (fixed and printed with the result, so the estimate can be checked):
  repeated code   every piece in a group written 2+ times becomes one tool call of ~50 tokens:
                  saves its output tokens (x5) and its stay in context for every later call (x0.1)
  covered chores  each shell command whose shape matches --covers, and recurs at least --min-runs
                  times in that session (a chore, not a one-off), saves --merge of a model call
                  (default 0.5: half of those steps disappear), i.e. that call's context re-read (x0.1)
  images          --images is the share of images a tool makes unnecessary (default 0): each saves
                  ~1500 tokens written to cache (x1.25) and re-read by every later call (x0.1)
  skill growth    with --skill/--against, the extra SKILL.md tokens cost x1.25 once plus x0.1 per call,
                  and each new tool's --help text (read once when first used) costs x1.25 plus x0.1
                  for half the calls
Weights are input-token equivalents. This is a scenario, not a calibrated prediction.
Parallel commands share one context charge. Validate with matched runs and compare.py.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _transcripts import WEIGHTS, Session, resolve, weighted  # noqa: E402
from repeats import analyze, command_shapes  # noqa: E402

CALL_COST = 50       # tokens to call a ready-made tool instead of writing the code
IMAGE_TOKENS = 1500


def step_context(step):
    u = step['usage']
    return (u.get('cache_read_input_tokens', 0) or 0) * WEIGHTS['cache_read'] + (u.get('input_tokens', 0) or 0)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('sessions', nargs='+', help='Session ids or .jsonl files (the evidence you measured)')
    p.add_argument('--turns', type=int, help='Only the first N user requests of each session')
    p.add_argument('--covers', default='', help='Comma-separated command-shape fragments the new tools replace, e.g. "ffmpeg,ffprobe"')
    p.add_argument('--merge', type=float, default=0.5, help='Share of covered command steps that disappear (default 0.5)')
    p.add_argument('--min-runs', type=int, default=3, help='A command shape counts as a chore from this many runs per session (default 3)')
    p.add_argument('--images', type=float, default=0.0, help='Share of images in context that the tools make unnecessary (0-1)')
    p.add_argument('--skill', help='New skill folder (to charge the SKILL.md growth)')
    p.add_argument('--against', help='Old skill folder')
    a = p.parse_args(argv)

    sessions = [Session(resolve(s), a.turns) for s in a.sessions]
    pieces, groups, shape_runs, _ = analyze(sessions)
    repeated = {}   # session id -> list of pieces that belong to a repeated group
    for g in groups:
        if len(g['items']) >= 2:
            for it in g['items']:
                repeated.setdefault(it['session'], []).append(it)
    covers = [c.strip().lower() for c in a.covers.split(',') if c.strip()]
    growth, help_tokens = 0, 0
    if a.skill and a.against:
        import ast
        from _transcripts import est_tokens
        from skill_cost import measure
        new, old = measure(a.skill), measure(a.against)
        growth = new['on_use'] - old['on_use']
        for name in set(new['tools']) - set(old['tools']):
            try:
                doc = ast.get_docstring(ast.parse((Path(a.skill) / 'scripts' / name).read_text(encoding='utf-8'))) or ''
            except (OSError, SyntaxError):
                doc = ''
            help_tokens += est_tokens(doc) + 150   # docstring plus argparse option list

    rows, total_before, total_saved = [], 0, 0
    for s in sessions:
        calls = len(s.steps)
        before = weighted(s.usage())
        # 1. repeated code
        code = 0.0
        for it in repeated.get(s.id[:8], []):
            kept = max(0, it['tokens'] - CALL_COST)
            code += kept * WEIGHTS['output'] + kept * max(0, calls - it['step']) * WEIGHTS['cache_read']
        # 2. covered chores
        chores, n_cov = 0.0, 0
        if covers:
            hits, runs = [], {}
            for u in s.tool_uses:
                if u['name'] in ('Bash', 'PowerShell'):
                    mine = [sh for sh in command_shapes(u['input'].get('command', '')) if any(c in sh.lower() for c in covers)]
                    for sh in mine:
                        runs[sh] = runs.get(sh, 0) + 1
                    if mine:
                        hits.append((u, mine))
            covered_steps = set()
            for u, mine in hits:
                if any(runs[sh] >= a.min_runs for sh in mine):
                    n_cov += 1
                    covered_steps.add(u['step'])
            chores = a.merge * sum(step_context(s.steps[i]) for i in covered_steps)
        # 3. images
        imgs = 0.0
        if a.images:
            for u in s.tool_uses:
                r = s.results.get(u['id'])
                if r and r['images']:
                    later = max(0, calls - r['step'])
                    imgs += a.images * r['images'] * IMAGE_TOKENS * (WEIGHTS['cache_write'] + later * WEIGHTS['cache_read'])
        # 4. skill growth
        extra = growth * WEIGHTS['cache_write'] + growth * calls * WEIGHTS['cache_read']
        extra += help_tokens * (WEIGHTS['cache_write'] + calls / 2 * WEIGHTS['cache_read'])
        saved = code + chores + imgs - extra
        rows.append({'session': s.id[:8], 'weighted_before': before, 'model_calls': calls,
                     'saved': {'repeated_code': int(code), 'covered_chores': int(chores), 'covered_commands': n_cov,
                               'images': int(imgs), 'skill_growth': -int(extra)},
                     'estimated_after': int(before - saved), 'change': round(-saved / max(1, before), 3)})
        total_before += before
        total_saved += saved

    ch = -total_saved / max(1, total_before)
    if abs(ch) < 0.05:
        verdict = 'Roughly a tie (%+.0f%%): not worth much on tasks like these.' % (ch * 100)
    elif ch < 0:
        verdict = 'Scenario saving: about %.0f%% under these assumptions, not measured.' % (-ch * 100)
    else:
        verdict = 'Likely worse: about %+.0f%%. The skill grows more than the tools save.' % (ch * 100)
    top = sorted(((k, v) for k, v in shape_runs.items() if v >= 3), key=lambda x: -x[1])[:8]
    print(json.dumps({'verdict': verdict, 'change': round(ch, 3), 'sessions': rows,
                      'assumptions': {'merge': a.merge, 'min_runs': a.min_runs, 'images': a.images, 'covers': covers, 'skill_growth_tokens': growth, 'new_tool_help_tokens': help_tokens,
                                      'call_cost': CALL_COST, 'weights': WEIGHTS},
                      'uncovered_command_shapes': [{'shape': k, 'runs': v} for k, v in top
                                                   if not any(c in k.lower() for c in covers)]},
                     indent=1, ensure_ascii=False))


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    main()
