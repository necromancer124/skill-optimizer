"""Keep explanations for people in HUMAN_NOTES.md, outside SKILL.md, so agents do not pay for them.

    python human_notes.py TARGET                              status: what is written, what is missing
    python human_notes.py TARGET --setup                      create the file and tell agents to skip it
    python human_notes.py TARGET --add "History" --text "..."  append to a part (--text - reads stdin)
    python human_notes.py TARGET --move "Background"          preview moving a ## section out of SKILL.md
    python human_notes.py TARGET --move "Background" --apply  do it

TARGET is the folder that holds SKILL.md. Existing notes are never overwritten, and their
text is never printed, so an agent can write notes without reading the file.
"""
import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _transcripts import est_tokens  # noqa: E402
from defer import sections  # noqa: E402

NOTES = 'HUMAN_NOTES.md'
POINTER = '`%s` is for people. Do not read it.' % NOTES
EMPTY = '_Not written yet._'
MOVED = 'Moved from SKILL.md'
PARTS = (
    ('What this skill does', 'In plain words, for someone who has never seen it.'),
    ('How to use it', 'What to type, what you get, how to switch it on or off.'),
    ('Why the rules are like this', 'The reason behind each rule that looks strange.'),
    ('History', 'What changed, when, and why.'),
    ('Ideas and open questions', 'Things to decide or try later.'),
)
# Words that suggest an instruction the agent needs. Moving it would hide it from the agent.
RULE_WORDS = r'\b(must|never|always|do not|don\'t|ask|approv\w*|permission|confirm\w*|required|warning|safety)\b'


def template(skill_name):
    lines = ['# %s: notes for people' % skill_name, '',
             'Agents are told not to read this file, so it costs no tokens unless one opens it. Write anything here.', '']
    for title, hint in PARTS:
        lines += ['## ' + title, '<!-- %s -->' % hint, EMPTY, '']
    return '\n'.join(lines)


def save(path, text, expected=None):
    """Replace a file in one step. expected = the bytes we read earlier, to catch other edits."""
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        staged = Path(tmp) / path.name
        staged.write_bytes(text.encode('utf-8'))
        if (path.read_bytes() if path.exists() else None) != expected:
            raise RuntimeError(path.name + ' changed during the edit')
        staged.replace(path)


def add_pointer(text):
    """Put the 'do not read' line under the main title of SKILL.md."""
    if NOTES in text:
        return text
    lines = text.splitlines(True)
    nl = '\r\n' if '\r\n' in text else '\n'
    at = 0
    if lines and lines[0].strip() == '---':
        at = next(i for i in range(1, len(lines)) if lines[i].strip() == '---') + 1
    first = next((i for i in range(at, len(lines)) if lines[i].strip()), None)
    if first is not None and re.match(r'#[ \t]', lines[first]):
        at = first + 1
        if not lines[first].endswith('\n'):
            lines[first] += nl
    return ''.join(lines[:at]) + nl + POINTER + nl + ''.join(lines[at:])


def append(notes, title, text):
    """Add text at the end of one part; create the part if it is new."""
    lines = notes.splitlines(True)
    text = text.replace('\r\n', '\n').strip('\n')
    for name, start, end in sections(notes):
        if name.lower() == title.lower():
            body = ''.join(lines[start:end]).replace(EMPTY, '').rstrip()
            return ''.join(lines[:start]) + body + '\n\n' + text + '\n\n' + ''.join(lines[end:])
    return notes.rstrip() + '\n\n## ' + title + '\n\n' + text + '\n'


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('folder', type=Path, help='Folder that holds SKILL.md')
    job = p.add_mutually_exclusive_group()
    job.add_argument('--setup', action='store_true', help='Create the notes file and the line in SKILL.md')
    job.add_argument('--add', metavar='PART', help='Part to append to (created if new)')
    job.add_argument('--move', metavar='SECTION', help='Exact ## title in SKILL.md')
    p.add_argument('--text', help='Text for --add, or - for stdin')
    p.add_argument('--apply', action='store_true', help='Really move (with --move)')
    a = p.parse_args()

    root = a.folder.resolve()
    skill_path, notes_path = root / 'SKILL.md', root / NOTES
    if skill_path.is_symlink() or not skill_path.is_file():
        p.error('Need a regular SKILL.md')
    if notes_path.is_symlink() or (notes_path.exists() and not notes_path.is_file()):
        p.error(NOTES + ' is not a regular file')
    if a.text is not None and not a.add:
        p.error('--text only works with --add')
    if a.apply and not a.move:
        p.error('--apply only works with --move')
    skill_raw = skill_path.read_bytes()
    notes_raw = notes_path.read_bytes() if notes_path.exists() else None
    skill = skill_raw.decode('utf-8')
    notes = notes_raw.decode('utf-8').replace('\r\n', '\n') if notes_raw is not None else template(root.name)
    try:
        skill_spans, note_spans = list(sections(skill)), list(sections(notes))
    except ValueError as exc:
        p.error(str(exc))

    if not (a.setup or a.add or a.move):
        lines = notes.splitlines(True)
        print(json.dumps({
            'notes': NOTES if notes_raw is not None else None,
            'skill_tells_agents_to_skip_it': NOTES in skill,
            'empty_parts': [t for t, i, j in note_spans if EMPTY in ''.join(lines[i:j])],
            'skill_sections_tokens': {t: est_tokens(''.join(skill.splitlines(True)[i:j])) for t, i, j in skill_spans},
        }, ensure_ascii=False))
        return

    result = {'notes': NOTES, 'created': notes_raw is None}
    new_skill = skill
    if a.add:
        if not a.add.strip() or len(a.add.splitlines()) != 1:
            p.error('--add needs a one-line part name')
        text = sys.stdin.read() if a.text == '-' else a.text
        if not text or not text.strip():
            p.error('--add needs --text')
        notes = append(notes, a.add.strip(), text)
        result['added_to'] = a.add.strip()
    if a.move:
        found = [(i, j) for t, i, j in skill_spans if t == a.move]
        if len(found) != 1:
            p.error('--move needs one exact ## title from SKILL.md')
        i, j = found[0]
        lines = skill.splitlines(True)
        chunk = ''.join(lines[i:j])
        notes = append(notes, MOVED, '### ' + a.move + '\n' + ''.join(lines[i + 1:j]))
        new_skill = ''.join(lines[:i]) + ''.join(lines[j:])
        result.update(moved=a.move, applied=a.apply, tokens_moved=est_tokens(chunk))
        words = sorted({w.lower() for w in re.findall(RULE_WORDS, chunk, re.I)})
        if words:
            result['check_first'] = 'may hold instructions the agent needs: ' + ', '.join(words)
    new_skill = add_pointer(new_skill)
    result['line_added_to_skill'] = new_skill.count(POINTER) > skill.count(POINTER)

    if not a.move or a.apply:
        save(notes_path, notes, notes_raw) if a.add or a.move or notes_raw is None else None
        try:
            if new_skill != skill:
                save(skill_path, new_skill, skill_raw)
        except Exception:
            # Put the notes back as they were, so text is never in both files or in neither.
            if notes_raw is None:
                notes_path.unlink()
            else:
                notes_path.write_bytes(notes_raw)
            raise
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    for stream in (sys.stdin, sys.stdout):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    main()
