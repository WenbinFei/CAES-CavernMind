"""本地预览、审批与输入变更回归测试。仅使用临时目录，不运行求解器。"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools' / 'abq'))
import abq
import preview_server as server


class LocalPreview(unittest.TestCase):
    def test_partial_and_error_decisions(self):
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(server, ROOT=tmp, _cache={}, _sha_cache={}):
            p = Path(tmp) / 'case.inp'
            p.write_text('*Heading\nDemo\n', encoding='ascii')
            mdl, _ = server.get_model(p.name)
            body = dict(path=p.name, status='approved', reviewSha=server.file_sha256(str(p)))
            with patch.object(mdl, 'checks', return_value=[dict(level='error', msg='bad input')]):
                with self.assertRaisesRegex(ValueError, '不能批准'):
                    server.save_review(dict(body, note='known'))
                self.assertTrue(server.save_review(dict(body, status='rejected', note='fix'))['ok'])
            with patch.object(mdl, 'checks', return_value=[dict(level='warn', msg='missing', incomplete=True)]):
                with self.assertRaisesRegex(ValueError, '补查依据'):
                    server.save_review(body)
                entry = server.save_review(dict(body, note='synthetic check'))['entry']
                self.assertEqual(entry['review_gaps'], ['missing'])
            p.write_text('*Heading\nNew version\n', encoding='ascii')
            with self.assertRaisesRegex(ValueError, '重新加载'):
                server.save_review(body)

    def test_b02(self):
        with tempfile.TemporaryDirectory(prefix='cavernmind-preview-') as tmp:
            root = Path(tmp).resolve()
            (root / '.abq').mkdir()
            (root / '.abq/config.json').write_text('{"gate":"human"}', encoding='utf-8')
            d = root / 'work'
            d.mkdir()
            generator = 'gen_b02_ring.py'
            shutil.copyfile(ROOT / 'cases/benchmarks/b02_lame_lined_cavern' / generator, d / generator)
            subprocess.run([sys.executable, generator], cwd=d, check=True)
            inp = d / 'b02_lame_ring.inp'
            path = inp.relative_to(root).as_posix()
            with server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler) as http:
                port = http.server_port
                url = 'http://127.0.0.1:%d' % port
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

                def get(endpoint, data=None):
                    req = urllib.request.Request(url + endpoint, headers={'Content-Type': 'application/json'},
                                                 data=None if data is None else json.dumps(data).encode())
                    with opener.open(req, timeout=10) as response:
                        return json.load(response)

                with patch.multiple(server, ROOT=str(root), PORT=port, _cache={}, _sha_cache={}), \
                     patch.multiple(abq, PREVIEW_PORT=port, PROJECT=str(root)), \
                     patch.dict(os.environ, ABQ_GATE='human', ABQ_EXPERIENCE_OFF='1'):
                    thread = threading.Thread(target=http.serve_forever, daemon=True)
                    thread.start()
                    try:
                        self.assertEqual(get('/api/health')['root'], str(root))
                        self.assertIn(path, [row['path'] for row in get('/api/list')['files']])
                        model = get('/api/model?path=' + path)
                        self.assertTrue(model['reviewSha'])
                        self.assertIn(url, abq.preview_line(str(inp)))
                        self.assertEqual(abq.main(['check', str(inp), '--brief']), 0)
                        self.assertFalse(abq.gate_check(str(inp))[0])
                        self.assertTrue(get('/api/review', {'path': path, 'status': 'approved', 'note': 'test', 'reviewSha': model['reviewSha']})['ok'])
                        self.assertTrue(abq.gate_check(str(inp))[0])
                        with inp.open('ab') as fp:
                            fp.write(b'** changed input\n')
                        self.assertFalse(abq.gate_check(str(inp))[0])
                    finally:
                        http.shutdown()
                        thread.join(5)


if __name__ == '__main__':
    unittest.main()
