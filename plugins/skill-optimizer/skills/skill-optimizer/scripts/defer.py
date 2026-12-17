"""Rank level-two sections or move one optional section to a reference. Dry run unless --apply."""
import argparse
import json
from pathlib import Path
import re
import tempfile


def sections(text):
    lines = text.splitlines(True)
    front = bool(lines and lines[0].strip() == '---')
    fence = None
    start = None
    for i, line in enumerate(lines):
        if front:
            if i and line.strip() == '---':
                front = False
            continue
        if fence:
            if re.fullmatch(r' {0,3}' + fence + r'\s*', line):
                fence = None
            continue
        marker = re.match(r' {0,3}(`{3,}|~{3,})', line)
        if marker:
            run = marker[1]
            fence = run[0] + '{%d,}' % len(run)
            continue
        heading = re.match(r' {0,3}(#{1,2})[ \t]+(.+)', line)
        if heading:
            if start is not None:
                yield title, start, i
            start = i if heading[1] == '##' else None
            title = heading[2].strip()
    if front or fence:
        raise ValueError('Unclosed frontmatter or code fence')
    if start is not None:
        yield title, start, len(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('--section', help='Exact ## title')
    p.add_argument('--when', help='Short condition for loading this reference')
    p.add_argument('--apply', action='store_true')
    a = p.parse_args()
    root = a.folder.resolve()
    doc = root / 'SKILL.md'
    if doc.is_symlink() or not doc.is_file():
        p.error('Need a regular SKILL.md')
    raw = doc.read_bytes()
    text = raw.decode('utf-8')
    lines = text.splitlines(True)
    try:
        spans = list(sections(text))
    except ValueError as exc:
        p.error(str(exc))
    if not (a.section or a.when or a.apply):
        sizes = [(len(''.join(lines[i:j])), h) for h, i, j in spans]
        print(json.dumps({'chars': len(text), 'largest_chars_title': sorted(sizes, reverse=True)[:5]}))
        return
    matches = [(i, j) for h, i, j in spans if h == a.section]
    if len(matches) != 1 or not a.when or not a.when.strip() or len(a.when.splitlines(True)) != 1 or '\n' in a.when or '\r' in a.when:
        p.error('Specify one unique --section and a single-line --when')
    i, j = matches[0]
    slug = re.sub('[^a-z0-9]+', '-', a.section.lower()).strip('-')[:64]
    if not slug:
        p.error('Title must contain ASCII letters or digits')
    rel = 'references/' + slug + '.md'
    ref = root / rel
    if ref.parent.resolve() != root / 'references' or ref.exists() or ref.is_symlink():
        p.error('Unsafe or occupied reference path')
    chunk = ''.join(lines[i:j])
    nl = '\r\n' if lines[i].endswith('\r\n') else '\n'
    stub = lines[i] + f'{a.when}: read `{rel}`.' + nl * 2
    delta = len(chunk) - len(stub)
    if delta < 1:
        p.error('No reduction')
    if a.apply:
        ref.parent.mkdir(exist_ok=True)
        with ref.open('xb') as f:
            try:
                f.write(chunk.encode())
            except OSError:
                f.close()
                ref.unlink()
                raise
        try:
            with tempfile.TemporaryDirectory(dir=root) as tmp:
                staged = Path(tmp) / 'SKILL.md'
                staged.write_bytes((''.join(lines[:i]) + stub + ''.join(lines[j:])).encode())
                staged.chmod(doc.stat().st_mode & 0o777)
                if doc.read_bytes() != raw:
                    raise RuntimeError('SKILL.md changed during edit')
                staged.replace(doc)
        except Exception:
            ref.unlink()
            raise
    print(json.dumps(dict(applied=a.apply, reference=rel, chars_removed=delta,
                          extra_chars_if_loaded=len(stub))))


if __name__ == '__main__':
    main()
