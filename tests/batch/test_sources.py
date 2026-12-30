"""显式依赖回归：仅使用临时工作区、合成输入与假求解器。"""
import copy
from pathlib import Path
import shutil
import unittest
from unittest.mock import patch

import test_batch as fixture
import abq_batch as batch
import batch_core as C
import batch_server as server
import batch_sources as S


def stage(key, **sources):
    return dict(key=key, script='gen.py', baseline_job='base', job='{stage}__{tag}', sources=sources)


RECIPE = dict(name='chain', mode='wave', params=[{'tag': 'A'}, {'tag': 'B'}],
              shared_sources={'wall': {'files': ['wall.csv'], 'basis': '合成数据，界面编号一致'}},
              stages=[stage('build', geometry={'shared': 'wall', 'use': ['generate']}),
                      stage('heat', deformation={'stage': 'build', 'files': ['.odb'], 'use': ['generate']}),
                      stage('operation', state={'stage': 'build', 'files': ['.odb', '.res'], 'use': ['library']},
                            temperature={'stage': 'heat', 'files': ['.odb'], 'use': ['file']})])

EXTRA = r'''
sources = P['ABQ_SOURCES']
for item in sources.values():
    for path in item['files']:
        assert os.path.isabs(path) and os.path.isfile(path)
if stage == 'operation':
    mech, heat = sources['state']['job'], sources['temperature']['job']
    assert heat == up and mech != up
    mode = os.environ.get('REF_MODE')
    if mode == 'swap':
        mech, heat = heat, mech
    if mode == 'cross':
        heat = 'heat__B'
    with open(job + '.inp', 'a') as f:
        f.write(' *Instance, name=I,\n   library=' + mech + '\n*End Instance\n')
        if mode != 'omit':
            f.write('*Temperature, file=' + heat + '\n')
'''
FAKE = """
for ext in ['.odb', '.res']:
    with open(job + ext, 'w') as f:
        f.write(job + ext)
"""


