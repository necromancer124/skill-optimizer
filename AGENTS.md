# skill-optimizer

This repository holds one Claude Code plugin in `plugins/skill-optimizer/` with one Agent Skill: `plugins/skill-optimizer/skills/skill-optimizer/SKILL.md`. Read it before optimizing a skill.

- The scripts in `scripts/` use only the Python standard library and read local transcripts; they never send anything.
- Transcripts are private: never commit them, and keep reports to short previews.
- Repository checks: `python -m pip install -r requirements-dev.txt`, then `python -m unittest discover -s tests -v`.

Commits and publishing need the user's permission. Do not claim tests passed unless they ran.
