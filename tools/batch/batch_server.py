# -*- coding: utf-8 -*-
"""批量审批页的服务端：把这一波的 INP 列表直接渲染成 HTML，批准/退回用普通表单提交。

为什么不用 JavaScript + fetch：
  页面可能被嵌在沙箱 iframe 里、或浏览器禁用了脚本，fetch 会被拦掉，
  表现就是“页面能打开、按钮点不动”。服务端渲染 + <form> 提交在任何环境都能用。

安全边界与预览面板一致：只监听 127.0.0.1，只回应本机 Host，POST 必须带
本次服务启动时随机生成、只出现在页面里的 token（防跨站伪造）。
审查结论的落盘格式与预览面板完全相同，`abq run` 的闸门不需要任何改动。
"""
import argparse
import html
import json
import os
import re
import secrets
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import batch_core as C  # noqa: E402
import batch_sources as S  # noqa: E402

ROOT = None
BID = None
PORT = 8766
# 令牌按批次持久化：服务重启不会让已打开的页面失效（以前每次重启都会让旧页面提交被拒）
TOKEN = None
MAX_POST = 1 << 20
_lock = threading.Lock()

PAGE = os.path.join(HERE, 'static', 'index.html')


def load_token():
    p = os.path.join(C.batch_dir(ROOT, BID), 'approve.token')
    try:
        t = open(p, encoding='utf-8').read().strip()
        if len(t) >= 16:
            return t
    except OSError:
        pass
    t = secrets.token_hex(8)
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as f:
            f.write(t + '\n')
    except OSError:
        pass
    return t


def esc(s):
    return html.escape(str(s if s is not None else ''), quote=True)


def _clamp(v, lo, hi, name):
    """表单里的数字：缺省返回 None，非法直接报错（页面上会显示原因）。"""
    if v is None or str(v).strip() == '':
        return None
    try:
        n = int(str(v).strip())
    except ValueError:
        raise ValueError('%s 必须是整数' % name)
    if not (lo <= n <= hi):
        raise ValueError('%s 只能在 %d..%d 之间' % (name, lo, hi))
    return n


def review_snapshot(rows):
    # 绑定页面展示的作业版本、文件内容和审批状态；防止旧页面批准重算输入。
    return C.sha256_text(json.dumps(rows, ensure_ascii=False, sort_keys=True))


def wave_rows(root, plan, st):
    """当前这一波要审批的行。pre 模式=整条链；wave 模式=阶段游标所在的那一阶段。"""
    wave_keys, idx = C.stage_scope(plan, st)
    stage_by_key = {stage['key']: stage for stage in plan['stages']}
    rows = []
    audit = S.Audit(root, plan, st)
    for v in plan['variants']:
        for k in wave_keys:
            info = v['jobs'][k]
            j = C.get_job(st, v['tag'], k) or {}
            if C.protected(j) or C.blocked_predecessor(plan, st, v['tag'], k):
                continue
            inp = info['inp']
            exists = os.path.isfile(inp)
            sha = C.sha256_file(inp) if exists else ''
            sources = j.get('sources') or {}
            issue = audit.issue(v, k) if j.get('inp_sha256') else ''
            notes = list(j.get('ref_note') or [])
            for role, src in sources.items():
                origin = ('共享 ' + src['shared'] + '：' + src['basis'] if src['scope'] == 'shared' else
                          '%s / %s (r%d)%s' % (src['stage'], src['job'], src['revision'],
                                               ' [模拟]' if src['simulated'] else ''))
                notes.append('%s [%s] ← %s' % (role, ', '.join(src['use']), origin))
                notes.extend('%s [%s]' % (path, sha[:12]) for path, sha in src['files'].items())
            rows.append({
                'tag': v['tag'], 'stage': k, 'job': info['job'],
                'inp': C.rel(root, inp), 'file': os.path.basename(inp),
                'exists': exists, 'sha8': sha[:8], 'sha256': sha,
                'builtSha': j.get('inp_sha256') or '',
                'revision': j.get('revision', 1), 'reason': j.get('retry_reason', ''),
                'conflict': C.existing_run(info, root, plan['id']),
                'nodes': j.get('nodes'), 'elements': j.get('elements'),
                'errors': j.get('errors', 0), 'warns': j.get('warns', 0),
                'checks': [c for c in (j.get('checks') or []) if c.get('level') in ('error', 'warn')],
                'refs': [list(r) for r in (j.get('refs') or [])],
                'refBad': list(j.get('ref_bad') or []) + ([issue] if issue else []),
                'refNote': notes, 'sourceBinding': S.binding(plan, v, k, sources),
                'restart': bool(j.get('restart')),
                'state': j.get('state') or 'pending',
                'params': v['params'],
                'stageNote': stage_by_key[k].get('notes') or '',
            })
    wave = dict(st['waves'].get(str(idx)) or {})
    if wave.get('decision') == 'approved' and (not rows or any(
            r['state'] != 'approved' or r['refBad'] or r['conflict'] or not r['exists'] or r['builtSha'] != r['sha256']
            for r in rows)):
        wave.pop('decision', None)
    wave['index'] = idx
    wave.setdefault('stage', ', '.join(wave_keys) if wave_keys else '—')
    return rows, wave, wave_keys