class Sources(unittest.TestCase):
    def setUp(self):
        self.root, case = fixture.make_workspace()
        self.addCleanup(self.cleanup)
        self.case = Path(case)
        self.wall = self.case / 'wall.csv'
        self.wall.write_bytes(b'geometry')
        (self.case / 'gen.py').write_text(fixture.GEN + EXTRA, encoding='utf8')
        (self.case / 'fake_solver.py').write_text(fixture.FAKE.replace('sys.exit(0)', FAKE), encoding='utf8')
        self.cmd('baseline', 'base')
        self.plan()
        self.handler = object.__new__(server.Handler)
        root = patch.object(server, 'ROOT', self.root)
        root.start()
        self.addCleanup(root.stop)

    def cleanup(self):
        target = Path(self.root).resolve()
        if target.parent != (Path(fixture.PROJECT) / 'work').resolve() or not target.name.startswith('_batch_test_'):
            raise ValueError(target)
        shutil.rmtree(target)

    def cmd(self, *args, rc=0, **env):
        code, out = fixture.run(list(args), self.case, env)
        self.assertEqual(code, rc, out)
        return out

    def plan(self):
        C.write_json(str(self.case / 'recipe.json'), RECIPE)
        self.cmd('plan', '--recipe', 'recipe.json')
        self.reload()

    def reload(self):
        self.p, self.st = C.load_batch(self.root, 'chain')
        self.v = self.p['variants'][0]

    def file(self, key, suffix='.odb'):
        return Path(self.v['jobs'][key]['inp']).with_suffix(suffix)

    def rows(self):
        self.reload()
        return server.wave_rows(self.root, self.p, self.st)[0]

    def approve(self, rows):
        return self.handler.decide(dict(id='chain', decision='approved', ack='1',
                                        snapshot=server.review_snapshot(rows)))

    def solve(self, rc=0, **env):
        self.cmd('run', 'chain', '--fake', 'fake_solver.py', rc=rc, **env)

    def advance(self):
        self.cmd('build', 'chain')
        self.solve()
        self.cmd('next', 'chain')
        self.reload()

    def test_review_errors_and_unfinished_checks(self):
        self.cmd('build', 'chain')
        self.reload()
        job = C.get_job(self.st, 'A', 'build')
        job.update(errors=1, checks=[dict(level='error', msg='bad')])
        C.save_state(self.root, self.st)
        page = server.render_page(self.handler._state('chain', self.p, self.st))
        self.assertIn('不能批准', page)
        with self.assertRaisesRegex(ValueError, '静态检查有错误'):
            self.approve(self.rows())
        self.cmd('run', 'chain', '--fake', 'fake_solver.py', rc=3)
        self.reload()
        job = C.get_job(self.st, 'A', 'build')
        job.update(errors=0, warns=13, checks=[dict(level='warn', msg=str(i)) for i in range(12)] +
                   [dict(level='warn', msg='missing check', incomplete=True)])
        C.save_state(self.root, self.st)
        rows = self.rows()
        page = server.render_page(self.handler._state('chain', self.p, self.st))
        self.assertIn('需补查：missing check', page)
        with self.assertRaisesRegex(ValueError, '补查依据'):
            self.approve(rows)
        selected = [row for row in rows if row['tag'] == 'A']
        self.handler.decide(dict(id='chain', scope='A', decision='approved', note='synthetic basis',
                                 snapshot=server.review_snapshot(selected)))
        entry, current = C.review_of(self.root, selected[0]['inp'])
        self.assertTrue(current)
        self.assertEqual(entry['review_gaps'], ['missing check'])
        self.assertIn('synthetic basis', entry['note'])
        self.assertFalse(C.review_of(self.root, next(row['inp'] for row in rows if row['tag'] == 'B'))[0])

    def test_invalid_declarations(self):
        for update in [dict(stage='heat'), dict(stage='operation'), dict(use=['unknown']),
                       dict(files=['../B.odb']), dict(files=[]), dict(shared='wall'), dict(use='file')]:
            recipe = copy.deepcopy(RECIPE)
            recipe['stages'][1]['sources']['deformation'].update(update)
            with self.subTest(update=update), self.assertRaises(C.StageError):
                S.configure(self.root, self.case, recipe, copy.deepcopy(self.p))
        for name in ['missing.csv', '../../outside.csv']:
            recipe = copy.deepcopy(RECIPE)
            recipe['shared_sources']['wall']['files'] = [name]
            with self.assertRaises(C.StageError):
                S.configure(self.root, self.case, recipe, copy.deepcopy(self.p))
        self.cmd('plan', '--recipe', 'recipe.json', '--mode', 'pre', '--id', 'other', rc=2)

    def test_shared_and_approval_gate(self):
        self.cmd('build', 'chain')
        rows = self.rows()
        self.assertIn('wall.csv', str(rows[0]['refNote']))
        self.approve(rows)
        inp = str(self.file('build', '.inp'))
        self.assertTrue(batch._abq().gate_check(inp)[0])
        self.wall.write_bytes(b'modified')
        self.assertFalse(batch._abq().gate_check(inp)[0])
        self.assertTrue(all(row['refBad'] for row in self.rows()))
        self.assertNotIn('decision', server.wave_rows(self.root, self.p, self.st)[1])
        self.cmd('build', 'chain', '--force', rc=1)
        self.solve(rc=3)
        self.assertFalse(self.file('build').exists())

    def test_roles_and_nonadjacent_retry(self):
        self.cmd('build', 'chain')
        self.solve(rc=1, TEST_FAIL_JOB='build__A')
        self.cmd('retry', 'chain', '--tag', 'A', '--reason', '合成失败')
        self.advance()
        self.advance()
        for mode in ('swap', 'omit', 'cross'):
            self.cmd('build', 'chain', '--tag', 'A', '--force', rc=1, REF_MODE=mode)
            rows = self.rows()
            self.assertTrue(rows[0]['refBad'])
        self.cmd('build', 'chain')
        rows = self.rows()
        self.assertFalse(rows[0]['refBad'])
        self.assertIn(['library', 'build__A__r2'], rows[0]['refs'])
        self.assertIn(['file', 'heat__A'], rows[0]['refs'])
        self.assertEqual(C.get_job(self.st, 'A', 'operation')['sources']['state']['revision'], 2)
        self.file('build', '.res').unlink()
        self.assertIn('缺失', self.cmd('build', 'chain', rc=1))
        self.solve(rc=3)

    def test_same_input_changed_field(self):
        self.advance()
        self.advance()
        self.cmd('build', 'chain')
        rows = self.rows()
        self.approve(rows)
        previous = self.rows()
        self.file('heat').write_bytes(b'new thermal history')
        changed = self.rows()
        self.assertEqual(previous[0]['sha256'], changed[0]['sha256'])
        self.assertNotEqual(server.review_snapshot(previous), server.review_snapshot(changed))
        with self.assertRaisesRegex(ValueError, '清单已变化'):
            self.approve(previous)
        with self.assertRaisesRegex(ValueError, '引用不对'):
            self.approve(changed)
        self.cmd('build', 'chain', rc=1)
        self.solve(rc=3)
        self.cmd('build', 'chain', '--tag', 'A', '--force')
        rebuilt = self.rows()
        self.assertEqual('built', rebuilt[0]['state'])
        self.assertNotEqual(rebuilt[0]['sourceBinding'], previous[0]['sourceBinding'])
        self.assertEqual(rebuilt[1], previous[1])
        self.approve(rebuilt)
        self.assertFalse(batch._abq().gate_check(str(self.file('operation', '.inp')))[0])

    def test_impacts_and_history(self):
        self.advance()
        self.advance()
        self.cmd('build', 'chain')
        self.solve()
        self.reload()
        before = Path(C.state_path(self.root, 'chain')).read_bytes()
        for path, count in [(self.file('heat'), 1), (self.file('build'), 2), (self.wall, 6)]:
            data = path.read_bytes()
            path.write_bytes(b'changed')
            self.assertIn('依赖待复核 %d 项' % count, self.cmd('status', 'chain'))
            self.cmd('report', 'chain')
            report = C.read_json(str(Path(C.batch_dir(self.root, 'chain')) / 'report.json'))
            self.assertEqual(sum(bool(r['dependency_issue']) for r in report['rows']), count)
            self.assertTrue(all(r['state'] == 'completed' for r in report['rows']))
            path.write_bytes(data)
        self.assertEqual(before, Path(C.state_path(self.root, 'chain')).read_bytes())

    def test_mixed_construction_versions(self):
        self.advance()
        self.advance()
        # 仅在内存副本模拟施工版本切换；热场仍来自原施工。
        info = self.v['jobs']['build']
        original = Path(info['inp'])
        new = original.with_name('build__A__r2.inp')
        new.write_bytes(original.read_bytes())
        info.update(job=new.stem, revision=2, inp=str(new))
        for suffix in ('.odb', '.res'):
            new.with_suffix(suffix).write_bytes(original.with_suffix(suffix).read_bytes())
        C.get_job(self.st, 'A', 'build').update(job=new.stem, revision=2)
        with self.assertRaisesRegex(C.StageError, 'deformation'):
            S.Audit(self.root, self.p, self.st).resolve(self.v, 'operation')

    def test_24_variants_shared_scope(self):
        # 仅构造已生成记录测试影响传播；不派发作业。
        recipe = dict(RECIPE, params=[dict(tag='v%d' % i) for i in range(24)])
        C.write_json(str(self.case / 'many.json'), recipe)
        self.cmd('plan', '--recipe', 'many.json', '--id', 'many')
        plan, st = C.load_batch(self.root, 'many')
        audit = S.Audit(self.root, plan, st)
        for v in plan['variants']:
            for key, info in v['jobs'].items():
                path = Path(info['inp'])
                path.parent.mkdir(exist_ok=True)
                for ext in ('.inp', '.odb', '.res'):
                    path.with_suffix(ext).write_bytes(info['job'].encode())
                C.set_job(st, v['tag'], key, job=info['job'], state='completed', simulated=True,
                          verdict='PASS', inp_sha256=C.sha256_file(path), sources=audit.resolve(v, key))
        def impacts():
            return S.Audit(self.root, plan, st).impacts(plan['variants'])
        with patch.object(C, 'sha256_file', wraps=C.sha256_file) as sha:
            self.assertFalse(impacts())
            self.assertEqual(sum(Path(call.args[0]) == self.wall for call in sha.call_args_list), 1)
        v = plan['variants'][0]
        for key, expected in [('heat', {'v0/operation'}), ('build', {'v0/operation', 'v0/heat'})]:
            path = Path(v['jobs'][key]['inp']).with_suffix('.odb')
            original = path.read_bytes()
            path.write_bytes(b'new')
            self.assertEqual(set(impacts()), expected)
            path.write_bytes(original)
        self.wall.write_bytes(b'new')
        self.assertEqual(len(impacts()), 72)

    def test_generation_and_dispatch_changes(self):
        self.cmd('build', 'chain')
        rows = self.rows()
        self.approve(rows)
        self.reload()
        args = type('Args', (), {'fake': 'fake_solver.py', 'settings': C.dispatch_settings(self.p, self.st)})()
        runner = batch.Runner(self.root, self.p, self.st, args)
        self.wall.write_bytes(b'changed before dispatch')
        with patch.object(batch.subprocess, 'Popen') as submit:
            state = runner.one_job(self.v, self.p['stages'][0], self.v['jobs']['build'])
            self.assertEqual(state, 'gate_blocked')
            submit.assert_not_called()
        self.wall.write_bytes(b'geometry')
        (self.case / 'gen.py').write_text('# ABQ_PARAMS\n', encoding='utf8')
        self.assertIn('未更新既有输入', self.cmd('build', 'chain', '--force', rc=1))

    def test_next_rechecks_geometry(self):
        self.cmd('build', 'chain')
        self.solve()
        self.wall.write_bytes(b'new')
        self.cmd('next', 'chain', rc=2)
        self.reload()
        self.assertEqual(0, self.st['stage_cursor'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
