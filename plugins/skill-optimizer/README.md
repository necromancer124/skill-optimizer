# skill-optimizer

Say **"audit <skill>"** for a read-only review or **"optimize <skill>"** to build repeated work into scripts and slim the skill. Claude can inspect the skill alone or analyze authorized Claude Code transcripts to find repeated work. Estimates are scenarios, not measured savings. Commits, publishing and installation require permission.

## Install

```
/plugin install skill-optimizer --marketplace necromancer124/skill-optimizer
```

## What the plugin runs, sends and fetches
- **Runs:** small Python scripts (standard library only) in `skills/skill-optimizer/scripts/`. They read Claude Code transcripts in `~/.claude/projects` and the skill folders you point them at. `skill_cost.py` runs each script it finds with `--help`.
- **Sends:** nothing. There are no hooks, MCP servers or telemetry.
- **Fetches:** nothing.

Full details: https://github.com/necromancer124/skill-optimizer
