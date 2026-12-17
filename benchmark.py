"""uv run --with tiktoken python benchmark.py PATH_TO_CLAPCODE_SKILL_MD"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import tiktoken

skill = Path(__file__).resolve().parent / 'plugins/skill-optimizer/skills/skill-optimizer'
enc = tiktoken.get_encoding('o200k_base')


def count(text):
    return len(enc.encode_ordinary(text))


def run(name, *args):
    return subprocess.check_output([sys.executable, skill / 'scripts' / name, *args], encoding='utf-8')


def compare(label, before, after):
    print(label, before, '->', after, '(%+.1f%%)' % (100 * (after / before - 1)))


full = run('skill_cost.py', skill)
brief = run('skill_cost.py', skill, '--brief')
assert all(json.loads(full)[k] == v for k, v in json.loads(brief).items())
compare('Audit output', count(full), count(brief))
with tempfile.TemporaryDirectory() as tmp:
    doc = Path(tmp) / 'SKILL.md'
    original = Path(sys.argv[1]).read_text(encoding='utf-8')
    doc.write_bytes(original.encode())
    result = json.loads(run('defer.py', tmp, '--section', 'Phase 2: build the animation',
                            '--when', 'After brief approval, before building', '--apply'))
    reference = (Path(tmp) / result['reference']).read_text(encoding='utf-8')
    updated = doc.read_text(encoding='utf-8')
    left, right = original.split(reference)
    assert updated.startswith(left) and updated.endswith(right) and result['reference'] in updated
    compare('Brief only', count(original), count(updated))
    compare('Including build reference', count(original), count(updated) + count(reference))
