# A/B test protocol

Prove an optimization with two real runs of the same task: the skill before and after.

## Set up
1. Make two empty folders side by side, for example `abtest/before` and `abtest/after`.
2. Copy the old version of the skill folder into `before/skill/` (for a git repo: `git archive <old-ref> <path-to-skill> | tar -x`) and the new one into `after/skill/`.
3. Write one `TASK.md` and copy it into both folders. Use a **new** task, not one from the sessions you measured, that exercises what the tools cover. Say:
   - use only the skill in `skill/`, not an installed copy, and do not read outside this folder;
   - the brief is approved, build without waiting (so neither run stalls on a question);
   - deliver specific files and a `REPORT.md` listing hand-written helpers, tools used and renders or runs.
4. Start two **fresh** sessions on the **same model**, one per folder, at the same time, with the same short prompt. In Claude Code these can be two new sessions; any agent that writes a transcript works.

## Measure
- `python scripts/compare.py --before <before-session> --after <after-session> --turns 1`
  (`--turns 1` keeps only the first request, in case someone gave a session more work afterwards).
- Also check both outputs against the task: a cheaper run that skipped work is not a win.
- `--noise` (default 5%) is the margin called a tie. One run per side varies by about that much; for a claim,
  run two or three per side and pass them all: `--before a1 a2 --after b1 b2`.

## Report
The table from `compare.py`, the verdict line, one line on output quality per side, and the reason for the result
(which tools were used, what the after-run still wrote by hand, whether SKILL.md growth ate the saving).

## Other agents
`_transcripts.py` reads Claude Code JSONL: lines with `type` `assistant` (message with `id`, `content` and `usage`)
and `user` (tool results). Logs from other agents can be converted to that shape. Without token usage only the
call, tool, image and written-code numbers are meaningful.
