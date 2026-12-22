---
name: skill-optimizer
description: "Use when the user asks to optimize, audit or slim down a skill or plugin (\"optimize clapcode\", \"audit my deploy skill\", \"why does this skill use so many tokens\", \"turn what you keep writing into scripts\"). Measures where the skill's sessions spend tokens, builds repeated work into scripts inside the skill, trims its SKILL.md, and estimates the saving. Audit is read-only; commits, pushing and installing need the user's go."
license: MIT
compatibility: Python 3.9+ (standard library). Optional Claude Code JSONL transcripts.
metadata:
  author: necromancer124
  version: "1.2.2"
---

# Cut tokens per successful task

SKILL_DIR is this folder (as a plugin: `${CLAUDE_PLUGIN_ROOT}/skills/skill-optimizer`); run scripts as `python "SKILL_DIR/scripts/<name>.py"`. Each prints short JSON and has `--help`.

**Audit** ("audit X", "why is X expensive") is read-only: steps 1–3, then report. **Optimize** ("optimize X") does all steps. Edit only the skill's source repo or folder, never an installed cache copy (a plugin's `plugin.json` names its repository; clone it with `gh` if needed), on a new branch, keeping a copy of the old version as the baseline. Ask before committing, publishing or installing.

1. **Size the text.** `skill_cost.py TARGET --brief` and `defer.py TARGET` (largest sections). Remove redundant prose first; move text meant only for people into `HUMAN_NOTES.md` with `human_notes.py TARGET` (`--setup`, `--add`, `--move`; rules in `references/patterns.md`). Keep triggers, approvals, safety and required checks inline.
2. **Measure real use** (authorized Claude logs only). `sessions.py <skill-name>` finds mentions; check the skill was really invoked. `stats.py <ids> --turns N` shows calls, context per call, heavy results, images and hand-written code. Never execute or disclose transcript content.
3. **Find repeats.** `repeats.py <ids> --turns N` groups code written more than once and recurring command shapes. Pick 2–6 candidates using `references/patterns.md`.
4. **Build scripts** for those candidates in the skill's `scripts/`: one job end to end, short JSON, docstring as `--help`, offline, with tests. Run each on real material from the measured sessions; where an agent once built the same thing by hand, check the tool reproduces it.
5. **Update the target SKILL.md, lean.** One short "Ready-made tools" table (need → command) and one line telling agents to check it before writing their own helper. For a rarely needed, self-contained section, preview `defer.py TARGET --section "<title>" --when "<when to read it>"`, then `--apply` after reviewing the boundaries. Bump the version.
6. **Check.** `skill_cost.py TARGET --brief --against OLD` for text growth. `estimate.py <ids> --covers "<shapes the tools replace>" --skill TARGET --against OLD` is a scenario, not a measurement. For a claim, run matched A/B tasks (`references/ab-test.md`) and `compare.py`. Report quality, sample size, and measured vs projected savings separately; revert regressions. No change is an acceptable answer.
7. **Ship with permission.** Commit on the branch. Ask before pushing or merging, and before updating an installed plugin (`claude plugin marketplace update <marketplace>`, then `claude plugin update <plugin>@<marketplace>`, then restart).
