# What to turn into a tool

Signals from `stats.py` and `repeats.py`, and the tool that usually fixes each.

| Signal | Typical cause | Tool to build |
| --- | --- | --- |
| Same code group written in 2+ sessions | A helper the skill does not ship (joiner, exporter, report builder) | A script that does that job with flags for the parts that changed |
| Same command shape run many times (`ffmpeg -v -y -i -vf`, `ffprobe -show_entries`) | A chore done with raw commands, one step each | One script that runs the whole chore and prints a short JSON result |
| Many images in context; many `Read` calls on PNGs | Checking work by looking at screenshots one by one | A combiner (one contact sheet for many frames) and a text check (read the values or text off the page, no image) |
| Heavy results with high `carried` | Dumping big files or logs early in the session | A summarizer that prints only what is needed, or `--help` text that replaces reading a long reference |
| Many model calls for one change | Render everything, look, fix, render everything again | A tool that redoes only the changed part (render a section, splice it in) |
| Long inline `python -c` / heredoc scripts | Data glue written fresh each time | A small script with clear inputs and outputs |
| `scripts_run` shows a skill script with long flag lists | The agent rebuilds the same invocation | A preset flag or a config file the script reads |

## Good tools
- Do one job end to end, so the agent spends one call, not five.
- Print little: a few lines of JSON with paths, counts and anything that needs checking. Never dump logs on success.
- Explain themselves in `--help` (the module docstring). SKILL.md only lists them.
- Are deterministic, offline and safe to rerun. They never install, upload or delete outside their output folder.
- Fail with one clear line that says what to fix.
- Have a test that runs them on a tiny fixture.

## Do not build
- Anything that replaces the creative or judgment part of the skill (the design, the writing, the choices).
- Logic that only made sense for one project.
- A tool that saves less than it costs to describe in SKILL.md.

## Keep SKILL.md lean
- The SKILL.md body is cached and re-read on every model call after the skill loads. 500 extra tokens × 60 calls is 30k cache reads, plus the cache write.
- Add one table and one rule line. Move long explanations into `references/` and say exactly when to open each one ("read X only when the task is 3D").
- Check with `skill_cost.py --against` before calling it done.

## Notes for people
Text an agent does not need (history, why a rule exists, ideas, status) costs tokens on every use if it sits in SKILL.md.
- `human_notes.py TARGET --setup` creates `HUMAN_NOTES.md` with standard parts and adds one line to SKILL.md telling agents to skip it. It costs tokens only if an agent opens it.
- Fill it for the person in plain words: `--add "What this skill does" --text "..."`. Write only what SKILL.md, the git history or the user supports; leave a part empty rather than guess a reason.
- `--move "<section>"` takes a whole section out of SKILL.md without retyping it. Preview first. If it prints `check_first`, read that section before `--apply`.
- Never move triggers, approvals, safety rules or required checks there: the agent would not see them.
- Do not rely on `<!-- comments -->` in SKILL.md. Claude Code documents removing block-level HTML comments from CLAUDE.md, not from skill files.
- Comments in source code are read along with the file. Do not strip useful ones to save tokens.
