"""可选模型库：只在临时目录构造示例，不打开作者组内源文件。"""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/abq'))
import abq
import abq_library as library


class Library(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / library.LIBRARY
        self.template = json.loads((ROOT/'templates/model_profile.example.json').read_text('utf8'))

    def add_group(self, name='example_ring'):
        group = self.folder / name
        src = group / 'source_model'
        src.mkdir(parents=True)
        (src/'ring.inp').write_text('** fixture only\n')
        rec = dict(self.template, source_dir=src.relative_to(self.root).as_posix())
        (group/'model_profile.json').write_text(json.dumps(rec), encoding='utf8')
        return group

    def query(self, *args, code=0):
        with patch.object(abq, 'PROJECT', str(self.root)), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(abq.main(['library', *args]), code, out.getvalue())
        return out.getvalue()

    def test_explicit_summary_only(self):
        group = self.folder / 'summary'
        group.mkdir(parents=True)
        path = group / 'model_profile.json'
        rec = dict(self.template, profile_mode='summary_only')
        for key in ('source_dir', 'source_file'):
            rec.pop(key)
        path.write_text(json.dumps(rec))
        self.add_group()
        out = self.query('内压', '--all')
        self.assertIn('匹配 2 组，跳过 0 组', out)
        self.assertEqual(out.count('仅画像：'), 1)
        self.assertIn('含声明的源文件', out)
        for k in ('source_dir', 'source_file', 'source_files', 'derived_inp', 'profile_mode'):
            path.write_text(json.dumps(dict(rec, **{k: 'wrong'})))
            self.assertIn('跳过 1 组', self.query('--group', 'summary'))
        path.write_text(json.dumps(rec))
        (group / 'source_model').mkdir()
        self.assertIn('跳过 1 组', self.query('--group', 'summary'))

    def test_missing_and_empty(self):
        self.assertIn('未安装', self.query('--all'))
        self.assertFalse(self.folder.exists())
        self.folder.mkdir(parents=True)
        self.assertIn('匹配 0 组', self.query('--all'))
        self.assertFalse(list(self.folder.iterdir()))

    def test_scope(self):
        group = self.add_group()
        self.add_group('other')
        with patch.object(library, 'profile', wraps=library.profile) as read:
            self.assertIn('未读取', self.query())
            self.query('内压', code=2)
            read.assert_not_called()
            result = self.query('内压', '--group', group.name)
            read.assert_called_once_with(group)
        self.assertIn('pending_author_review', result)
        self.assertNotIn('other', result)
        self.assertIn('匹配 0 组', self.query('无此词', '--all'))
        self.assertIn('匹配 2 组', self.query('RING', '--all'))

    def test_skips_damaged_groups(self):
        self.add_group()
        bad = self.add_group('broken')
        (bad/'model_profile.json').write_text('not JSON')
        empty = self.add_group('empty')
        (empty/'source_model/ring.inp').write_bytes(b'')
        self.assertIn('匹配 1 组，跳过 2 组', self.query('--all'))
        self.assertIn('跳过 1 组', self.query('--group', 'missing'))

    def test_multiple_files_and_derived(self):
        g = self.add_group()
        rec = self.template.copy()
        rec['source_files'] = [rec.pop('source_file'), 'state.inp']
        rec['derived_inp'] = rec['source_dir'] + '/export.inp'
        (g/'model_profile.json').write_text(json.dumps(rec))
        for name in ('state.inp', 'export.inp'):
            self.assertIn('跳过 1 组', self.query('--all'))
            (g/'source_model'/name).write_text('** synthetic')
        self.assertIn('匹配 1 组', self.query('--all'))

    def test_wrong_paths(self):
        g = self.add_group()
        for name in ('..', 'a/b', r'a\b', 'C:abc', 'abc.'):
            self.query('--group', name, code=2)
        for change in ({'source_file':'../ring.inp'}, {'source_dir':'other/source_model'},
                       {'derived_inp':self.template['source_dir'] + '/../elsewhere.inp'}):
            (g/'model_profile.json').write_text(json.dumps(dict(self.template, **change)))
            self.assertIn('跳过 1 组', self.query('--all'))

    def test_core_has_no_required_library_links(self):
        for folder in ('docs', 'knowledge', '.dsh/skills', 'cases', 'templates'):
            for file in (ROOT/folder).rglob('*.md'):
                if (ROOT/library.LIBRARY) in file.parents:
                    continue
                self.assertNotRegex(file.read_text('utf-8-sig'), r'\]\([^)]*caes_model_library/', str(file))

    def test_independent_case_index(self):
        with patch.object(library, 'profile', side_effect=AssertionError('unexpected access')), \
                patch.object(abq, 'PROJECT', str(self.root)), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(abq.main(['cases', '--show', 'b05_caes_lined_cavern']), 0)
            self.assertIn('b05_caes_lined_cavern', out.getvalue())


if __name__ == '__main__':
    unittest.main()
