---
name: skill-optimizer
description: "Use when the user asks to optimize a skill or plugin (\"optimize clapcode\", \"make this skill cheaper\", \"why does this skill use so many tokens\", \"turn what you keep writing into scripts\"). Reads the local session transcripts where the skill was used, measures where the tokens went (model calls, context re-reads, images, hand-written code), finds work the agent keeps redoing, builds it into scripts inside the skill, updates SKILL.md, and checks the saving with a coded estimate (or, on request, a before/after A/B test). Commits in the skill's repo; pushing and reinstalling wait for the user's go."
license: MIT
compatibility: Needs file and shell tools and Python 3.9+ (standard library only). Reads Claude Code transcripts from ~/.claude/projects; other agents' logs work if converted to the same JSONL shape. Nothing is sent anywhere.
metadata:
  author: necromancer124
  version: "1.0.0"
---

# skill-optimizer

Make a skill cheaper to run by turning what agents keep redoing into ready-made scripts, and prove it with numbers.

SKILL_DIR is the folder holding this file (as a plugin: `${CLAUDE_PLUGIN_ROOT}/skills/skill-optimizer`). Every script prints compact JSON and has `--help`. Token figures for text are estimates (about 4 characters per token); usage totals come from the transcripts.

## What actually costs tokens
Read this before choosing what to build. Measured, not guessed:
- **Every model call re-reads the whole conversation** (as cache reads). Cost grows with calls × context size, so the biggest saving is **fewer calls**: one script that does a five-step chore in one step.
- **Big tool results stay in context for every later call.** A 5k-token file dump read early costs 5k × all remaining calls. Images cost about 1–2k tokens each, and stay too.
- **Output tokens cost about 5× input.** Hand-written helper code is output; replacing it with a script call helps, but it is often only 5–25% of output.
- **Cache writes cost 1.25×.** A longer SKILL.md or extra reference files read "just in case" can wipe out the savings. Measure the skill itself before and after.
Use `scripts/stats.py` weighted totals (input-token equivalents) to compare runs, never raw sums.

## Workflow
1. **Find the skill's source.** Edit the repo or folder it is built from, never an installed cache copy (for a plugin, `plugin.json` names the repository; clone it with `gh` if there is no local copy). Work on a new branch.
2. **Gather evidence.** `python "SKILL_DIR/scripts/sessions.py" <skill-name>` lists sessions that used it. Pick 2–5 real uses, not this session. If there are none, say so and ask the user to run the skill on a typical task first.
3. **Measure.** `python "SKILL_DIR/scripts/stats.py" <id> <id> ...` (add `--turns N` when a session holds more than one task). Note: model calls, average context per call, heavy results (`carried`), images, written code and its share of output, and which scripts were run.
4. **Find repeats.** `python "SKILL_DIR/scripts/repeats.py" <ids...>` groups code written more than once and counts recurring shell command shapes (e.g. the same ffmpeg or ffprobe pattern run 14 times).
5. **Choose 2–6 tools.** Follow `references/patterns.md`. Rank by tokens saved: calls removed × average context × 0.1, plus code no longer written × 5, plus images avoided. Skip the creative core of the skill and one-off project logic.
6. **Build them** in the skill's `scripts/` (or `assets/` for code a page loads), standard library first. Each one: a docstring that is its `--help`, short JSON output, no network, safe defaults. Add tests. Run each on real material from the sessions you measured, and where an agent once built the same thing by hand, check the tool reproduces it.
7. **Update SKILL.md, lean.** Add one short "Ready-made tools" table (need → command) and one line telling agents to check it before writing their own helper. Details stay in `--help`. Check `python "SKILL_DIR/scripts/skill_cost.py" <skill> --against <old copy>`: aim for under ~400 extra tokens on use, fix every warning, bump the version.
8. **Check the saving.**
   - Quick, always: `python "SKILL_DIR/scripts/estimate.py" <ids...> --covers "<command shapes the tools replace>" --images <share> --skill <new> --against <old copy>`. It replays the measured sessions as if the tools existed, with fixed rules, and charges the SKILL.md growth. Treat it as ±50%.
   - Full proof, only when the user asks or before publishing a claim: an A/B test (`references/ab-test.md`) with two fresh sessions, then `python "SKILL_DIR/scripts/compare.py" --before <old> --after <new> --turns 1`.
   Report the verdict as it is: saved, tie or worse.
9. **Ship with permission.** Commit on the branch in the skill's repo. Ask before pushing, opening or merging a PR, and before updating the installed plugin. For a Claude Code plugin the update is `claude plugin marketplace update <marketplace>`, then `claude plugin update <plugin>@<marketplace>`, then a restart.

## Report to the user
Keep it short: where the tokens went (top 3 causes with numbers), the tools built and what each replaces, the estimate (or the A/B table) and its verdict, what was committed and on which branch, and what waits for their go. If the check shows no saving, say so and say why (for example: the task was too small, or SKILL.md grew).

## Rules
- Transcripts are private. Quote at most short previews; never paste whole commands, file contents or secrets into reports, commits or issues.
- Do not claim a saving the comparison does not show. One run per side is a hint, not proof.
- Do not change what the skill does for the user. The tools change how cheaply it gets done.
