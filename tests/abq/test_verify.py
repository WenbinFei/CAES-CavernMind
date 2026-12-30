"""隔离的合成核查夹具；禁止启动求解器或执行专项脚本。"""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/abq'))
import abq
import abq_verify as V


class Verification(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=ROOT / 'work')
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / '.abq').mkdir()
        self.task = root / 'work' / 'project'
        self.dir = self.task / 'jobs' / 'K1'
        self.dir.mkdir(parents=True)
        self.plan = self.task / 'verification_plan.json'
        self.job = 'operation__K1'
        self.file('.inp').write_bytes(b'*Heading')
        self.file('.odb').write_bytes(b'synthetic')
        self.file('.sta').write_text('Abaqus/Explicit 2025\n' + abq.diag.SUCCESS + '\n', encoding='utf8')
        self.data = {'steps': [{'name': 'S'}], 'frame': {'index': 1}, 'odb_version': '2025'}
        self.enterContext(patch.object(abq, 'run_abaqus', side_effect=AssertionError('solver')))
        self.enterContext(patch.object(abq, 'P'))
        self.extract = self.enterContext(patch.object(abq, 'extract', return_value=(self.data, '')))
        self.record()

    def file(self, ext):
        return self.dir / (self.job + ext)

    def record(self):
        self.sha = V.digest(self.file('.inp'))
        abq.write_runinfo(str(self.dir), self.job, input_sha=self.sha, policy=V.project(self.dir),
                          code=0, timed_out=False, version='Abaqus/Explicit 2025')

    def verify(self, results=None):
        verdict = abq.verify_job(str(self.dir), self.job, results=results)[0]
        self.doc = V.read(self.file('.verify.json'))
        self.assertEqual(verdict, self.doc['verdict'])
        return verdict

    def set_policy(self, mode='not_required', checks=None):
        self.plan.write_text(json.dumps(dict(physical_validation=mode, engineer_statement='合成声明 A9',
                                             checks=checks or {})), encoding='utf8')
        self.record()

    def report(self, name='transfer', status='PASS', criterion='4/4', **extra):
        script = self.dir / 'check.py'
        script.write_text('raise AssertionError("do not execute")', encoding='utf8')
        doc = dict(job=self.job, inp_sha256=self.sha, odb_sha256=V.digest(self.file('.odb')),
                   script=script.name, script_sha256=V.digest(script),
                   items=[dict(name=name, status=status, criterion=criterion, evidence='S 帧1，4个节点逐一比较')])
        doc.update(extra)
        self.file('.checks.json').write_text(json.dumps(doc), encoding='utf8')

    def test_undeclared(self):
        self.assertEqual(self.verify(), 'PASS')
        self.assertEqual(self.doc['policy']['physical_validation'], 'undecided')
        self.assertIn('未声明', V.physical_label(self.doc['policy']))
        self.assertEqual(self.doc['solver_version'], 'Abaqus/Explicit 2025')
        self.assertEqual(self.doc['odb_version'], '2025')
        self.assertEqual(V.receipt(self.dir, self.job, self.sha), self.doc)

    def test_engineer_only(self):
        self.set_policy('required')
        self.assertEqual(self.verify(), 'PASS')
        self.assertIn('工程师', V.physical_label(self.doc['policy']))
        self.assertNotIn('physical_verdict', self.doc)
        for name in ('physical_validation', '物理核验'):
            self.report(name)
            self.assertEqual(self.verify(), 'REVIEW')
        self.report(physical_verdict='PASS')
        self.assertEqual(self.verify(), 'REVIEW')

    def test_illegal_declarations(self):
        for s in ('{"physical_validation":"passed","engineer_statement":"x"}',
                  '{"physical_validation":"not_required"}', '{"physical_pass":true}',
                  '{"checks":{},"checks":{}}', '{"checks":{"*":{"physical_validation":"pass"}}}'):
            self.plan.write_text(s, encoding='utf8')
            with self.assertRaises(ValueError):
                V.project(self.dir)

    def test_no_local_override(self):
        local = self.dir / self.plan.name
        local.write_text('{}', encoding='utf8')
        with self.assertRaises(ValueError):
            V.project(self.dir)
        self.plan.write_text('{}', encoding='utf8')
        with self.assertRaises(ValueError):
            V.project(self.dir)

    def test_exemption_preserves_required_checks(self):
        self.set_policy(checks={'operation__*': {'transfer': '4/4'}})
        self.assertEqual(self.verify(), 'REVIEW')
        self.assertIn('不代表通过', V.physical_label(self.doc['policy']))
        self.report(status='FAIL')
        self.assertEqual(self.verify(), 'FAIL')
        self.report(criterion='3/4')
        self.assertEqual(self.verify(), 'REVIEW')
        self.report()
        self.assertEqual(self.verify(), 'PASS')
        self.assertEqual(len(list((self.dir / '.verify-history' / self.job).glob('*.json'))), 4)

    def test_retry_inherits_criteria(self):
        self.set_policy(checks={self.job: {'transfer': '4/4'}})
        self.assertEqual(V.required(V.project(self.dir), self.job + '__r2'), {'transfer': '4/4'})
        self.set_policy(checks={self.job: {'transfer': '4/4'}, '*': {'transfer': '3/4'}})
        with self.assertRaises(ValueError):
            V.required(V.project(self.dir), self.job)

    def test_policy_change(self):
        self.set_policy('required')
        self.assertEqual(self.verify(), 'PASS')
        self.plan.write_text('{}', encoding='utf8')
        with self.assertRaises(ValueError):
            V.receipt(self.dir, self.job, self.sha)
        self.assertEqual(self.verify(), 'REVIEW')

    def test_binding(self):
        self.report(job='other')
        self.assertEqual(self.verify(), 'REVIEW')
        self.report(odb_sha256='old')
        self.assertEqual(self.verify(), 'REVIEW')
        self.report()
        self.assertEqual(self.verify(), 'PASS')
        (self.dir / 'check.py').write_text('# changed', encoding='utf8')
        with self.assertRaises(ValueError):
            V.receipt(self.dir, self.job, self.sha)
        self.assertEqual(self.verify(), 'REVIEW')
        self.file('.checks.json').unlink()
        self.assertEqual(self.verify(), 'REVIEW')

    def test_warnings(self):
        with self.file('.sta').open('a', encoding='utf8') as f:
            f.write('***WARNING: MATERIAL POINT 34 FAILED TO CONVERGE\n\n')
        self.file('.msg').write_text('***WARNING: TEMPERATURE FIELD IGNORED\n', encoding='utf8')
        self.file('.dat').write_text('***WARNING: A 12\n***WARNING: A 13\n***WARNING: A 13\n', encoding='utf8')
        self.record()
        self.assertEqual(self.verify(), 'REVIEW')
        labels = {(w['source'], w['category'], w['count']) for w in self.doc['warnings']}
        self.assertEqual(labels, {('sta', 'material', 1), ('msg', 'transfer', 1),
                                  ('dat', 'unknown', 1), ('dat', 'unknown', 2)})
        self.report(self.doc['warnings'][0]['check_id'])
        self.assertEqual(self.verify(), 'REVIEW')

    def test_warning_explanation(self):
        self.file('.log').write_text('***WARNING: UNKNOWN 12\n', encoding='utf8')
        self.record()
        self.assertEqual(self.verify(), 'REVIEW')
        self.report(self.doc['warnings'][0]['check_id'])
        self.assertEqual(self.verify(), 'PASS(有警告)')
        self.assertEqual(self.doc['warnings'][0]['source'], 'log')
        self.file('.log').unlink()
        with self.assertRaises(ValueError):
            V.receipt(self.dir, self.job, self.sha)
        self.assertEqual(self.verify(), 'REVIEW')

    def test_conflict_and_lock(self):
        self.file('.lck').touch()
        self.assertEqual(self.verify(), 'REVIEW')
        self.file('.lck').unlink()
        with self.file('.sta').open('a', encoding='utf8') as f:
            f.write(abq.diag.NOT_DONE)
        self.record()
        self.assertEqual(self.verify(), 'REVIEW')
        self.assertEqual(self.doc['solver_state'], 'unconfirmed')
        self.extract.assert_not_called()

    def test_odb(self):
        self.extract.return_value = (None, 'unreadable')
        self.assertEqual(self.verify(), 'REVIEW')
        self.extract.assert_called_once()
        self.file('.odb').write_bytes(b'other')
        self.assertEqual(self.verify(), 'REVIEW')
        self.file('.odb').unlink()
        self.assertEqual(self.verify(), 'REVIEW')
        self.extract.assert_called_once()

    def test_wrong_input(self):
        self.file('.inp').write_bytes(b'changed')
        self.assertEqual(self.verify(), 'FAIL')

    def test_results(self):
        path = self.dir / 'numbers.json'
        path.write_text('{"step":{"unresolved_LE":4}}', encoding='utf8')
        self.assertEqual(self.verify([path.name]), 'REVIEW')
        self.assertEqual(self.verify(), 'REVIEW')
        for bad in ('{"a":NaN}', '{"a":[]}', '{"a":false}', '{"a":1,"a":0}'):
            path.write_text(bad, encoding='utf8')
            self.assertEqual(self.verify(), 'FAIL')
        path.write_text('{"step":{"unresolved_LE":0}}', encoding='utf8')
        self.assertEqual(self.verify(), 'PASS')

    def test_history_and_tool_revision(self):
        self.verify()
        with patch.object(V, 'tools', return_value={}):
            with self.assertRaises(ValueError):
                V.receipt(self.dir, self.job, self.sha)
        doc = dict(self.doc, items=[{'level': 'OK', 'text': 'changed'}])
        self.file('.verify.json').write_text(json.dumps(doc), encoding='utf8')
        with self.assertRaises(ValueError):
            V.receipt(self.dir, self.job, self.sha)

    def test_undeclared_criterion_revision(self):
        self.report(status='FAIL')
        self.assertEqual(self.verify(), 'FAIL')
        self.report(criterion='3/4')
        self.assertEqual(self.verify(), 'REVIEW')
        self.assertEqual(self.verify(), 'REVIEW')

    def test_incomplete_summary(self):
        for field in ({'fields': {'LE': {'error': 'missing'}}}, {'history': {'error': 'failed'}}):
            self.extract.return_value = (dict(self.data, **field), '')
            self.assertEqual(self.verify(), 'REVIEW')

    def test_codes(self):
        self.assertEqual([V.exit_code(v) for v in (*V.PASS, 'FAIL', 'REVIEW')], [0, 0, 1, 2])
        self.assertEqual(V.observation('REVIEW'), 'review')


if __name__ == '__main__':
    (ROOT / 'work').mkdir(exist_ok=True)
    unittest.main()
