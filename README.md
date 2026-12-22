# skill-optimizer

Audit a skill's token cost before deciding whether to automate anything. Best for recurring, tool-heavy workflows. For short or infrequent tasks, a smaller instruction file or no change may be the best answer.

## Install

```
/plugin install skill-optimizer --marketplace necromancer124/skill-optimizer
```

Start a new session, then say **optimize <skill>** (builds scripts and slims the skill, asks before committing) or **audit <skill>** (read-only report).

## Try the local version

From the extracted repository with Claude Code installed:

```sh
claude --plugin-dir ./plugins/skill-optimizer
```

Ask: **Audit my deploy skill without changing files or reading session history.** For a deeper review, specify a project and authorized Claude Code logs. Ask for implementation separately. Commits, publishing and installation require permission.

## Run the checks directly

Python 3.9+, standard library only. From `plugins/skill-optimizer/skills/skill-optimizer`, substitute paths to your own skill and logs:

```sh
python scripts/skill_cost.py .
python scripts/stats.py first.jsonl second.jsonl --turns 1
python scripts/repeats.py first.jsonl second.jsonl --turns 1
python scripts/compare.py --before first.jsonl --after second.jsonl --turns 1
```

`--turns 1` selects the first user request, not the first model call. Other agents need compatible JSONL with usage for runtime analysis. `sessions.py` searches mentions, not verified invocations. Review only authorized project logs. Scripts run locally but agent-visible output may reach your model provider. `repeats.py` hides code previews unless you request `--show N`. Treat filenames and command shapes as sensitive too.

## Reduce input instead of just measuring it

From the same skill folder, use a version-controlled copy of the target:

```sh
python scripts/defer.py TARGET
python scripts/defer.py TARGET --section "Examples" --when "For worked examples"
python scripts/defer.py TARGET --section "Examples" --when "For worked examples" --apply
python scripts/skill_cost.py TARGET --brief
```

Text that only people need (why a rule exists, history, ideas) can leave SKILL.md completely:

```sh
python scripts/human_notes.py TARGET --setup
python scripts/human_notes.py TARGET --add "History" --text "First version."
python scripts/human_notes.py TARGET --move "Background"
python scripts/human_notes.py TARGET --move "Background" --apply
```

This keeps it in `HUMAN_NOTES.md`, and one line in SKILL.md tells agents not to read that file. `--setup` and `--add` write directly; `--move` is a preview without `--apply`.

With `defer.py`, only `--apply` edits the target. It replaces a unique `##` section with a conditional pointer and writes the original section to a new reference. Review the diff and relative links; use simple Markdown, not nested containers. Keep mandatory rules inline. Restore the original and remove the new reference if either task path regresses. Use `--brief` for counts and warnings without inventory. Only use `--check-help` on trusted targets: it executes scripts.

To reproduce the text benchmark from repository root run `uv run --with tiktoken python benchmark.py PATH_TO_CLAPCODE_SKILL_MD` using [this source](https://github.com/necromancer124/clapcode/blob/3ac4616b05c7fdf04639be52db94d69a1fbd9857/plugins/clapcode/skills/clapcode/SKILL.md). It edits a temporary copy. Counts use o200k_base, not Claude billing or session totals. Include extra tool calls when evaluating real tasks.

## What the numbers mean

- `skill_cost.py`: rough text footprint, not usage. Hosts can truncate descriptions or load files differently.
- `stats.py`: recorded usage plus estimated attribution. Weighted units assume input 1, output 5, cache read 0.1 and write 1.25. They are not dollar prices.
- `estimate.py`: what-if scenario assuming all repeated code is replaceable. Retention, cache behavior and avoided steps are uncertain. Parallel commands share one context charge.
- `compare.py`: compares average weighted usage. Match tasks, model, cache conditions and output quality first. A 5% threshold is a rule of thumb, not a confidence interval.

The original [clapcode](https://github.com/necromancer124/clapcode) example reported **7.9% more** weighted tokens on one short before/after pair. The **11% saving** on a 260-call project was a projection, not an observed improvement. Neither establishes typical savings.

## Development

Install `requirements-dev.txt` for tests, then run `python -m unittest discover -s tests -v` from the repository root. Tests generate synthetic transcripts in temporary directories. Do not store transcripts in the repository.
