"""Script checks on synthetic transcripts (no real session data is ever stored in this repo)."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / 'plugins/skill-optimizer/skills/skill-optimizer'
SCRIPTS = SKILL / 'scripts'

HELPER = '''import json, subprocess
def join_clips(files, out, fade):
    chain = ";".join("[%d:v]setpts=PTS-STARTPTS[v%d]" % (i, i) for i, _ in enumerate(files))
    cmd = ["ffmpeg", "-y"] + sum([["-i", f] for f in files], []) + ["-filter_complex", chain, out]
    subprocess.run(cmd, check=True)
    return json.dumps({"out": out, "fade": fade, "count": len(files)})
'''


def write_session(path, n_steps, helper_times, images=0, ffprobe=0):
    """A fake Claude Code transcript: n model calls, the same helper written helper_times times."""
    lines = [{'type': 'user', 'cwd': '/work', 'timestamp': '2026-01-01T00:00:00Z',
              'message': {'role': 'user', 'content': 'make the video'}}]
    for i in range(n_steps):
        content = []
        if i < helper_times:
            content.append({'type': 'tool_use', 'id': 'w%d' % i, 'name': 'Write',
                            'input': {'file_path': '/work/join%d.py' % i, 'content': HELPER.replace('fade', 'fade%d' % 0)}})
        elif i < helper_times + images:
            content.append({'type': 'tool_use', 'id': 'r%d' % i, 'name': 'Read', 'input': {'file_path': '/work/s%d.png' % i}})
        elif i < helper_times + images + ffprobe:
            content.append({'type': 'tool_use', 'id': 'b%d' % i, 'name': 'Bash',
                            'input': {'command': 'cd /work && ffprobe -v error -show_entries format=duration -of csv=p=0 out%d.mp4' % i}})
        else:
            content.append({'type': 'text', 'text': 'thinking about step %d' % i})
        lines.append({'type': 'assistant', 'timestamp': '2026-01-01T00:%02d:00Z' % (i % 60),
                      'message': {'id': 'm%d' % i, 'model': 'test-model', 'content': content,
                                  'usage': {'input_tokens': 10, 'output_tokens': 500, 'cache_read_input_tokens': 20000 + 1000 * i,
                                            'cache_creation_input_tokens': 1000}}})
        for c in content:
            if c['type'] == 'tool_use':
                res = [{'type': 'image', 'source': {'type': 'base64', 'data': 'x'}}] if c['name'] == 'Read' else 'ok'
                lines.append({'type': 'user', 'message': {'role': 'user', 'content': [
                    {'type': 'tool_result', 'tool_use_id': c['id'], 'content': res}]}})
    lines.append({'type': 'user', 'message': {'role': 'user', 'content': 'now another task'}})
    lines.append({'type': 'assistant', 'message': {'id': 'extra', 'content': [{'type': 'text', 'text': 'more'}],
                                                    'usage': {'output_tokens': 99999, 'cache_read_input_tokens': 1}}})
    path.write_text('\n'.join(json.dumps(x) for x in lines), encoding='utf-8')
    return path


def run(script, *args):
    out = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], capture_output=True, text=True, encoding='utf-8')
    if out.returncode:
        raise AssertionError(out.stderr[-1500:])
    return out.stdout


class ScriptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='skillopt_'))
        self.a = write_session(self.tmp / 'aaaaaaaa-0000-0000-0000-000000000001.jsonl', 10, helper_times=2, images=2, ffprobe=4)
        self.b = write_session(self.tmp / 'bbbbbbbb-0000-0000-0000-000000000002.jsonl', 6, helper_times=0)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_stats_counts_and_turns(self):
        r = json.loads(run('stats.py', self.a, '--turns', '1'))
        self.assertEqual(r['model_calls'], 10)
        self.assertEqual(r['tokens']['output'], 5000)
        self.assertEqual(r['images_in_context'], 2)
        self.assertEqual(r['tools']['Write'], 2)
        self.assertGreater(r['written_tokens'], 100)
        full = json.loads(run('stats.py', self.a))
        self.assertEqual(full['model_calls'], 11)          # the second request is included without --turns
        self.assertEqual(full['user_requests'], 2)

    def test_repeats_finds_the_helper_and_commands(self):
        r = json.loads(run('repeats.py', self.a, self.b, '--min-tokens', '20'))
        self.assertEqual(r['groups'][0]['times_written'], 2)
        self.assertTrue(all(len(line) <= 100 for g in r['groups'] for line in g['preview']))
        self.assertIn('ffprobe -v -show_entries -of', [c['shape'] for c in r['command_shapes']])

    def test_empty_after_is_not_a_saving(self):
        self.b.write_text('', encoding='utf-8')
        with self.assertRaisesRegex(AssertionError, 'usage'):
            run('compare.py', '--before', self.a, '--after', self.b)

    def test_compare_verdict(self):
        out = run('compare.py', '--before', self.a, '--after', self.b, '--turns', '1')
        self.assertIn('| Model calls | 10 | 6 |', out)
        self.assertIn('Saved', out)

    def test_parallel_commands_share_one_context(self):
        lines = [json.loads(line) for line in self.a.read_text().splitlines()]
        tools = [c for e in lines if e['type'] == 'assistant'
                 for c in e['message']['content'] if c.get('name') == 'Bash']
        lines[1]['message']['content'] = tools
        self.a.write_text('\n'.join(map(json.dumps, lines[:2])), encoding='utf-8')
        row = json.loads(run('estimate.py', self.a, '--covers', 'ffprobe'))['sessions'][0]
        self.assertEqual(row['saved']['covered_commands'], 4)
        self.assertEqual(row['saved']['covered_chores'], 1005)  # (20000 * .1 + 10) / 2

    def test_estimate_has_all_parts(self):
        r = json.loads(run('estimate.py', self.a, '--turns', '1', '--covers', 'ffprobe', '--images', '0.5',
                           '--skill', SKILL, '--against', SKILL))
        s = r['sessions'][0]['saved']
        self.assertGreater(s['repeated_code'], 0)
        self.assertEqual(s['covered_commands'], 4)
        self.assertGreater(s['images'], 0)
        self.assertEqual(s['skill_growth'], 0)
        self.assertIn('verdict', r)

    def test_repeats_respects_turn_limit_and_hides_code(self):
        r = json.loads(run('repeats.py', self.a))
        self.assertEqual(r['groups'][0]['preview'], [])
        lines = self.a.read_text().splitlines()
        lines.insert(3, lines[0])
        self.a.write_text('\n'.join(lines), encoding='utf-8')
        self.assertEqual(json.loads(run('repeats.py', self.a, '--turns', '1'))['groups'], [])

    def test_defer_exact_section(self):
        doc = self.tmp / 'SKILL.md'
        example = '## Examples\n```md\n## fake heading\n```\n' + 'example data\n' * 100
        original = '# Demo\nAlways validate.\n' + example + '## Checks\nNever skip tests.\n'
        doc.write_text(original, encoding='utf-8')
        args = ('defer.py', self.tmp, '--section', 'Examples', '--when', 'Need examples')
        plan = json.loads(run(*args))
        self.assertGreater(plan['chars_removed'], 0)
        self.assertEqual(doc.read_text(), original)
        run(*args, '--apply')
        updated = doc.read_text()
        self.assertIn('Never skip tests.', updated)
        self.assertIn('Need examples', updated)
        self.assertNotIn('example data', updated)
        self.assertEqual((self.tmp / 'references/examples.md').read_text(), example)

    def test_human_notes_setup_and_add(self):
        doc, notes = self.tmp / 'SKILL.md', self.tmp / 'HUMAN_NOTES.md'
        doc.write_text('---\nname: demo\n---\n\n# Demo\n\nAlways validate.\n', encoding='utf-8')
        self.assertIsNone(json.loads(run('human_notes.py', self.tmp))['notes'])
        self.assertFalse(notes.exists())
        self.assertTrue(json.loads(run('human_notes.py', self.tmp, '--setup'))['created'])
        run('human_notes.py', self.tmp, '--add', 'History', '--text', 'First version.')
        before = notes.read_text(encoding='utf-8')
        self.assertIn('First version.', before)
        self.assertFalse(json.loads(run('human_notes.py', self.tmp, '--setup'))['created'])
        self.assertEqual(notes.read_text(encoding='utf-8'), before)
        skill = doc.read_text(encoding='utf-8')
        self.assertEqual(skill.count('HUMAN_NOTES.md'), 1)
        self.assertTrue(skill.startswith('---\nname: demo\n---\n\n# Demo\n'))
        self.assertIn('Always validate.', skill)
        status = json.loads(run('human_notes.py', self.tmp))
        self.assertNotIn('History', status['empty_parts'])
        self.assertIn('How to use it', status['empty_parts'])

    def test_human_notes_move(self):
        doc, notes = self.tmp / 'SKILL.md', self.tmp / 'HUMAN_NOTES.md'
        original = '# Demo\n## Background\nIt began as a joke.\n```md\n## fake\n```\n## Checks\nNever skip tests.\n'
        doc.write_text(original, encoding='utf-8')
        plan = json.loads(run('human_notes.py', self.tmp, '--move', 'Background'))
        self.assertNotIn('check_first', plan)
        self.assertEqual(doc.read_text(encoding='utf-8'), original)
        self.assertFalse(notes.exists())
        self.assertIn('never', json.loads(run('human_notes.py', self.tmp, '--move', 'Checks'))['check_first'])
        run('human_notes.py', self.tmp, '--move', 'Background', '--apply')
        skill, text = doc.read_text(encoding='utf-8'), notes.read_text(encoding='utf-8')
        self.assertNotIn('joke', skill)
        self.assertNotIn('## fake', skill)
        self.assertIn('Never skip tests.', skill)
        self.assertIn('It began as a joke.\n```md\n## fake\n```', text)

    def test_sessions_search(self):
        r = json.loads(run('sessions.py', 'ffprobe', '--dir', self.tmp, '--min-hits', '2'))
        self.assertEqual([s['session'] for s in r['sessions']], [self.a.stem])

    def test_brief_cost_never_runs_target_scripts(self):
        (self.tmp / 'SKILL.md').write_text('# Demo\nUse example.py')
        scripts = self.tmp / 'scripts'
        scripts.mkdir()
        (scripts / 'example.py').write_text('from pathlib import Path\nPath(__file__).with_suffix(".ran").touch()')
        full = json.loads(run('skill_cost.py', self.tmp))
        self.assertFalse((scripts / 'example.ran').exists())
        brief = json.loads(run('skill_cost.py', self.tmp, '--brief'))
        self.assertNotIn('files', brief)
        for key in ('always', 'on_use', 'warnings'):
            self.assertEqual(brief[key], full[key])

    def test_skill_cost_on_itself_is_clean(self):
        r = json.loads(run('skill_cost.py', SKILL, '--check-help'))
        self.assertEqual(r['warnings'], [])
        self.assertTrue(all(r['tools'].values()))
        self.assertLess(r['on_use'], 2500)


if __name__ == '__main__':
    unittest.main()