def _stage_inputs(state):
    """只回填人工覆盖项；占位提示不是配置，避免点批准时改写计划。"""
    disp = state['dispatch']
    parts = []
    for stage in state['stages']:
        key = stage['key']
        current = disp['resolved']['stages'][key]
        inherited = stage['precision'] or disp['plan_precision']
        selected = disp['stage_precision'].get(key, '')
        options = [('', '沿用计划（%s）' % inherited), ('default', '求解器默认'),
                   ('single', '显式单精度'), ('double', '显式双精度')]
        menu = ''.join('<option value="%s"%s>%s</option>' % (
            mode, ' selected' if selected == mode else '', esc(label)) for mode, label in options)
        parts.append('<label>%s 核数 <input type="number" name="cpus_%s" min="1" max="%s" step="1" '
                     'value="%s" placeholder="%s"></label> '
                     '<label>%s 精度 <select name="precision_%s">%s</select></label>' % (
                         esc(key), esc(key), state['limits']['max_cpus_per_job'], esc(disp['stage_cpus'].get(key, '')), current['cpus'],
                         esc(key), esc(key), menu))
    return ' '.join(parts)


def error_count(rows):
    return sum(max(row['errors'] or 0, sum(c['level'] == 'error' for c in row['checks'])) for row in rows)


