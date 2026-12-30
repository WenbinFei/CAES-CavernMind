"""B02 独立演练：只测试建模和模拟取数，不启动 DSH、审批服务或求解器。"""
import contextlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace as Obj
import unittest
from unittest.mock import patch

import test_batch as fixture
import abq

C = fixture.C
SOURCE = Path(fixture.PROJECT) / 'cases/benchmarks/b02_lame_lined_cavern'
sys.path.insert(0, str(SOURCE / 'parametric'))
import postprocess


class Demo(unittest.TestCase):
    def setUp(self):
        root, case = fixture.make_workspace()
        self.root, self.case = Path(root), Path(case)
        self.assertEqual(self.root.resolve().parent, (Path(fixture.PROJECT) / 'work').resolve())
        self.assertTrue(self.root.name.startswith('_batch_test_'))
        self.addCleanup(shutil.rmtree, self.root)
        self.study = self.case / 'parametric'
        shutil.copy2(SOURCE / 'gen_b02_ring.py', self.case)
        shutil.copytree(SOURCE / 'parametric', self.study)

    def test_result_layout(self):
        cases = SOURCE.parents[1]
        archived = list(cases.glob('*/*/reference_results/*.json'))
        self.assertEqual(archived, [])
        self.assertEqual(list(cases.rglob('reference_results')), [])
        for path in (cases / 'benchmarks').glob('*/case.json'):
            meta = json.loads(path.read_text(encoding='utf-8'))
            self.assertNotIn('verified', meta)
            self.assertFalse(any('reference_results/' in f for f in meta['files']))
        for name in ['reference_b05a.json', 'reference_b05b_heat.json']:
            self.assertTrue((SOURCE.parent / 'b05_caes_lined_cavern' / name).is_file())
        self.assertFalse((self.case / 'b02_results.json').exists())
        code, _ = fixture.run(['plan', '--recipe', 'batch_recipe.json', '--params', 'params.csv'], self.study)
        self.assertEqual(code, 3)  # 没有本次合格基线

    def test_build(self):
        job = 'b02_lame_ring'
        subprocess.run([sys.executable, 'gen_b02_ring.py'], cwd=self.case, check=True)
        inp = self.case / (job + '.inp')
        original = inp.read_bytes()
        # 仅在独立的临时工作区提供合成回执，不提交任何实际求解。
        (self.case / (job + '.odb')).write_bytes(b'synthetic baseline')
        (self.case / (job + '.sta')).write_text(' THE ANALYSIS HAS COMPLETED SUCCESSFULLY\n')
        abq.write_runinfo(str(self.case), job, input_sha=C.sha256_file(inp),
                          policy=C.project_policy(str(self.case)), code=0, timed_out=False, version=None)
        abq.verify_job(str(self.case), job, data={
            'steps': [{'name':'LOAD', 'nFrames':2, 'procedure':'STATIC', 'timePeriod':1}],
            'frame': {'index':1, 'step':'LOAD', 'frameValue':1}})
        C.set_reviews(str(self.root), [{'path':'case/' + inp.name, 'status':'approved', 'note':'synthetic'}])
        for args in [['baseline', job], ['plan', '--recipe', 'batch_recipe.json', '--params', 'params.csv'],
                     ['build', 'b02_thickness', '--all']]:
            code, output = fixture.run(args, self.case if args[0] == 'baseline' else self.study)
            self.assertEqual(code, 0, output)
        plan = C.read_json(self.root / '.abq/batch/b02_thickness/plan.json', {})
        self.assertEqual([v['tag'] for v in plan['variants']], ['P01','P02','P03'])
        for v, t in zip(plan['variants'], [0.2, 0.25, 0.3]):
            name = job + '__' + v['tag']
            wd = self.root / v['dir']
            variant = wd / (name + '.inp')
            m = C.read_json(wd / (name + '_meta.json'), {})
            self.assertEqual(m['job'], name)
            self.assertEqual(m['inp_sha256'], C.sha256_file(variant))
            self.assertEqual((m['n_nodes'], m['n_elements'], m['pressure_Pa']), (715,640,4e6))
            self.assertAlmostEqual(m['b_m'], 2 + t)
            self.assertIn('651, %g, 0\n' % (2 + t), variant.read_text())
            self.assertEqual(original == variant.read_bytes(), t == 0.2)
            self.assertFalse(list(wd.glob('*.odb')))
            self.assertFalse(list(wd.glob('*_response.json')))
        self.assertEqual(inp.read_bytes(), original)

    def generate(self, t, job='test__P02'):
        wd = self.study / 'scratch'
        wd.mkdir(exist_ok=True)
        env = dict(os.environ, ABQ_PARAMS=json.dumps(dict(JOB=job, LINING_T=t, ABQ_TAG='P02', ABQ_VARIANT_DIR=str(wd))))
        return subprocess.run([sys.executable, str(self.study/'generate.py')], cwd=wd, env=env, capture_output=True)

    def test_reject(self):
        for t, job in [(0, 'zero'), (-1, 'neg'), ('nan', 'nan'), (0.25, 'b02_lame_ring'), (0.25, '../bad')]:
            self.assertNotEqual(self.generate(t, job).returncode, 0)
        self.assertEqual(self.generate(0.25).returncode, 0)
        self.assertNotEqual(self.generate(0.3).returncode, 0)

    def test_read_synthetic(self):
        self.assertEqual(self.generate(0.25).returncode, 0)
        job = 'test__P02'
        with contextlib.chdir(self.study / 'scratch'):
            m = postprocess.read(job + '_meta.json')
            pos = {1:(2,0), 65:(0,2), 651:(2.25,0)}
            inst = Obj(getNodeFromLabel=lambda n: Obj(coordinates=pos[n]))
            us = [Obj(nodeLabel=1, data=(0.0003,0)), Obj(nodeLabel=65, data=(0,0.00031))]
            field = Obj(getSubset=lambda region: Obj(values=us))
            frame = Obj(frameValue=1.0, fieldOutputs={'U':field})
            odb = Obj(rootAssembly=Obj(instances={'ring':inst}), steps={'LOAD':Obj(frames=[frame])}, close=lambda:None)
            Path(job + '.odb').write_bytes(b'simulated')
            C.write_json(job + '.runinfo.json', dict(job=job, run_id='mock', solver_exit=0, timed_out=False,
                         inpSha256=m['inp_sha256'], odb_sha256=postprocess.digest(job + '.odb')))
            with patch.dict(sys.modules, odbAccess=Obj(openOdb=lambda **kw:odb)):
                pos[651] = (2.2,0)
                with self.assertRaises(ValueError): postprocess.main(job)
                pos[651] = (2.25,0)
                frame.frameValue = 0.9
                with self.assertRaises(ValueError): postprocess.main(job)
                frame.frameValue = 1.0
                Path(job + '.odb').write_bytes(b'wrong run')
                with self.assertRaises(ValueError): postprocess.main(job)
                Path(job + '.odb').write_bytes(b'simulated')
                postprocess.main(job)
                result = postprocess.read(job + '_response.json')
                self.assertAlmostEqual(result['inner_x_mm'], 0.3)
                self.assertAlmostEqual(result['inner_y_mm'], 0.31)
                self.assertAlmostEqual(result['lame_mm'], m['u_inner_m'] * 1000)
                with self.assertRaises(ValueError): postprocess.main(job)


if __name__ == '__main__':
    unittest.main()
