# skill-optimizer

Say **"optimize <skill>"**. Claude reads the local transcripts of sessions that used that skill and measures where the tokens went. It builds the work agents keep redoing into scripts inside the skill, updates SKILL.md and estimates the saving. Then it commits in the skill's repo; pushing and reinstalling wait for your go.

## Install

```
/plugin install skill-optimizer --marketplace necromancer124/skill-optimizer
```

## What the plugin runs, sends and fetches
- **Runs:** small Python scripts (standard library only) in `skills/skill-optimizer/scripts/`. They read Claude Code transcripts in `~/.claude/projects` and the skill folders you point them at. `skill_cost.py` runs each script it finds with `--help`.
- **Sends:** nothing. There are no hooks, MCP servers or telemetry.
- **Fetches:** nothing.

Full details: https://github.com/necromancer124/skill-optimizer