def render_page(state, msg='', err=''):
    with open(PAGE, encoding='utf-8') as f:
        tpl = f.read()
    rows = state['rowsSel']
    sel, variants = state['sel'], state['variants']
    total_err = error_count(rows)
    needs_note = any(c.get('incomplete') for row in rows for c in row['checks'])
    total_bad = sum(len(r['refBad']) for r in rows)
    opts = ['<option value="all"%s>全部模型（%d 个变体 / %d 个 INP）</option>'
            % (' selected' if sel == 'all' else '', state['nvar'], len(state['rows']))]
    for v in variants:
        ps = ', '.join('%s=%s' % (k, v['params'][k]) for k in sorted(v['params'])) or '—'
        opts.append('<option value="%s"%s>%s · %s</option>'
                    % (esc(v['tag']), ' selected' if sel == v['tag'] else '', esc(v['tag']), esc(ps)))

    body = []
    for r in rows:
        checks = r['checks']
        if checks or r['refBad']:
            det = '<details><summary>%s</summary><ul>' % (
                '、'.join(x for x in [
                    ('<span class="err">%d 错误</span>' % sum(1 for c in checks if c['level'] == 'error'))
                    if any(c['level'] == 'error' for c in checks) else '',
                    ('<span class="warn">%d 警告</span>' % sum(1 for c in checks if c['level'] == 'warn'))
                    if any(c['level'] == 'warn' for c in checks) else ''] if x) or '详情')
            for c in checks:
                det += '<li class="%s">%s</li>' % ('err' if c['level'] == 'error' else 'warn', ('需补查：' if c.get('incomplete') else '') + esc(c['msg']))
            for b in r['refBad']:
                det += '<li class="err">%s</li>' % esc(b)
            det += '</ul></details>'
        else:
            det = '<span class="ok">无</span>'
        refs = '<br>'.join('<code>%s</code>' % esc(x) for x in r['refNote']) or '<span class="mut">无</span>'
        params = '<br>'.join('%s=%s' % (esc(k), esc(v)) for k, v in (r['params'] or {}).items()) or '—'
        if r['revision'] > 1:
            params += '<br>重算 r%d：%s' % (r['revision'], esc(r['reason']))
        if r['conflict']:
            params += '<br><b class="err">%s</b>' % esc(r['conflict'])
        body.append(
            '<tr><td><b>%s</b></td><td>%s</td>'
            '<td><code>%s</code><br><span class="mut">%s · %s…</span></td>'
            '<td class="num">%s<br>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (
                esc(r['tag']), esc(r['stage']), esc(r['job']), esc(r['file']), esc(r['sha8']),
                '{:,}'.format(r['nodes']) if r['nodes'] is not None else '—',
                '{:,}'.format(r['elements']) if r['elements'] is not None else '—',
                det, params, refs, esc(r['state'])))

    dec = state['wave'].get('decision')
    banner = ''
    if err:
        banner = '<div class="banner bad">%s</div>' % esc(err)
    elif msg:
        banner = '<div class="banner ok">%s</div>' % esc(msg)
    if dec == 'approved':
        dec_txt, dec_cls = '本波已全部批准 %s' % (state['wave'].get('decidedAt') or ''), 'ok'
    elif dec == 'rejected':
        dec_txt, dec_cls = '本波已退回 %s' % (state['wave'].get('decidedAt') or ''), 'bad'
    elif state['approved_n']:
        dec_txt, dec_cls = '已批准 %d / %d，其余待批' % (state['approved_n'], len(rows)), ''
    else:
        dec_txt, dec_cls = '待审批', ''
    ack = ''
    if total_err or total_bad:
        ack = ('<div class="banner bad">存在 %d 个体检错误、%d 处上游引用问题。不能批准，请先修正并重新生成。</div>'
               % (total_err, total_bad))
    elif needs_note:
        ack = '<div class="banner">有检查项未完成，请在总体意见中注明涉及的作业、缺项及补查依据；依据不足请退回。</div>'

    banner += '<div class="banner">%s。此处只审批求解。%s</div>' % (
        esc(state['physics']), esc('待核查：' + ', '.join(state['pending_checks']) if state['pending_checks'] else ''))
    sel_tag = None
    if sel != 'all':
        for v in variants:
            if v['tag'] == sel:
                ps = ', '.join('%s=%s' % (k, v['params'][k]) for k in sorted(v['params'])) or '—'
                sel_tag = '%s（%s，%d 个 INP）' % (sel, ps, len(rows))
    scope_label = sel_tag or '全部模型（%d 个 INP）' % len(rows)

    subst = {
        '{{BID}}': esc(state['id']),
        '{{SUB}}': esc('工作目录 %s · 变体 %d · 基线 %s · 阶段 %s' % (
            state['workdir'], state['nvar'], ', '.join(state['baseline']),
            ' → '.join(s['key'] for s in state['stages']))),
        '{{MODE}}': '整链一次审批' if state['mode'] == 'pre' else '逐波审批',
        '{{STAGE}}': esc(', '.join(state['waveKeys'])),
        '{{COUNT}}': '%d 个 INP' % len(rows),
        '{{OPTIONS}}': ''.join(opts),
        '{{PREVIEW_PORT}}': str(int(os.environ.get('ABQ_PREVIEW_PORT', '8767'))),
        '{{SEL}}': esc(sel),
        '{{SCOPE_LABEL}}': esc(scope_label),
        '{{MAX_CPUS}}': str(state['limits']['max_cpus_per_job']),
        '{{MAX_JOBS}}': str(state['limits']['max_parallel_jobs']),
        '{{JOBS}}': str(state['dispatch']['jobs']),
        '{{CPUS}}': str(state['dispatch']['saved_cpus']),
        '{{PLAN_CPUS}}': str(state['dispatch']['cpus']),
        '{{STAGE_RESOURCES}}': _stage_inputs(state),
        '{{RESOURCE_SNAPSHOT}}': state['resource_snapshot'],
        '{{RELOAD}}': '/?id=%s&v=%s' % (quote(str(state['id']), safe=''), quote(sel, safe='')),
        '{{DEC}}': esc(dec_txt),
        '{{DECCLS}}': dec_cls,
        '{{BANNER}}': banner,
        '{{ROWS}}': '\n'.join(body) or '<tr><td colspan="8" class="mut">这一波没有需要审批的 INP（先运行 abq-batch build）。</td></tr>',
        '{{ID}}': esc(state['id']),
        '{{TOKEN}}': esc(TOKEN),
        '{{SNAPSHOT}}': state['snapshot'],
        '{{ACK}}': ack,
        '{{NOTE}}': '' if needs_note else esc(state['wave'].get('note') or ''),
        '{{BTN}}': ('全部批准' if sel == 'all' else '批准这个模型') + '（%d 个 INP）' % len(rows),
        '{{BTN2}}': ('全部退回' if sel == 'all' else '退回这个模型'),
        '{{DISABLE}}': 'disabled' if (not rows or total_bad or total_err) else '',
    }
    out = tpl
    for k, v in subst.items():
        out = out.replace(k, v)
    return out


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, ctype, extra=None):
        try:
            self.send_response(code)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionError):
            pass

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode('utf-8'),
                   'application/json; charset=utf-8')

    def _html(self, text, code=200):
        self._send(code, text.encode('utf-8'), 'text/html; charset=utf-8')

    def _host_ok(self):
        host = (self.headers.get('Host') or '').strip().lower()
        return host in ('127.0.0.1:%d' % PORT, 'localhost:%d' % PORT, '[::1]:%d' % PORT)

    def _batch(self, q):
        bid = q.get('id') or BID
        if isinstance(bid, (list, tuple)):
            bid = bid[0]
        if not re.fullmatch(r'[0-9A-Za-z_.-]{1,80}', bid or ''):
            raise ValueError('批次 id 不合法')
        plan, st = C.load_batch(ROOT, bid)
        return bid, plan, st

    def _state(self, bid, plan, st, sel='all'):
        rows, wave, wave_keys = wave_rows(ROOT, plan, st)
        variants = [{'tag': v['tag'], 'dir': v.get('dir') or '', 'params': v['params']} for v in plan['variants']]
        tags = [v['tag'] for v in variants]
        sel = sel if (sel == 'all' or sel in tags) else 'all'
        rows_sel = rows if sel == 'all' else [r for r in rows if r['tag'] == sel]
        disp = st.get('dispatch') or {}
        dflt = plan.get('defaults') or {}
        limits = C.limits(ROOT)
        return {
            'ok': True, 'id': bid, 'mode': plan['mode'], 'workdir': plan['workdir'],
            'physics': C.V.physical_label(plan.get('verification_policy', {'physical_validation': 'undecided'})),
            'pending_checks': [name for name, j in st['jobs'].items()
                               if j.get('state') == 'completed' and not C.passed(j)],
            'baseline': plan['baseline']['jobs'],
            'stages': [{'key': s['key'], 'script': os.path.basename(s['script']),
                        'baseline_job': s['baseline_job'], 'cpus': int(s.get('cpus') or 0),
                        'precision': s.get('precision')}
                       for s in plan['stages']],
            'snapshot': review_snapshot(rows_sel), 'resource_snapshot': review_snapshot([disp, limits]), 'limits': limits,
            'waveKeys': wave_keys, 'wave': wave, 'rows': rows, 'rowsSel': rows_sel,
            'variants': variants, 'sel': sel, 'nvar': len(variants),
            'dispatch': {'jobs': int(disp.get('jobs') or dflt.get('jobs') or 1),
                         'cpus': int(disp.get('cpus') or dflt.get('cpus') or 1),
                         'saved_cpus': disp.get('cpus', ''), 'plan_precision': dflt.get('precision', 'default'),
                         'resolved': C.dispatch_settings(plan, st),
                         'stage_precision': dict(disp.get('stage_precision') or {}),
                         'stage_cpus': dict(disp.get('stage_cpus') or {}),
                         'setAt': disp.get('setAt'),
                         'from': '审批页' if disp else 'recipe'},
            'approved_n': sum(1 for r in rows_sel if r['state'] in ('approved', 'completed') and not r['refBad']),
            'pending': sum(1 for r in rows_sel if r['state'] not in ('approved', 'completed') or r['refBad']),
        }

    # ---------------------------------------------------------------- GET
    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if not self._host_ok():
            return self._json({'error': 'forbidden host'}, 403)
        try:
            if u.path in ('/', '/index.html'):
                bid, plan, st = self._batch(q)
                page = render_page(self._state(bid, plan, st, q.get('v') or 'all'),
                                   msg=q.get('msg', ''), err=q.get('err', ''))
                return self._html(page)
            if u.path == '/favicon.ico':
                return self._send(204, b'', 'image/x-icon')
            if u.path == '/api/state':
                bid, plan, st = self._batch(q)
                # 等待人工操作时不每秒重读整批 ODB；有决定才复核当前波。
                if q.get('wait') == '1' and not st['waves'].get(str(st['stage_cursor']), {}).get('decision'):
                    return self._json({'wave': {}})
                return self._json(self._state(bid, plan, st, q.get('v') or 'all'))
            if u.path == '/api/health':
                return self._json({'ok': True, 'pid': os.getpid(), 'id': BID, 'root': ROOT})
            self._json({'error': 'not found'}, 404)
        except C.StageError as e:
            self._json({'error': str(e)}, 400)
        except SystemExit as e:
            self._json({'error': str(e)}, 404)
        except Exception as e:
            self._json({'error': '%s: %s' % (type(e).__name__, e)}, 500)

    # ---------------------------------------------------------------- POST
    def do_POST(self):
        u = urlparse(self.path)
        try:
            n = int(self.headers.get('Content-Length') or 0)
            if not self._host_ok():
                self.close_connection = True
                return self._json({'error': '跨站请求被拒绝'}, 403)
            if n <= 0 or n > MAX_POST:
                self.close_connection = True
                return self._json({'error': '请求体为空或过大'}, 413)
            raw = self.rfile.read(n)
            ctype = (self.headers.get('Content-Type') or '').split(';')[0].strip().lower()
            if ctype == 'application/json':
                body = json.loads(raw.decode('utf-8'))
                form = False
            elif ctype == 'application/x-www-form-urlencoded':
                body = {k: v[0] for k, v in parse_qs(raw.decode('utf-8'), keep_blank_values=True).items()}
                form = True
            else:
                self.close_connection = True
                return self._json({'error': 'Content-Type 必须是 application/json 或表单'}, 415)
            if form:
                if body.get('token') != TOKEN:
                    bid, plan, st = self._batch(body)
                    return self._html(render_page(self._state(bid, plan, st),
                                                  err='这个页面是我重启服务之前打开的（令牌已过期）：请点右上角「刷新本页」，'
                                                      '重新打开后再提交。'), 403)
                res = self.decide(body, form=True)
                if isinstance(res, str):                     # 校验失败的解释
                    bid, plan, st = self._batch(body)
                    return self._html(render_page(self._state(bid, plan, st), err=res), 400)
                target = '/?id=%s&v=%s&msg=%s' % (quote(str(res['id']), safe=''),
                                                   quote(str(body.get('scope') or 'all'), safe=''),
                                                   quote(str(res['msg']), safe=''))
                self.close_connection = True          # 跳转用新连接，避免同连接上两个响应叠加
                return self._send(303, b'', 'text/plain; charset=utf-8',
                                  {'Location': target, 'Connection': 'close'})
            return self._json(self.decide(body))
        except (ValueError, UnicodeDecodeError) as e:
            self._json({'error': str(e)}, 400)
        except Exception as e:
            self._json({'error': '%s: %s' % (type(e).__name__, e)}, 500)

    # ---------------------------------------------------------------- 决策
    def decide(self, body, form=False):
        decision = body.get('decision')
        if decision not in ('approved', 'rejected', 'settings'):
            raise ValueError('decision 只能是 approved / rejected / settings')
        note = str(body.get('note') or '')[:8000]
        scope = str(body.get('scope') or 'all')
        q = {'id': str(body.get('id') or BID)}
        bid, plan, st = self._batch(q)
        C.stage_scope(plan, st)
        with _lock, C.batch_lock(ROOT, bid):
            plan, st = C.load_batch(ROOT, bid)
            C.stage_scope(plan, st)
            limits = C.limits(ROOT)
            jobs = _clamp(body.get('jobs'), 1, limits['max_parallel_jobs'], '链数')
            cpus = _clamp(body.get('cpus'), 1, limits['max_cpus_per_job'], '每个作业核数')
            original = st.get('dispatch') or {}
            if 'resource_snapshot' in body and body['resource_snapshot'] != review_snapshot([original, limits]):
                raise ValueError('派发参数已变化，请刷新页面后重试。')
            disp = dict(original)
            if jobs is not None:
                disp['jobs'] = jobs
            if 'cpus' in body:
                if cpus is None:
                    disp.pop('cpus', None)
                else:
                    disp['cpus'] = cpus
            for field in ('cpus', 'precision'):
                overrides = dict(disp.get('stage_' + field) or {})
                for stage in plan['stages']:
                    key = stage['key']
                    name = field + '_' + key
                    if name not in body:
                        continue
                    value = body[name]
                    if value in ('', None):
                        overrides.pop(key, None)
                    elif field == 'precision':
                        overrides[key] = C.precision_mode(value)
                    else:
                        overrides[key] = _clamp(value, 1, limits['max_cpus_per_job'], '阶段 %s 核数' % key)
                if overrides:
                    disp['stage_' + field] = overrides
                else:
                    disp.pop('stage_' + field, None)
            if disp != original:
                disp['setAt'] = C.now()
                st['dispatch'] = disp
            resolved = C.dispatch_settings(plan, st)
            if decision != 'rejected':
                C.check_limits(resolved, limits)
            if decision == 'settings':
                C.save_state(ROOT, st)
                details = '；'.join('%s：%d 核 / %s' % (k, v['cpus'], v['precision'])
                                   for k, v in resolved['stages'].items())
                msg = '已保存运行参数：同时 %d 条链；%s。命令行可临时覆盖。' % (resolved['jobs'], details)
                return {'ok': True, 'id': bid, 'msg': msg, 'decision': 'settings', 'count': 0}
            all_rows, wave, wave_keys = wave_rows(ROOT, plan, st)
            rows = all_rows
            if scope != 'all':
                rows = [r for r in all_rows if r['tag'] == scope]
                if not rows:
                    raise ValueError('这个批次里没有模型 %s' % scope)
            if not all_rows:
                raise ValueError('这一波没有需要审批的 INP')
            if body.get('snapshot') != review_snapshot(rows):
                raise ValueError('审批清单已变化，请刷新页面并重新核对。')
            if any(r['conflict'] or r['state'] not in C.REVIEWABLE or not r['builtSha'] for r in rows):
                raise ValueError('存在冲突或没有有效的生成记录，请先核对状态。')
            missing = [r for r in rows if not r['exists']]
            if missing:
                raise ValueError('还有 %d 个 INP 没生成: %s。先 build'
                                 % (len(missing), ', '.join(r['job'] for r in missing[:5])))
            changed = [r for r in rows if r['builtSha'] and r['sha256'] != r['builtSha']]
            if changed:
                raise ValueError('%d 个 INP 在生成之后被改过，指纹与生成时不一致，请重新 build: %s'
                                 % (len(changed), ', '.join(r['job'] for r in changed[:5])))
            if decision == 'approved':
                bad = [(r['job'], b) for r in rows for b in r['refBad']]
                if bad:
                    raise ValueError('有 %d 处上游引用不对，不能批准: %s'
                                     % (len(bad), '；'.join('%s: %s' % (j, b) for j, b in bad[:4])))
                if error_count(rows):
                    raise ValueError('静态检查有错误，不能批准。请修正并重新生成。')
                if any(c.get('incomplete') for row in rows for c in row['checks']) and not note.strip():
                    raise ValueError('请在总体意见中说明相关作业、缺项及补查依据。')
            if decision == 'rejected' and not note.strip():
                raise ValueError('退回必须写意见：请说明要改什么')
            items = [{'path': r['inp'], 'status': decision,
                      'note': ('批量审批 %s 第 %s 波' % (bid, wave['index'] + 1)) + ('：' + note if note else ''),
                      'review_gaps': [c['msg'] for c in r['checks'] if c.get('incomplete')],
                      'checks': r['checks'], 'expected_sha': r['sha256'], 'source_binding': r['sourceBinding']} for r in rows]
            entries = C.set_reviews(ROOT, items)
            decided = C.now()
            for r in rows:
                C.set_job(st, r['tag'], r['stage'],
                          state='approved' if decision == 'approved' else 'rejected',
                          approved_at=decided if decision == 'approved' else None, note=note[:400])
            st['waves'][str(wave['index'])] = {
                'stage': ', '.join(wave_keys), 'decidedAt': decided, 'note': note,
                'files': [{'job': r['job'], 'inp': r['inp'], 'sha256': r['sha256'],
                           'source_binding': r['sourceBinding']} for r in rows],
            }
            # 只有“整波都批了”才算这一波有批准结论：approve --wait 靠这个返回，
            # 只批其中一个模型时页面会显示进度，但不会放开整波的结论。
            states = [(C.get_job(st, r['tag'], r['stage']) or {}).get('state') for r in all_rows]
            if decision == 'approved' and states and all(s == 'approved' for s in states) and not any(
                    r['refBad'] for r in all_rows):
                st['waves'][str(wave['index'])]['decision'] = 'approved'
            elif decision == 'rejected':
                st['waves'][str(wave['index'])]['decision'] = 'rejected'
            C.save_state(ROOT, st)
            md = ['# 批量审查意见单：%s 第 %d 波（%s）' % (bid, wave['index'] + 1, ', '.join(wave_keys)), '',
                  '- 结论：**%s**' % ('批准求解' if decision == 'approved' else '退回修改'),
                  '- 时间：%s' % decided, '- 文件数：%d' % len(rows), '']
            if note:
                md += ['## 总体意见', '', note, '']
            md += ['## 文件', '']
            for e in entries:
                md.append('- `%s` — sha256 `%s…`' % (e['path'], e['entry']['sha256'][:12]))
                if e['entry'].get('source_binding'):
                    md.append('  - 依赖指纹 `%s`' % e['entry']['source_binding']['signature'])
            md.append('')
            md.append('> 批准只对上面指纹对应的内容有效；文件改动后需要重新审批。' if decision == 'approved'
                      else '> 请按意见修改建模脚本，重新 build 后再提交审批。')
            path = os.path.join(C.batch_dir(ROOT, bid), 'approval-wave%d.md' % (wave['index'] + 1))
            base, n = os.path.splitext(path)[0], 1
            while os.path.exists(path):
                n += 1
                path = '%s-%d.md' % (base, n)
            C.write_text(path, '\n'.join(md) + '\n')
            msg = '%s %d 个（%s）' % ('已批准' if decision == 'approved' else '已退回', len(rows), C.rel(ROOT, path))
            if form:
                return {'ok': True, 'id': bid, 'msg': msg, 'decision': decision, 'count': len(rows)}
            return {'ok': True, 'decision': decision, 'count': len(rows), 'decidedAt': decided,
                    'markdown': C.rel(ROOT, path), 'files': [e['path'] for e in entries]}


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        """客户端断开（浏览器预连接、刷新）是常态，别把它打成 traceback。"""
        import sys
        e = sys.exc_info()[1]
        if isinstance(e, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)):
            return
        ThreadingHTTPServer.handle_error(self, request, client_address)


def main(argv=None):
    global ROOT, BID, PORT, TOKEN
    ap = argparse.ArgumentParser(description='abq-batch 批量审批服务')
    ap.add_argument('--root', required=True)
    ap.add_argument('--id', required=True)
    ap.add_argument('--port', type=int, default=8766)
    a = ap.parse_args(argv)
    ROOT = os.path.abspath(a.root)
    BID = a.id
    PORT = a.port
    C.load_plan(ROOT, BID)                     # 批次不存在就直接失败，别把空页面挂上去
    TOKEN = load_token()
    srv = Server(('127.0.0.1', PORT), Handler)
    print('abq-batch approve: http://127.0.0.1:%d/?id=%s   root=%s' % (PORT, BID, ROOT), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == '__main__':
    main()
