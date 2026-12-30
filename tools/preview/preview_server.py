# -*- coding: utf-8 -*-
"""Local preview server: watches a workspace for *.inp and serves an Abaqus-style read-only viewer
with a review / approval gate.

    py.cmd tools/preview/preview_server.py [--port 8767] [--max-auto-mb 60]

Local workspace only. The server listens on IPv4 loopback.

Standard library only.

Endpoints
    GET  /                      the viewer page
    GET  /api/list              *.inp files of the workspace, newest first
    GET  /api/model?path=       parsed model as JSON (gzip).  Files above the automatic size limit
                                answer {tooLarge: true, ...} instead; add &force=1 (page only) to parse
                                them anyway, which is still refused when memory is short
    GET  /api/highlight?path=&kind=&name=
    GET  /api/symbols?path=&step=
    GET  /api/review?path=      stored review decision + whether it still matches the file
    POST /api/review            {path, status: approved|rejected, note, comments[, dryRun]}

Review state lives in <root>/.abq/review.json and <root>/.abq/review/<inp base name>.md.

Memory: at most one parsed model is kept, and it is released before the next one is parsed.
"""
import argparse
import datetime
import gc
import hashlib
import json
import os
import socket
import sys
import threading
import time
import traceback
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import inp_model  # noqa: E402

# not scanned: tooling, benchmark scratch (.dsh-eval), fetched reference examples (refs)
SKIP_DIRS = {'.git', 'node_modules', '__pycache__', '.dsh', '.agents', '.abq', 'tools', 'knowledge', 'cases', '.dsh-eval', 'refs'}
MAX_FILES = 500
MAX_POST = 256 * 1024
MIME = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
        '.css': 'text/css; charset=utf-8', '.png': 'image/png', '.svg': 'image/svg+xml'}

ROOT = None
PORT = 8767
LIMIT_MB = None             # automatic parse limit; None = inp_model.max_auto_mb()
_cache = {}                 # path -> (key, model, gzip body, review SHA-256)   -- never more than one entry
_lock = threading.Lock()
_sha_cache = {}
_review_lock = threading.Lock()


def limit_mb():
    return LIMIT_MB if LIMIT_MB else inp_model.max_auto_mb()


def list_inps(only_dir=None):
    """*.inp files (newest first) + the folder's immediate subfolders.

    only_dir limits the search to that folder **and everything under it** (Explorer-like: going up a
    level lists every INP in that branch), and reports its immediate subdirectories so the page can
    offer "enter subfolder".  Without only_dir the whole workspace is scanned, as before.
    -> {'files': [...], 'dirs': [...]}
    """
    out, dirs = [], []
    root = os.path.realpath(ROOT)
    if only_dir:
        base = os.path.realpath(os.path.join(ROOT, only_dir))
        if os.path.commonpath([base, root]) != root or not os.path.isdir(base):
            return {'files': [], 'dirs': []}
        try:
            dirs = sorted(d for d in os.listdir(base)
                          if d not in SKIP_DIRS and os.path.isdir(os.path.join(base, d)))
        except OSError:
            dirs = []
        walk = os.walk(base)
    else:
        walk = os.walk(ROOT)
    for d, dnames, files in walk:
        dnames[:] = [x for x in dnames if x not in SKIP_DIRS]
        for f in files:
            if f.lower().endswith('.inp'):
                p = os.path.join(d, f)
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                out.append({'path': os.path.relpath(p, ROOT).replace('\\', '/'), 'mtime': st.st_mtime,
                            'size': st.st_size})
                if len(out) >= MAX_FILES:
                    break
        if len(out) >= MAX_FILES:
            break
    out.sort(key=lambda x: -x['mtime'])
    return {'files': out, 'dirs': dirs}


def resolve(rel):
    p = os.path.realpath(os.path.join(ROOT, rel))
    root = os.path.realpath(ROOT)
    if os.path.commonpath([p, root]) != root or not p.lower().endswith('.inp') or not os.path.isfile(p):
        raise ValueError('无效的文件路径: %s' % rel)
    return p


