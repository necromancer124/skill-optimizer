"""How much a skill costs just by being there, and what it ships.

    python skill_cost.py path/to/skill-folder [--against path/to/old-skill-folder]

  always    the frontmatter description: in every session's context, used or not
  on_use    SKILL.md body: loaded when the skill is used, then re-read (from cache) on every later model call
  files     scripts, references and assets with estimated tokens (only cost when opened)
  tools     Python scripts discovered (null = not executed; --check-help for trusted targets only)
  warnings  things that make a skill expensive or hard to use
--against shows the change, so an optimization that bloats SKILL.md is caught.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _transcripts import est_tokens  # noqa: E402

TEXT = {'.md', '.py', '.js', '.mjs', '.ts', '.sh', '.ps1', '.json', '.yaml', '.yml', '.html', '.css', '.txt', '.toml'}


def measure(folder, check_help=False):
    folder = Path(folder)
    skill = folder / 'SKILL.md'
    if not skill.is_file():
        raise SystemExit('No SKILL.md in ' + str(folder))
    raw = skill.read_text(encoding='utf-8')
    fm, body = '', raw
    if raw.startswith('---'):
        parts = raw.split('---', 2)
        fm, body = parts[1], parts[2]
    desc = re.search(r'^description:\s*(.+?)(?=^\w[\w-]*:|\Z)', fm, re.M | re.S)
    desc = desc.group(1).strip().strip('"\'') if desc else ''
    files, scripts = [], []
    for f in sorted(folder.rglob('*')):
        if not f.is_file() or f == skill or {'vendor', 'node_modules', '__pycache__'} & set(f.parts):
            continue
        rel = f.relative_to(folder).as_posix()
        tok = est_tokens(f.read_text(encoding='utf-8', errors='replace')) if f.suffix.lower() in TEXT else None
        files.append({'file': rel, 'tokens': tok, 'kb': round(f.stat().st_size / 1024, 1)})
        if f.suffix == '.py' and f.parent.name == 'scripts' and not f.name.startswith('_'):
            scripts.append(f)
    tools = {}
    for s in scripts:
        if not check_help:
            tools[s.name] = None
            continue
        try:
            out = subprocess.run([sys.executable, str(s), '--help'], capture_output=True, text=True, timeout=20)
            tools[s.name] = out.returncode == 0
        except Exception:
            tools[s.name] = False
    warnings = []
    if len(desc) > 1024:
        warnings.append('description is over 1024 characters (the Agent Skills limit)')
    if est_tokens(body) > 5000:
        warnings.append('SKILL.md body is over ~5k tokens: move detail into references/ and link it')
    for name in tools:
        if name not in body:
            warnings.append('scripts/%s is never mentioned in SKILL.md, so agents will not know to use it' % name)
    for name, ok in tools.items():
        if ok is False:
            warnings.append('scripts/%s --help fails' % name)
    for ref in re.findall(r'`((?:references|scripts|assets)/[^`\s]+)`', body):
        if not (folder / ref).exists():
            warnings.append('SKILL.md points at %s, which does not exist' % ref)
    return {'skill': folder.name, 'always': est_tokens(desc), 'on_use': est_tokens(body),
            'files': files, 'tools': tools, 'warnings': warnings}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('skill', help='Folder that holds SKILL.md')
    p.add_argument('--against', help='Older version of the same skill folder')
    p.add_argument('--brief', action='store_true', help='Omit inventories')
    p.add_argument('--check-help', action='store_true', help='Execute trusted target scripts with --help')
    a = p.parse_args(argv)
    now = measure(a.skill, a.check_help)
    if a.against:
        old = measure(a.against)
        now['change'] = {'always': now['always'] - old['always'], 'on_use': now['on_use'] - old['on_use'],
                         'new_tools': sorted(set(now['tools']) - set(old['tools']))}
    if a.brief:
        del now['files'], now['tools']
    print(json.dumps(now, indent=None if a.brief else 1, ensure_ascii=False))


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    main()
