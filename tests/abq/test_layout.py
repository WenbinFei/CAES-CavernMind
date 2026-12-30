"""案例索引、历史材料隔离和 ODB 参数传递；无需 Abaqus。"""
import contextlib
import io
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/abq'))
import abq
import abq_library
import abq_experience as exp


class Layout(unittest.TestCase):
    def test_cases(self):
        with patch.object(abq, 'CASES', str(ROOT / 'cases')), patch.dict(os.environ, ABQ_CASE_EXCLUDE=''):
            entries = abq.load_cases()
            self.assertEqual(len(entries), 12)
            self.assertEqual(sorted(c['id'][:3] for c in entries),
                             ['b01', 'b02', 'b03', 'b04', 'b05', 'c01', 'c02', 'c03', 'c04', 'c05', 'c06', 'c07'])
            for c in entries:
                folder = Path(c['_dir'])
                self.assertEqual(c['id'], folder.name)
                self.assertEqual(folder.parent.name, c['category'])
                for file in c['files']:
                    self.assertTrue((folder / file).is_file(), file)
            with contextlib.redirect_stdout(io.StringIO()) as log:
                self.assertEqual(abq.main(['cases', '--show', 'u03_lame_ring']), 0)
            self.assertIn('厚壁圆筒', log.getvalue())
            self.assertIn('b02_lame_lined_cavern', log.getvalue())
            with patch.dict(os.environ, ABQ_CASE_EXCLUDE='u03_lame_ring'):
                self.assertEqual(len(abq.load_cases()), 11)

    def test_benchmark_scope(self):
        with patch.object(abq, 'CASES', str(ROOT / 'cases')), patch.dict(os.environ, ABQ_CASE_EXCLUDE=''):
            entries = abq.load_cases()
            self.assertEqual(sorted(c['id'][:3] for c in entries if c['category']=='benchmarks'),
                             ['b01', 'b02', 'b03', 'b04', 'b05'])
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(abq.main(['cases', '--show', 'b02_lame_lined_cavern']), 0)
            self.assertIn('未附历史数值结果', out.getvalue())

    def test_profiles_if_present(self):
        # 完整的组可以有任意数量；目录本身不随核心包提供也应通过。
        library = abq_library.local(abq_library.local(ROOT / 'knowledge') / abq_library.LIBRARY.name)
        if library.exists():
            for group in library.iterdir():
                if group.is_dir():
                    with self.subTest(group=group.name):
                        abq_library.profile(group)

    def test_skills(self):
        paths = list((ROOT / '.dsh/skills').glob('*/SKILL.md'))
        core = set("""abaqus-batch abaqus-beams-shells abaqus-cae-scripting
                      abaqus-contact abaqus-debug abaqus-dynamics
                      abaqus-elements-mesh abaqus-experience abaqus-geotech
                      abaqus-inp-direct abaqus-materials-units abaqus-plan
                      abaqus-postprocess caes-cavern fea-model-intake
                      thermal-field-transfer underground-case-library underground-excavation
                      underground-validation""".split())
        installed = {p.parent.name for p in paths}
        self.assertIn(installed, (core, core | {'multi-model-dispatch'}))
        if 'multi-model-dispatch' in installed:
            for name in ('models.yaml', '使用指南.md'):
                self.assertTrue((ROOT / '.dsh/skills/multi-model-dispatch' / name).is_file())
        for p in paths:
            self.assertIn('name: ' + p.parent.name, p.read_text(encoding='utf-8-sig').split('---')[1])

    def test_snapshot_not_active(self):
        ids = {p.stem for p in (ROOT / 'knowledge/experiences/reviewed_snapshot').glob('*.json')}
        self.assertTrue(ids.isdisjoint(x['id'] for x in exp._knowledge_items(str(ROOT))))

    def test_odb_forwarding(self):
        with patch.object(abq, 'extract', return_value=({'sets': []}, '')) as extract, \
             patch.object(abq.os.path, 'isfile', return_value=True), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(abq.main(['odb', 'example.odb', '--instance', 'ROCK-1', '--sets']), 0)
            self.assertEqual(extract.call_args[0][1], ['--instance', 'ROCK-1'])


if __name__ == '__main__':
    unittest.main()