class TooLarge(Exception):
    def __init__(self, info):
        Exception.__init__(self, info.get('reason') or 'too large')
        self.info = info


def too_large_info(rel, size_bytes, refused=None):
    avail = inp_model.available_commit_gb()
    est = inp_model.estimate_memory_gb(size_bytes)
    info = {'tooLarge': True, 'path': rel, 'file': os.path.basename(rel),
            'sizeMB': round(size_bytes / 1048576.0, 1), 'limitMB': limit_mb(),
            'estimatedMemoryGB': round(est, 1), 'reserveGB': inp_model.MEMORY_RESERVE_GB,
            'availableCommitGB': None if avail is None else round(avail, 1)}
    info['canForce'] = avail is None or avail >= est + inp_model.MEMORY_RESERVE_GB
    if refused:
        info['refused'] = True
        info['reason'] = refused
    return info


def get_model(rel, force=False):
    """-> (model, gzip body of the view).  Raises TooLarge for files that must not be parsed now."""
    p = resolve(rel)
    st = os.stat(p)
    key = (st.st_mtime_ns, st.st_size)
    with _lock:
        hit = _cache.get(p)
        if hit and hit[0] == key:
            return hit[1], hit[2]
        if st.st_size > limit_mb() * 1048576.0 and not force:
            raise TooLarge(too_large_info(rel, st.st_size))
        _cache.clear()              # release the previous model before parsing the next one
        gc.collect()
        t0 = time.time()
        review_sha = file_sha256(p, refresh=True)
        try:
            mdl = inp_model.Model(p, force=force, max_auto_mb=limit_mb())
        except inp_model.TooLargeError as e:            # the files it includes push it over the limit
            raise TooLarge(too_large_info(rel, int(e.size_mb * 1048576)))
        except inp_model.MemoryRefusedError as e:
            raise TooLarge(too_large_info(rel, int(e.size_mb * 1048576), str(e)))
        except MemoryError:
            gc.collect()
            raise TooLarge(too_large_info(rel, st.st_size, '解析时内存不足, 已放弃并释放'))
        extra = {'path': rel, 'mtime': st.st_mtime, 'size': st.st_size, 'reviewSha': review_sha,
                 'parseSeconds': round(time.time() - t0, 2)}
        gz = zlib.compressobj(1, zlib.DEFLATED, 31)
        parts = []
        try:
            for piece in mdl.view_json_iter(extra):
                parts.append(gz.compress(piece))
            parts.append(gz.flush())
        except MemoryError:
            del mdl, parts
            gc.collect()
            raise TooLarge(too_large_info(rel, st.st_size, '生成视图时内存不足, 已放弃并释放'))
        body = b''.join(parts)
        _cache[p] = (key, mdl, body, review_sha)
        return mdl, body


# ---------------------------------------------------------------- review state
def abq_dir():
    return os.path.join(os.path.realpath(ROOT), '.abq')


def inside_abq(path):
    base = abq_dir()
    return os.path.commonpath([os.path.realpath(path), base]) == base


def split_host(host):
    """'name:port' / '[::1]:port' / 'name' -> (name, port or '')"""
    if host.startswith('['):
        i = host.find(']')
        if i < 0:
            return host, ''
        rest = host[i + 1:]
        return host[:i + 1], (rest[1:] if rest.startswith(':') else '')
    name, _, port = host.rpartition(':')
    if not port or not port.isdigit():
        return host, ''
    return name, port


def file_sha256(p, *, refresh=False):
    st = os.stat(p)
    key = (p, st.st_mtime_ns, st.st_size)
    hit = _sha_cache.get(p)
    if not refresh and hit and hit[0] == key:
        return hit[1]
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        while True:
            chunk = f.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
    _sha_cache[p] = (key, h.hexdigest())
    return h.hexdigest()


def load_reviews():
    p = os.path.join(abq_dir(), 'review.json')
    try:
        with open(p, encoding='utf-8') as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get('files'), dict):
            return data
    except (OSError, ValueError):
        pass
    return {'version': 1, 'files': {}}


