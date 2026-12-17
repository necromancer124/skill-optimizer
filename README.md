# skill-optimizer

**Say "optimize <skill>" and your agent makes that skill cheaper to run.**

skill-optimizer is an [Agent Skill](https://agentskills.io/specification) and Claude Code plugin. It reads the local transcripts of sessions that used a skill and measures where the tokens went. Then it finds the work the agent keeps redoing by hand, builds that work into scripts inside the skill, and updates the skill's SKILL.md. It finishes with an estimate of the saving: a coded one by default, or a real before/after A/B test if you ask for proof.

## Install

```
/plugin install skill-optimizer --marketplace necromancer124/skill-optimizer
```

Start a new session, then say something like `optimize clapcode` or `why does my deploy skill use so many tokens?`.

## What it does

1. **Finds the evidence.** It looks for sessions that used the skill (`sessions.py`).
2. **Measures them** (`stats.py`). It reports model calls, how much context each call re-reads, the tool results that stay in context longest, images, and the code the agent wrote by hand.
3. **Finds repeats** (`repeats.py`). These are code written again and again, plus command patterns run over and over, such as the same `ffmpeg` or `ffprobe` line 14 times.
4. **Builds tools** inside the skill. Each one does one job end to end, prints short JSON and explains itself in `--help`. It comes with tests.
5. **Updates SKILL.md.** It adds a short tools table and nothing more, then checks the skill didn't get heavier (`skill_cost.py --against`).
6. **Checks the saving.**
   - A quick coded estimate (`estimate.py`) replays the measured sessions as if the tools existed.
   - A full A/B test (`compare.py`, `references/ab-test.md`) runs only when you ask for proof.
7. **Commits** in the skill's repo on a branch. Pushing, merging and reinstalling wait for your go.

## What actually costs tokens

Measured on real sessions, not guessed:
- **Every model call re-reads the whole conversation.** Fewer calls is usually the biggest saving.
- **Big tool results and images stay in context** for every later call.
- **Output costs about 5× input.** Hand-written helper code is output, but it is often only 5–25% of it.
- **A longer SKILL.md is re-read on every call.** Adding tools can make a skill *more* expensive if the instructions grow too much.

## A real example

It was built while optimizing [clapcode](https://github.com/necromancer124/clapcode), a skill that makes coded videos. Version 1.2 added six tools (a contact-sheet maker, a clip splicer, subtitle and sound builders, a page checker and a JS kit).

- **Small task, one A/B run per side (a 10-second clip):** a tie to slightly worse in weighted tokens (+7.9%). The new run wrote no helper scripts by hand, but the bigger SKILL.md and the new reference reads cost about as much. That is inside run-to-run noise.
- **Coded estimate on a long, real project:** about 11% fewer tokens (rough, ±half). This was a 260-call session with many revisions. Most of the saving comes from repeated media chores and fewer images in context.

So tools pay off on long, repetitive work, not on short one-off tasks, and the optimizer says so instead of claiming a saving everywhere.

## Privacy

Everything runs locally with the Python standard library. The scripts read your transcripts from `~/.claude/projects` and never send anything. Reports show only short previews (at most 100 characters per line), and the repo's tests block committing any `.jsonl` transcript.

## Check the package

```
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

## License

MIT
