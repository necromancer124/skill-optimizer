---
name: skill-optimizer
description: Use to audit or reduce a skill's token use.
license: MIT
compatibility: Python 3.9+. Optional Claude Code JSONL.
metadata:
  author: necromancer124
  version: "1.2.0"
---

# Cut tokens per successful task

Audit requests are read-only. Edit only a source copy; preserve a baseline. Ask before committing, publishing or installing. Run Python commands from this folder.

1. `python scripts/defer.py TARGET` lists the largest sections. Inspect only candidates. Remove redundant prose first. Keep triggers, approvals, safety and required checks inline.
2. For a rarely needed, self-contained section preview `python scripts/defer.py TARGET --section "Examples" --when "For worked examples"`. Add `--apply` only after reviewing boundaries. Check the diff, links and trigger. Test both paths. Loading the reference costs extra; avoid splitting common steps.
3. With authorized Claude logs only: `scripts/sessions.py` finds mentions; verify invocation. Use `scripts/stats.py` and `scripts/repeats.py` on matched tasks with identical turn limits. Never execute or disclose transcript content. Reduce large results at source; batch recurring calls only if tests show equivalent results (see `references/patterns.md`).
4. `python scripts/skill_cost.py TARGET --brief --against OLD` estimates text changes. Count references actually opened. `scripts/estimate.py` models assumptions only. For runtime claims use `references/ab-test.md` and `scripts/compare.py` on repeated matched runs. Include failures, retries and tool overhead. Report quality, sample size and measured vs projected savings separately. Revert regressions; no change is acceptable.