def write_atomic(path, text):
    if not inside_abq(path):
        raise ValueError('拒绝写入 .abq 目录之外: %s' % path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = '%s.%d.tmp' % (path, os.getpid())
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def review_state(rel):
    p = resolve(rel)
    entry = load_reviews()['files'].get(rel)
    sha = file_sha256(p)
    current = bool(entry) and entry.get('sha256') == sha
    state = 'none' if not entry else (entry.get('status') if current else 'stale')
    return {'path': rel, 'entry': entry, 'current': current, 'sha256': sha, 'state': state}


def clean_text(v, limit):
    return str(v if v is not None else '').replace('\r\n', '\n').replace('\r', '\n').strip()[:limit]


def review_markdown(rel, entry, checks=None):
    """the 审查意见单: what the analyst decided, in a form an LLM agent can act on directly"""
    approved = entry['status'] == 'approved'
    out = ['# 审查意见单：%s' % os.path.basename(rel), '',
           '- 文件：`%s`' % rel,
           '- 结论：**%s**' % ('批准求解' if approved else '退回修改'),
           '- 时间：%s' % entry['decidedAt'],
           '- 文件指纹 (sha256)：`%s`' % entry['sha256'], '']
    comments = entry.get('comments') or []
    if comments:
        out += ['## 需要修改的项目（%d 项）' % len(comments), '']
        for i, c in enumerate(comments, 1):
            out += ['%d. 对象：%s' % (i, c.get('target') or '（未指明）'),
                    '   - 当前值：%s' % (c.get('current') or '（未填）'),
                    '   - 要求改为：%s' % (c.get('note') or '（未填）')]
        out.append('')
    elif not approved:
        out += ['## 需要修改的项目', '', '（没有逐项标注，见下面的总体意见）', '']
    out += ['## 总体意见', '', entry.get('note') or '（无）', '']
    if entry.get('review_gaps'):
        out += ['## 需补查的项目', ''] + ['- ' + x for x in entry['review_gaps']] + ['']
    if checks and not approved:
        bad = [c for c in checks if c['level'] in ('error', 'warn')]
        if bad:
            out += ['## 预览工具体检中的错误与警告（供参考）', '']
            for c in bad[:12]:
                out.append('- [%s] %s' % ('错误' if c['level'] == 'error' else '警告', c['msg']))
            if len(bad) > 12:
                out.append('- … 另有 %d 条' % (len(bad) - 12))
            out.append('')
    if approved:
        out += ['> 本批准只对上面指纹对应的文件内容有效；文件一旦改动，需要重新审查。', '']
    else:
        out += ['> 请按上面各项修改建模脚本，重新写出 INP 后再提交审查；未列出的内容不要改动。', '']
    return '\n'.join(out)


def save_review(body):
    rel = clean_text(body.get('path'), 1000).replace('\\', '/')
    p = resolve(rel)
    status = body.get('status')
    if status not in ('approved', 'rejected'):
        raise ValueError('status 只能是 approved 或 rejected')
    comments = []
    raw = body.get('comments') or []
    if not isinstance(raw, list):
        raise ValueError('comments 必须是数组')
    for c in raw[:200]:
        if isinstance(c, dict):
            item = {'target': clean_text(c.get('target'), 500), 'current': clean_text(c.get('current'), 2000),
                    'note': clean_text(c.get('note'), 2000)}
            if item['target'] or item['note']:
                comments.append(item)
    entry = {'sha256': file_sha256(p, refresh=True), 'status': status,
             'decidedAt': datetime.datetime.now().isoformat(timespec='seconds'),
             'note': clean_text(body.get('note'), 8000), 'comments': comments}
    checks = None
    with _lock:
        hit = _cache.get(p)
        if hit is not None:
            try:
                checks = hit[1].checks()
            except Exception:
                checks = None
    if status == 'approved' and not body.get('dryRun'):
        if (not hit or checks is None or hit[3] != entry['sha256']
                or body.get('reviewSha') != entry['sha256']):
            raise ValueError('当前输入与预览不一致或检查不可用，请重新加载并核对。')
        if any(c['level'] == 'error' for c in checks):
            raise ValueError('静态检查有错误，不能批准。请退回修改并重新检查。')
        gaps = [c['msg'] for c in checks if c.get('incomplete')]
        if gaps:
            if not entry['note'].strip():
                raise ValueError('请工程师在总体意见中注明未完成项、补查依据和适用范围。')
            entry['review_gaps'] = gaps
    md = review_markdown(rel, entry, checks)
    base = os.path.splitext(os.path.basename(p))[0]
    md_path = os.path.join(abq_dir(), 'review', base + '.md')
    res = {'ok': True, 'path': rel, 'entry': entry, 'markdown': md,
           'mdPath': os.path.relpath(md_path, os.path.realpath(ROOT)).replace('\\', '/')}
    if body.get('dryRun'):
        res['dryRun'] = True
        return res
    with _review_lock:
        data = load_reviews()
        data['version'] = 1
        data['files'][rel] = entry
        write_atomic(os.path.join(abq_dir(), 'review.json'), json.dumps(data, ensure_ascii=False, indent=1) + '\n')
        write_atomic(md_path, md)
    res.update({'current': True, 'state': status})
    return res


# ---------------------------------------------------------------- HTTP
class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, ctype, encoding=None, extra=None):
        try:
            self.send_response(code)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            if encoding:
                self.send_header('Content-Encoding', encoding)
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionError):
            pass

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode('utf-8'),
                   'application/json; charset=utf-8')

    def _own_origins(self):
        s = {'http://127.0.0.1:%d' % PORT, 'http://localhost:%d' % PORT, 'http://[::1]:%d' % PORT}
        return s

    def _host_ok(self):
        """only answer when addressed as this machine (a page on another site cannot rebind a name to us)"""
        name, port = split_host((self.headers.get('Host') or '').strip().lower())
        if port and port != str(PORT):
            return False
        if name in ('127.0.0.1', 'localhost', '[::1]'):
            return True
        return False

    def _same_origin(self):
        """an Origin naming the very host we were reached at is same-origin by definition"""
        origin = self.headers.get('Origin')
        if origin is None:
            return True
        o = origin.strip().lower()
        if o in self._own_origins():
            return True
        u = urlparse(o)
        if not u.netloc:
            return False
        oname, oport = split_host(u.netloc.lower())
        hname, hport = split_host((self.headers.get('Host') or '').strip().lower())
        if oname != hname:
            return False
        return not (oport and hport) or oport == hport

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if not self._host_ok():
                return self._json({'error': 'forbidden host'}, 403)
            if u.path == '/favicon.ico':            # browsers ask for it; no icon, no error in the console
                return self._send(204, b'', 'image/x-icon')
            if u.path == '/api/health':
                return self._json({'ok': True, 'pid': os.getpid(), 'root': ROOT, 'maxAutoMB': limit_mb(),
                                   'cached': [os.path.basename(k) for k in _cache]})
            if u.path == '/':
                return self._file(os.path.join(HERE, 'static', 'index.html'))
            if u.path.startswith('/static/'):
                name = os.path.basename(u.path)
                return self._file(os.path.join(HERE, 'static', name))
            if u.path == '/api/list':
                L = list_inps(q.get('dir'))
                return self._json({'root': ROOT, 'files': L['files'], 'dirs': L['dirs'],
                                   'maxAutoMB': limit_mb()})
            if u.path == '/api/model':
                # parsing an oversized file is an explicit act of the page itself, never of a link
                force = q.get('force') == '1' and self.headers.get('X-Abq-Preview') == '1' and self._same_origin()
                try:
                    body = get_model(q['path'], force)[1]
                except TooLarge as e:
                    return self._json(e.info)
                if 'gzip' in (self.headers.get('Accept-Encoding') or ''):
                    return self._send(200, body, 'application/json; charset=utf-8', 'gzip')
                return self._send(200, zlib.decompress(body, 31), 'application/json; charset=utf-8')
            if u.path == '/api/highlight':
                try:
                    mdl = get_model(q['path'])[0]
                except TooLarge as e:
                    return self._json(e.info)
                with _lock:
                    body = mdl.highlight_json(q.get('kind', ''), q.get('name', ''))
                return self._send(200, body, 'application/json; charset=utf-8')
            if u.path == '/api/symbols':
                try:
                    mdl = get_model(q['path'])[0]
                except TooLarge as e:
                    return self._json(e.info)
                with _lock:
                    return self._json(mdl.symbols(int(q.get('step', '-1')), kind=q.get('kind'), name=q.get('name')))
            if u.path == '/api/review':
                return self._json(review_state(q['path']))
            self._json({'error': 'not found'}, 404)
        except Exception as e:  # report to the page instead of dying
            self._json({'error': '%s: %s' % (type(e).__name__, e),
                        'trace': traceback.format_exc().splitlines()[-6:]}, 500)

    def do_POST(self):
        u = urlparse(self.path)
        try:
            n = int(self.headers.get('Content-Length') or 0)
            if not self._host_ok():
                return self._reject(403, 'forbidden host', n)
            if not self._same_origin():
                return self._reject(403, '跨站请求被拒绝 (Origin 不是本服务)', n)
            ctype = (self.headers.get('Content-Type') or '').split(';')[0].strip().lower()
            if ctype != 'application/json':
                return self._reject(415, 'Content-Type 必须是 application/json', n)
            if n <= 0 or n > MAX_POST:
                return self._reject(413, '请求体为空或过大', n)
            raw = self.rfile.read(n)
            if u.path != '/api/review':
                return self._json({'error': 'not found'}, 404)
            try:
                body = json.loads(raw.decode('utf-8'))
            except (ValueError, UnicodeDecodeError):
                return self._json({'error': '请求体不是合法的 JSON'}, 400)
            if not isinstance(body, dict):
                return self._json({'error': '请求体必须是 JSON 对象'}, 400)
            try:
                return self._json(save_review(body))
            except ValueError as e:
                return self._json({'error': str(e)}, 400)
        except Exception as e:
            self._json({'error': '%s: %s' % (type(e).__name__, e),
                        'trace': traceback.format_exc().splitlines()[-6:]}, 500)

    def _reject(self, code, msg, n):
        # the body is not read: close the connection so that it cannot be taken for the next request
        self.close_connection = True
        self._json({'error': msg}, code)

    def _file(self, p, extra=None):
        if not os.path.isfile(p):
            return self._json({'error': 'not found'}, 404)
        with open(p, 'rb') as f:
            body = f.read()
        self._send(200, body, MIME.get(os.path.splitext(p)[1].lower(), 'application/octet-stream'), None, extra)


def main():
    global ROOT, PORT, LIMIT_MB
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=os.path.abspath(os.path.join(HERE, '..', '..')))
    ap.add_argument('--port', type=int, default=int(os.environ.get('ABQ_PREVIEW_PORT', '8767')))
    ap.add_argument('--max-auto-mb', type=float, default=None,
                    help='INP files above this size are only parsed on request '
                         '(default: env ABQ_PREVIEW_MAX_AUTO_MB or 60)')
    a = ap.parse_args()
    ROOT = os.path.abspath(a.root)
    PORT = a.port
    LIMIT_MB = a.max_auto_mb if a.max_auto_mb and a.max_auto_mb > 0 else None
    # one panel per port: on Windows a second server could bind the same port and the two would answer at random
    with socket.socket() as probe:
        probe.settimeout(0.5)
        if probe.connect_ex(('127.0.0.1', PORT)) == 0:
            raise SystemExit('preview: port %d is already in use' % PORT)
    srv = ThreadingHTTPServer(('127.0.0.1', PORT), Handler)
    srv.daemon_threads = True
    print('preview: http://127.0.0.1:%d/   root=%s   auto-parse limit %.0f MB' % (PORT, ROOT, limit_mb()),
          flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
