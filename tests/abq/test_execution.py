"""No real Abaqus calls, settings changes or approvals. Only temporary fixtures."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/abq'))
import abq
import abq_policy as policy


class SolverDispatch(unittest.TestCase):
    def test_incomplete_mesh_check_is_a_warning(self):
        with tempfile.TemporaryDirectory() as tmp, patch('mesh_quality.compute', side_effect=RuntimeError('test failure')):
            inp = Path(tmp) / 'mesh.inp'
            inp.write_text('*Heading\nTest\n*Node\n1, 0., 0.\n2, 1., 0.\n3, 0., 1.\n*Element, type=CPE3\n1, 1, 2, 3\n', encoding='ascii')
            lines, _, warnings = abq.inp_summary(str(inp), brief=True)
            self.assertGreaterEqual(warnings, 1)
            self.assertTrue(any('[警告] 网格质量检查未完成' in line for line in lines))
            self.assertFalse(any('未找到网格单元' in line or '未发现错误或警告' in line for line in lines))

    def test_one_launch_per_request(self):
        for log, rc, timed_out in [('failed to obtain memory', 1, False),
                                   ('Unable to allocate memory', 2, False),
                                   ('Licensing error', 1, False),
                                   ('unable to allocate', None, True),
                                   ('previous step: unable to allocate; now completed', 0, False)]:
            with self.subTest(log=log), patch.object(abq, 'run_abaqus') as launch, patch.object(abq.time, 'sleep') as wait:
                launch.return_value = (rc, timed_out, 7, log)
                args = (['job=mock'], '.', 'mock.abqlog', 60)
                self.assertIs(abq.run_solver(*args), launch.return_value)
                launch.assert_called_once_with(*args)
                wait.assert_not_called()

    def test_low_memory_stops_before_launch(self):
        with patch.object(abq, 'commit_headroom_gb', return_value=0), patch.object(abq.time, 'time', side_effect=[0, 91]), \
                patch.object(abq.subprocess, 'Popen') as launch, patch('builtins.print'):
            with self.assertRaises(abq.LowMemory):
                abq.run_solver(['job=mock'], '.', 'mock.abqlog', 60)
            launch.assert_not_called()


class Preflight(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.inp = Path(temp) / 'probe.inp'
        self.inp.write_text('*Heading\nProbe\n', encoding='ascii')
        self.enterContext(patch.object(abq, 'P'))
        self.enterContext(patch.object(abq, 'record_experience'))
        self.solver = self.enterContext(patch.object(abq, 'run_solver', side_effect=AssertionError('unexpected launch')))
        self.enterContext(patch.object(abq, 'run_abaqus', side_effect=AssertionError('unexpected launch')))

    def test_parser_failure_and_errors_stop_both_commands(self):
        for data in [dict(side_effect=ValueError('unreadable')), dict(return_value=(['error'], 1, 0))]:
            with patch.object(abq, 'inp_summary', **data):
                for cmd in ('run', 'datacheck'):
                    for opts in ([], ['--force']):
                        self.assertEqual(abq.main([cmd, str(self.inp)] + opts), 1)
        self.solver.assert_not_called()

    def test_missing_include_stops_submission(self):
        self.inp.write_text('*Heading\n*Include, input=absent.inp\n', encoding='ascii')
        self.assertGreater(abq.inp_summary(str(self.inp), brief=True)[1], 0)
        self.assertEqual(abq.main(['datacheck', str(self.inp)]), 1)
        self.assertEqual(abq.main(['run', str(self.inp)]), 1)

    def test_ordinary_warning_does_not_replace_approval(self):
        with (patch.object(abq, 'inp_summary', return_value=(['warning'], 0, 1)),
              patch.object(abq, 'gate_check', return_value=(False, ['not approved'])) as gate):
            self.assertEqual(abq.main(['run', str(self.inp)]), 3)
            gate.assert_called_once()
        self.solver.assert_not_called()

    def test_partial_requires_same_gaps_note_and_live_gate(self):
        def partial(path, brief, gaps):
            gaps.append('missing mesh check')
            return ['incomplete'], 0, 1
        valid = dict(status='approved', review_gaps=['missing mesh check'], note='alternate check')
        with patch.object(abq, 'inp_summary', side_effect=partial), patch.object(abq, 'review_entry') as review:
            self.assertTrue(abq.precheck(str(self.inp), False, diagnostic=True))
            for entry, current in [(None, False), (valid, False), (dict(valid, note=' '), True),
                                   (dict(valid, review_gaps=['different']), True), (dict(valid, status='rejected'), True)]:
                review.return_value = entry, current
                self.assertEqual(abq.main(['run', str(self.inp)]), 1)
            review.return_value = valid, True
            with patch.object(abq, 'gate_check', return_value=(False, ['sources changed'])) as gate:
                self.assertEqual(abq.main(['run', str(self.inp)]), 3)
                gate.assert_called_once()
            self.solver.assert_not_called()


class Execution(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=ROOT / 'work')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / '.abq').mkdir()
        self.config = self.root / '.abq/config.json'
        self.config.write_text('{"gate":"human"}', encoding='utf8')
        self.inp = self.root / 'mock.inp'
        self.inp.write_bytes(b'*Heading')
        self.script = self.root / 'mock.py'
        self.script.write_bytes(b'# dummy')
        self.enterContext(patch.dict(os.environ, ABQ_GATE='human'))
        self.enterContext(patch.object(abq, 'P'))
        self.enterContext(patch.object(abq, 'record_experience'))
        self.enterContext(patch.object(abq, 'precheck', return_value=True))
        self.enterContext(patch.object(abq, 'memory_arg', return_value=None))
        self.enterContext(patch.object(abq, 'print_diag'))
        self.launch = self.enterContext(patch.object(abq, 'run_abaqus', return_value=(0, False, 1, '')))
        self.solver = self.enterContext(patch.object(abq, 'run_solver', return_value=(0, False, 1, '')))

    def test_sweep_migration_only(self):
        for args in [[], [str(self.script), '--set', 'SEED=1,2', '--base', 'mock']]:
            self.assertEqual(abq.main(['sweep'] + args), 2)
        self.launch.assert_not_called()
        self.solver.assert_not_called()

    def test_python_errors(self):
        for rc, timeout, log in [(2, False, ''), (2, False, 'ERROR: RF not in frame; available = []'),
                                 (0, False, 'ERROR: bad step'), (0, True, ''), (0, False, 'ValueError: no data')]:
            self.launch.return_value = (rc, timeout, 1, log)
            self.assertEqual(abq.main(['python', str(self.script)]), 1)

    def test_expected_file(self):
        args = ['python', str(self.script), 'job.odb', 'S', '-1', 'out.csv', 'PART-1:WALL', '1,2', '--expect', 'out.csv']
        self.assertEqual(abq.main(args), 1)
        target = self.root / 'out.csv'
        target.write_bytes(b'old')
        self.assertEqual(abq.main(args), 1)
        def output(*a):
            target.write_bytes(b'new data')
            return (0, False, 1, 'ok')
        self.launch.side_effect = output
        self.assertEqual(abq.main(args), 0)
        self.assertNotIn('--expect', self.launch.call_args.args[0])

    def test_cae_requires_new_input(self):
        self.launch.return_value = (0, False, 1, '')
        self.assertNotEqual(abq.main(['script', str(self.script)]), 0)
        def write(*a):
            self.inp.write_bytes(b'*Heading\n** updated')
            return (2, False, 1, '')
        self.launch.side_effect = write
        self.assertNotEqual(abq.main(['script', str(self.script)]), 0)

    def test_datacheck(self):
        success = 'Abaqus JOB mock COMPLETED'
        for rc, timeout, log in [(2, False, 'DATA CHECK NOT COMPLETED'), (2, False, success),
                                 (0, False, 'Abaqus JOB other COMPLETED'), (0, True, success),
                                 (0, False, 'NOT COMPLETED\n' + success)]:
            self.solver.return_value = rc, timeout, 1, log
            self.assertEqual(abq.main(['datacheck', str(self.inp)]), 1)
        self.solver.return_value = (0, False, 1, success)
        self.assertEqual(abq.main(['datacheck', str(self.inp)]), 0)

    def test_approval_required(self):
        self.assertFalse(abq.gate_check(str(self.inp))[0])
        self.config.unlink()
        self.assertEqual(abq.main(['run', str(self.inp)]), 3)
        for cfg in ('{', '{}', '{"gate":"off"}', '{"gate":"human","resources":{"max_parallel_jobs":false}}'):
            self.config.write_text(cfg, encoding='utf8')
            self.assertEqual(abq.main(['run', str(self.inp)]), 3)
        self.solver.assert_not_called()

    def test_config_read_only(self):
        old = self.config.read_bytes()
        with patch.object(abq, 'workspace_root', return_value=str(self.root)):
            self.assertEqual(abq.main(['gate', 'status']), 0)
            for mode in ['on', 'off']:
                self.assertEqual(abq.main(['gate', mode]), 3)
            with patch.dict(os.environ, ABQ_GATE='off'):
                self.assertEqual(abq.main(['gate', 'status']), 3)
                self.assertEqual(abq.main(['run', str(self.inp)]), 3)
        self.assertEqual(old, self.config.read_bytes())
        self.solver.assert_not_called()

    def test_limits(self):
        self.assertEqual(policy.limits(self.root), {'max_cpus_per_job': 4, 'max_parallel_jobs': 8})
        for cfg in ({'max_cpus_per_job': -1}, {'max_parallel_jobs': 0}, {'max_jobs': 8},
                    {'max_cpus_per_job': 2.2}, {'max_parallel_jobs': '8'}):
            self.config.write_text(json.dumps({'gate': 'human', 'resources': cfg}), encoding='utf8')
            with self.assertRaises(ValueError):
                policy.limits(self.root)
        self.config.write_text('{"gate":"human","resources":{"max_cpus_per_job":6}}', encoding='utf8')
        policy.validate(policy.limits(self.root), 6, 8)
        with self.assertRaises(ValueError):
            policy.validate(policy.limits(self.root), 6, 9)

    def test_single_limit_and_stale_odb(self):
        self.inp.with_suffix('.sta').write_text(abq.diag.SUCCESS, encoding='utf8')
        self.inp.with_suffix('.odb').write_bytes(b'old')
        with patch.object(abq, 'gate_check', return_value=(True, [])):
            args = ['run', str(self.inp), '--force-cpus', '--no-post']
            self.assertEqual(abq.main(args + ['--cpus', '5']), 2)
            self.solver.assert_not_called()
            self.config.write_text('{"gate":"human","resources":{"max_cpus_per_job":6}}', encoding='utf8')
            self.assertEqual(abq.main(args + ['--cpus', '5']), 2)
            self.assertIn('cpus=5', self.solver.call_args.args[0])
            self.assertIsNone(abq.read_runinfo(str(self.root), 'mock')['odb_sha256'])


if __name__ == '__main__':
    (ROOT / 'work').mkdir(exist_ok=True)
    unittest.main()
