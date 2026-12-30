# -*- coding: utf-8 -*-
"""abq-batch 的端到端测试：不需要 Abaqus，不需要真实求解。

用一个假的“求解器”代替 `abq run`（--fake，仅测试用），验证：
  1. 成熟基线认定（未跑通/未批准/未核查的都拒绝）
  2. 计划：作业名、阶段、参数组合
  3. 批量生成 + 下游引用检查（引用基线作业会被判错）
  4. 没批准时一个都不启动
  5. 批量审批写入 .abq/review.json，abq 的 gate_check 直接认可
  6. 并发求解、跑完一个补一个、状态与汇总表
  7. 批准后改动 INP → 闸门失效（批准绑定内容）
  8. 整个过程中原有的 review.json 结构不变（预览面板仍能读）
  9. 逐阶段模式中生成、审批和运行范围一致，错误的阶段请求不会启动作业
  10. 失败隔离、续跑、重算历史、旧审批页、作业锁和中断（只使用临时测试夹具）

运行: py.cmd tests\batch\test_batch.py（py.cmd 在工作区根目录，即本机 Python 入口；不需要 Abaqus）
"""
import json
from pathlib import Path
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'tools')
BATCH_DIR = os.path.join(TOOLS, 'batch')
PROJECT = os.path.dirname(TOOLS)
BATCH_PY = os.path.join(BATCH_DIR, 'abq_batch.py')
SERVER_PY = os.path.join(BATCH_DIR, 'batch_server.py')
sys.path.insert(0, BATCH_DIR)
sys.path.insert(0, os.path.join(TOOLS, 'abq'))
sys.path.insert(0, os.path.join(TOOLS, 'preview'))
import batch_core as C  # noqa: E402

FAILS = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        FAILS.append(msg)
    return cond


def run(args, cwd, env_extra=None, timeout=300):
    env = dict(os.environ)
    env['PYTHONUTF8'] = '1'
    env['ABQ_PYTHON'] = sys.executable
    env.update(env_extra or {})
    p = subprocess.run([sys.executable, BATCH_PY] + args, cwd=cwd, env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
    return p.returncode, p.stdout.decode('utf-8', 'replace')


def http(url, payload=None):
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode('utf-8')
        headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(url, data=data, headers=headers, method='POST' if data else 'GET')
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read().decode('utf-8'))
    except urllib.error.HTTPError as e:            # 4xx 也返回服务端的解释，测试要能读到
        return json.loads(e.read().decode('utf-8') or '{}')


def free_port():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    p = s.getsockname()[1]
    s.close()
    return p


# ---------------------------------------------------------------- 夹具
GEN = r'''# -*- coding: utf-8 -*-
import json, os
P = json.loads(os.environ.get('ABQ_PARAMS', '{}'))
job = str(P['JOB'])
tag = str(P.get('ABQ_TAG', ''))
stage = str(P.get('ABQ_STAGE', 'static'))
K = float(P.get('K', 1.0))
up = str(P.get('ABQ_UPSTREAM_JOB', 'base'))
bad = bool(P.get('BAD_REF'))
L = ['*Heading', '** batch test tag=%s stage=%s K=%s' % (tag, stage, K), '*Node',
     '1, 0., 0., 0.', '2, 1., 0., 0.', '3, 1., 1., 0.', '4, 0., 1., 0.',
     '*Element, type=CPS4', '1, 1, 2, 3, 4',
     '*Nset, nset=NALL', '1, 2, 3, 4',
     '*Elset, elset=EALL', '1,',
     '*Solid Section, elset=EALL, material=M', '1.,',
     '*Material, name=M', '*Elastic', '%.1f, 0.3' % (210000.0 * K),
     '*Step, name=S1', '*Static', '1., 1., 1e-05, 1.',
     '*Boundary', '1, 1, 2, 0.', '2, 1, 1, 0.']
if stage == 'explicit':
    ref = 'base' if bad else up
    L += ['*Temperature, file=%s, bstep=1, binc=1' % ref]
L += ['*Output, field', '*Node Output', 'U,', '*End Step']
open('%s.inp' % job, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
print('wrote %s.inp' % job)
'''

FAKE = r'''# -*- coding: utf-8 -*-
"""假的 abq run：写一个像样的 .sta/.verify.json/.summary.json，并记录并发情况。"""
import json, os, sys, time
job = sys.argv[1]
delay = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
tag = sys.argv[3] if len(sys.argv) > 3 else ''
t0 = time.time()
with open('_conc.log', 'a', encoding='utf-8') as f:
    f.write('START %s %.3f\n' % (job, t0))
time.sleep(delay)
if job == os.environ.get('TEST_FAIL_JOB'):
    sys.exit(1)
with open(job + '.sta', 'w', encoding='utf-8') as f:
    f.write('                    STEP      INC   ATT  ITRS     TOT TIME   STEP TIME   INC TIME\n'
            ' THE ANALYSIS HAS COMPLETED SUCCESSFULLY\n')
with open(job + '.verify.json', 'w', encoding='utf-8') as f:
    json.dump({'job': job, 'verdict': os.environ.get('TEST_VERDICT', 'PASS'), 'items': [], 'time': time.strftime('%Y-%m-%dT%H:%M:%S')}, f)
with open(job + '.summary.json', 'w', encoding='utf-8') as f:
    json.dump({'job': job, 'fields': {'U': {'maxMagnitude': {'value': 0.001 * len(job)}},
                                      'S': {'invariants': {'mises': {'max': 1.0}}}},
               'steps': [{'procedure': 'STATIC'}]}, f)
with open('_conc.log', 'a', encoding='utf-8') as f:
    f.write('END %s %.3f\n' % (job, time.time()))
sys.exit(0)
'''

RECIPE = {
    'name': 't_batch',
    'mode': 'pre',
    'jobs': 2,
    'cpus': 1,
    'on_fail': 'continue',
    'stages': [
        {'key': 'static', 'script': 'gen.py', 'interpreter': 'py', 'baseline_job': 'base'},
        {'key': 'explicit', 'script': 'gen.py', 'interpreter': 'py', 'baseline_job': 'base',
         'job': 'base_x__{tag}'},
    ],
}

BASE_INP = GEN.replace("job = str(P['JOB'])", "job = 'base'").replace('tag = str', 'tag = str')


def make_workspace():
    # 工作区沙箱只允许写工作区内部，所以临时工作区建在 work/ 下，跑完删掉。
    # 不用 tempfile.mkdtemp：它给目录设 0700 的显式 DACL，会切断 ACL 继承，沙箱随后拒绝写入。
    base = os.path.join(PROJECT, 'work')
    os.makedirs(base, exist_ok=True)
    root = os.path.join(base, '_batch_test_%d_%d' % (int(time.time() * 1000) % 1000000, os.getpid()))
    os.makedirs(root, exist_ok=False)
    case = os.path.join(root, 'case')
    os.makedirs(os.path.join(root, '.abq'))
    os.makedirs(case)
    C.write_json(os.path.join(root, '.abq', 'config.json'), {'gate': 'human'})
    with open(os.path.join(case, 'gen.py'), 'w', encoding='utf-8') as f:
        f.write(GEN)
    with open(os.path.join(case, 'fake_solver.py'), 'w', encoding='utf-8') as f:
        f.write(FAKE)
    # 成熟基线：INP + 结果库 + 核查记录 + 完成标记
    gen = subprocess.run([sys.executable, os.path.join(case, 'gen.py')], cwd=case,
                         env=dict(os.environ, ABQ_PARAMS=json.dumps({'JOB': 'base'})),
                         capture_output=True)
    assert gen.returncode == 0, gen.stderr.decode('utf-8', 'replace')
    with open(os.path.join(case, 'base.odb'), 'wb') as f:
        f.write(b'fake odb')
    import abq
    with open(os.path.join(case, 'base.sta'), 'w', encoding='utf-8') as f:
        f.write(' THE ANALYSIS HAS COMPLETED SUCCESSFULLY\n')
    C.write_json(Path(case) / 'verification_plan.json', {
        'physical_validation': 'not_required', 'engineer_statement': '合成测试声明 A9',
        'checks': {'*__K91': {'transfer': '节点一一对应'}}})
    abq.write_runinfo(case, 'base', input_sha=C.sha256_file(os.path.join(case, 'base.inp')),
                      policy=C.project_policy(case), code=0, timed_out=False, version=None)
    abq.verify_job(case, 'base', data={'steps': [{'name': 'S', 'procedure':'STATIC', 'nFrames':2, 'timePeriod':1}], 'frame': {'index':1, 'step':'S', 'frameValue':1}})
    C.set_reviews(root, [{'path': 'case/base.inp', 'status': 'approved', 'note': '基线'}])
    C.write_json(os.path.join(case, 'batch_recipe.json'), RECIPE)
    return root, case


# ---------------------------------------------------------------- 测试
def t_baseline(root, case):
    print('\n1) 基线认定')
    code, out = run(['baseline', 'nosuchjob'], case)
    check(code != 0, '没跑通的作业不能认定基线（rc=%d）' % code)
    import abq
    abq.verify_job(case, 'base', data={})
    check(run(['baseline', 'base'], case)[0] != 0, '物理核验不要求也不能认定 REVIEW 基线')
    abq.verify_job(case, 'base', data={'steps': [{'name': 'S'}], 'frame': {'index': 1}})
    code, out = run(['baseline', 'base'], case)
    check(code == 0, '已跑通+已批准+已核查的作业可以认定（rc=%d）%s' % (code, out.strip().splitlines()[-1:]))
    rec = C.read_json(os.path.join(root, '.abq', 'batch', 'baseline.json'), {})
    check(bool(rec.get('jobs', {}).get('base')), '基线表里记录了 base 的指纹与核查结论')
    # 基线 INP 改动后，plan 必须拒绝
    p = os.path.join(case, 'base.inp')
    orig = open(p, encoding='utf-8').read()
    open(p, 'w', encoding='utf-8').write(orig + '** changed\n')
    code, out = run(['plan', '--recipe', 'batch_recipe.json', '--grid', 'K=1,2'], case)
    check(code == 3 and '改过' in out, '基线 INP 变了以后 plan 拒绝（rc=%d）' % code)
    open(p, 'w', encoding='utf-8').write(orig)


def t_plan(root, case):
    print('\n2) 计划')
    code, out = run(['plan', '--recipe', 'batch_recipe.json', '--grid', 'K=1,2,3'], case)
    check(code == 0, 'plan 成功（rc=%d）%s' % (code, out.strip().splitlines()[-1:] if code else ''))
    plan = C.read_json(os.path.join(root, '.abq', 'batch', 't_batch', 'plan.json'), {})
    check(len(plan.get('variants') or []) == 3, '3 个变体')
    check(plan['variants'][0]['jobs']['static']['job'] == 'base__K1', '作业名来自模板: %s'
          % plan['variants'][0]['jobs']['static']['job'])
    check(plan['variants'][0]['jobs']['explicit']['job'] == 'base_x__K1', '第二阶段作业名不重复')
    code, out = run(['plan', '--recipe', 'batch_recipe.json', '--grid', 'K=1'], case)
    check(code != 0, '同名批次不加 --force 时拒绝重建')


def t_build(root, case):
    print('\n3) 批量生成')
    code, out = run(['build', 't_batch', '--all'], case)
    check(code == 0, 'build 成功（rc=%d）' % code)
    st = C.read_json(os.path.join(root, '.abq', 'batch', 't_batch', 'state.json'))
    built = [k for k, v in st['jobs'].items() if v.get('state') == 'built']
    check(len(built) == 6, '6 个作业都已生成（%d）' % len(built))
    workdir = os.path.join(root, 'case', 'batch', 't_batch')
    plan = C.read_json(os.path.join(root, '.abq', 'batch', 't_batch', 'plan.json'), {})
    vdir = plan['variants'][0]['dir'].replace('/', os.sep)
    check(os.path.basename(vdir) == 'K-1', '变体文件夹按参数命名（不用 =）: %s' % os.path.basename(vdir))
    check(os.path.isfile(os.path.join(root, vdir, 'base_x__K1.inp')), 'INP 落在这个变体自己的文件夹里')
    refs = [r for r in st['jobs']['K1/explicit'].get('refs') or []]
    check(refs == [['file', 'base__K1']], '下游 INP 引用的是本变体的上游作业: %s' % refs)
    code, out = run(['build', 't_batch', '--all'], case)
    check(code == 0 and '跳过' in out, '重复 build 不重做已建好的')


def t_gate(root, case):
    print('\n4) 没批准就不启动')
    code, out = run(['run', 't_batch'], case)
    check(code == 3 and '没有有效的人工批准' in out, 'run 在未批准时拒绝（rc=%d）' % code)
    check(not any(os.path.isfile(os.path.join(d, '_conc.log'))
                  for d, _, _ in os.walk(os.path.join(root, 'case', 'batch', 't_batch'))),
          '一个求解都没有启动')


def t_approve(root, case):
    print('\n5) 批量审批')
    port = free_port()
    env = dict(os.environ, PYTHONUTF8='1')
    srv = subprocess.Popen([sys.executable, SERVER_PY, '--root', root, '--id', 't_batch', '--port', str(port)],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
    try:
        base = 'http://127.0.0.1:%d' % port
        for _ in range(60):
            try:
                d = http(base + '/api/state?id=t_batch')
                break
            except Exception:
                time.sleep(0.25)
        else:
            check(False, '审批服务没有起来')
            return
        check(d.get('ok') and len(d['rows']) == 6, '审批页列出 6 个 INP')
        page = urllib.request.urlopen(base + '/?id=t_batch', timeout=10).read().decode('utf-8', 'replace')
        check('base__K1' in page and '全部批准' in page and 'name="token"' in page,
              '审批页是服务端渲染的（不依赖 JS/fetch），带批准表单')
        tok = re.search(r'name="token" value="([0-9a-f]+)"', page).group(1)
        check('name="precision_explicit"' in page and '显式双精度' in page and '{{' not in page,
              '审批页展示阶段精度，模板变量已替换')
        check(all(r['refBad'] == [] for r in d['rows']), '没有上游引用问题')

        # 表单提交：错 token 拒收，正确 token 才写台账（顺便验证 303 跳转）
        bad = urllib.parse.urlencode({'id': 't_batch', 'token': 'deadbeef', 'decision': 'approved'}).encode()
        req = urllib.request.Request(base + '/decide', data=bad,
                                     headers={'Content-Type': 'application/x-www-form-urlencoded'})
        try:
            urllib.request.urlopen(req, timeout=10)
            check(False, '错 token 应当被拒绝')
        except urllib.error.HTTPError as e:
            check(e.code == 403, '错 token 的表单提交被拒绝（403）')
        form = urllib.parse.urlencode({'id': 't_batch', 'token': tok, 'decision': 'approved',
                                       'snapshot': d['snapshot'], 'note': '测试批准'}).encode()
        req = urllib.request.Request(base + '/decide', data=form,
                                     headers={'Content-Type': 'application/x-www-form-urlencoded'})

        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k):
                return None

        opener = urllib.request.build_opener(NoRedirect)
        try:
            opener.open(req, timeout=10)
            check(False, '表单批准应当 303 跳转回页面')
            loc = '/'
        except urllib.error.HTTPError as e:
            check(e.code == 303, '表单提交后 303 跳转回页面（%d）' % e.code)
            loc = e.headers.get('Location') or '/'
        body = urllib.request.urlopen(base + loc, timeout=10).read().decode('utf-8', 'replace')
        check('已批准' in body and '6 个' in body, '批准结果显示在页面上')

        # 链数 / 每作业核数：在审批页上设，写进批次状态，run 时作为默认
        setform = urllib.parse.urlencode({'id': 't_batch', 'token': tok, 'decision': 'settings',
                                          'jobs': '3', 'cpus': '2'}).encode()
        req = urllib.request.Request(base + '/decide', data=setform,
                                     headers={'Content-Type': 'application/x-www-form-urlencoded'})
        try:
            opener.open(req, timeout=10)
            loc2 = '/'
        except urllib.error.HTTPError as e:
            loc2 = e.headers.get('Location') or '/'
        body2 = urllib.request.urlopen(base + loc2, timeout=10).read().decode('utf-8', 'replace')
        check('已保存运行参数' in body2, '审批页能保存“链数 / 每作业核数”')
        stt = C.read_json(os.path.join(root, '.abq', 'batch', 't_batch', 'state.json'), {})
        check((stt.get('dispatch') or {}).get('jobs') == 3 and (stt.get('dispatch') or {}).get('cpus') == 2,
              '链数/核数写进批次状态（3 条链 / 2 核）')
        badform = urllib.parse.urlencode({'id': 't_batch', 'token': tok, 'decision': 'settings',
                                          'jobs': '99'}).encode()
        req = urllib.request.Request(base + '/decide', data=badform,
                                     headers={'Content-Type': 'application/x-www-form-urlencoded'})
        try:
            urllib.request.urlopen(req, timeout=10)
            check(False, '越界的链数应当被拒绝')
        except urllib.error.HTTPError as e:
            check(e.code == 400, '越界的链数被拒绝（400）')
        # 按阶段核数：4 接受，5 拒绝
        setform = urllib.parse.urlencode({'id': 't_batch', 'token': tok, 'decision': 'settings',
                                          'cpus_static': '4', 'cpus_explicit': '2'}).encode()
        req = urllib.request.Request(base + '/decide', data=setform,
                                     headers={'Content-Type': 'application/x-www-form-urlencoded'})
        try:
            opener.open(req, timeout=10)
            loc2 = '/'
        except urllib.error.HTTPError as e:
            loc2 = e.headers.get('Location') or '/'
        urllib.request.urlopen(base + loc2, timeout=10).read().decode('utf-8', 'replace')
        stt = C.read_json(os.path.join(root, '.abq', 'batch', 't_batch', 'state.json'), {})
        sc = (stt.get('dispatch') or {}).get('stage_cpus') or {}
        check(sc.get('static') == 4 and sc.get('explicit') == 2,
              '按阶段核数写进批次状态: %s' % sc)
        badform = urllib.parse.urlencode({'id': 't_batch', 'token': tok, 'decision': 'settings',
                                          'cpus_static': '5'}).encode()
        req = urllib.request.Request(base + '/decide', data=badform,
                                     headers={'Content-Type': 'application/x-www-form-urlencoded'})
        try:
            urllib.request.urlopen(req, timeout=10)
            check(False, '超过上限的按阶段核数应当被拒绝')
        except urllib.error.HTTPError as e:
            check(e.code == 400, '按阶段核数超过 4 被拒绝（400）')
        import abq  # 工具箱的闸门，与 abq run 用的是同一个函数
        ok_all, msgs = [], []
        for v in C.read_json(os.path.join(root, '.abq', 'batch', 't_batch', 'plan.json'))['variants']:
            for stage in ('static', 'explicit'):
                inp = v['jobs'][stage]['inp']
                allowed, lines = abq.gate_check(inp)
                ok_all.append(allowed)
                msgs += lines
        check(all(ok_all), 'abq 的 gate_check 直接认可批量审批（%d 个）' % len(ok_all))
        led = C.read_json(os.path.join(root, '.abq', 'review.json'))
        check(led.get('version') == 1 and isinstance(led.get('files'), dict), 'review.json 结构未变（预览面板仍能读）')
        check(sum(1 for e in led['files'].values() if e.get('status') == 'approved') == 7,
              '台账里 7 条批准记录（1 基线 + 6 批量）')
        check(os.path.isfile(os.path.join(root, '.abq', 'batch', 't_batch', 'approval-wave1.md')),
              '写了批量审查意见单')
        # 退回路径
        r2 = http(base + '/api/decide', {'id': 't_batch', 'decision': 'rejected', 'note': ''})
        check(not r2.get('ok'), '退回不写意见会被拒绝')
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=10)
        except subprocess.TimeoutExpired:
            srv.kill()


def t_run(root, case):
    print('\n6) 并发求解与递补')
    code, out = run(['run', 't_batch', '--fake', 'fake_solver.py', '--jobs', '2', '--fake-delay', '1'], case)
    check(code == 0, 'run 成功（rc=%d）' % code)
    check('同时最多 2 个' in out and '来自--jobs' in out, '命令行 --jobs 覆盖审批页设的链数')
    code, out = run(['status', 't_batch'], case)
    check('同时 3 条链' in out, '审批页设的链数留存在状态里（status 可见）')
    st = C.read_json(os.path.join(root, '.abq', 'batch', 't_batch', 'state.json'))
    done = [k for k, v in st['jobs'].items() if v.get('state') == 'completed']
    check(len(done) == 6, '6 个作业全部完成（%d）' % len(done))
    logs = []
    for d, _, fs in os.walk(os.path.join(root, 'case', 'batch', 't_batch')):
        if '_conc.log' in fs:
            logs.append(os.path.join(d, '_conc.log'))
    check(len(logs) == 3, '3 个变体文件夹各有一份自己的并发记录（%d）' % len(logs))
    spans, cur = [], {}
    for f in logs:
        for line in open(f, encoding='utf-8'):
            kind, job, t = line.split()
            if kind == 'START':
                cur[job] = float(t)
            else:
                spans.append((cur.pop(job), float(t)))
    peak, events = 0, []
    for a, b in spans:
        events += [(a, 1), (b, -1)]
    n = 0
    for _, d in sorted(events):
        n += d
        peak = max(peak, n)
    check(peak == 2, '同时在跑的作业数达到上限但不超过 2（峰值 %d）' % peak)
    check(st['run']['peak_wrappers'] == peak and all(j['execution'] is None for j in st['jobs'].values()),
          '包装进程峰值与模拟器日志一致，模拟不生成真实执行回执')
    check(len(spans) == 6, '每个作业恰好跑了一次')
    rep = os.path.join(root, '.abq', 'batch', 't_batch', 'report.md')
    code, out = run(['report', 't_batch'], case)
    check(os.path.isfile(rep), '批次报告写入 report.md')
    check(code == 0 and '| tag |' in out and 'completed' in out, '汇总表生成')


def t_stale(root, case):
    print('\n7) 批准后改动 INP → 失效')
    code, out = run(['plan', '--recipe', 'batch_recipe.json', '--grid', 'K=9', '--id', 't_stale'], case)
    check(code == 0, 'plan 第二个批次（rc=%d）' % code)
    code, out = run(['build', 't_stale', '--all'], case)
    check(code == 0, 'build 第二个批次（rc=%d）' % code)
    plan = C.read_json(os.path.join(root, '.abq', 'batch', 't_stale', 'plan.json'), {})
    items = [{'path': C.rel(root, v['jobs'][k]['inp']), 'status': 'approved', 'note': '测试'}
             for v in plan['variants'] for k in v['jobs']]
    C.set_reviews(root, items)
    import abq
    ok_before = all(abq.gate_check(v['jobs'][k]['inp'])[0] for v in plan['variants'] for k in v['jobs'])
    check(ok_before, '批准后闸门放行（%d 个）' % len(items))
    inp = plan['variants'][0]['jobs']['static']['inp']
    with open(inp, 'a', encoding='utf-8') as f:
        f.write('** tampered\n')
    ent, current = C.review_of(root, C.rel(root, inp))
    check(ent and ent.get('status') == 'approved' and not current, 'review_of 判定为已变更（批准失效）')
    allowed, lines = abq.gate_check(inp)
    check(not allowed, '改动后 gate_check 不再放行: %s' % (lines[1] if len(lines) > 1 else ''))
    code, out = run(['run', 't_stale'], case)
    check(code == 3 and '改过' in out, '批量 run 拒绝已改动的 INP（rc=%d）' % code)


def t_ref_bad(root, case):
    print('\n8) 下游还在引用基线作业 → 判错，不能批准')
    plan = C.read_json(os.path.join(root, '.abq', 'batch', 't_batch', 'plan.json'))
    plan['id'] = 't_bad'
    for v in plan['variants']:
        for stage in v['jobs'].values():
            stage['job'] = stage['job'] + '_b'
            stage['inp'] = os.path.join(os.path.dirname(stage['inp']), stage['job'] + '.inp')
    # 让其中一个变体故意生成 library=base
    plan['variants'][0]['params']['BAD_REF'] = True
    C.save_plan(root, plan)
    C.save_state(root, {'version': 1, 'id': 't_bad', 'created': C.now(), 'stage_cursor': 0,
                        'jobs': {}, 'waves': {}, 'run': {}, 'abort': False})
    code, out = run(['build', 't_bad', '--all'], case)
    check(code == 1 and '引用的是基线作业' in out, 'build 报出错误的基线引用（rc=%d）' % code)
    st = C.read_json(os.path.join(root, '.abq', 'batch', 't_bad', 'state.json'))
    check(bool(st['jobs']['K1/explicit'].get('ref_bad')), 'ref_bad 记录在该作业上')


def t_cpus_plan(root, case):
    print('\n10) recipe 按阶段核数与上限')
    rec = dict(RECIPE)
    rec['name'] = 't_cpus'
    rec['stages'] = [dict(rec['stages'][0], cpus=1), dict(rec['stages'][1], cpus=4)]
    with open(os.path.join(case, 'recipe_cpus.json'), 'w', encoding='utf-8') as f:
        json.dump(rec, f)
    code, out = run(['plan', '--recipe', 'recipe_cpus.json', '--grid', 'K=1'], case)
    check(code == 0, '带按阶段核数的 plan 成功（rc=%d）' % code)
    plan = C.read_json(os.path.join(root, '.abq', 'batch', 't_cpus', 'plan.json'), {})
    check([s.get('cpus') for s in plan['stages']] == [1, 4], '阶段核数写进计划: %s'
          % [s.get('cpus') for s in plan['stages']])
    rec['name'] = 't_cpus5'
    rec['stages'] = [dict(rec['stages'][0], cpus=5)]
    with open(os.path.join(case, 'recipe_cpus.json'), 'w', encoding='utf-8') as f:
        json.dump(rec, f)
    code, out = run(['plan', '--recipe', 'recipe_cpus.json', '--grid', 'K=1'], case)
    check(code != 0 and '4' in out, '阶段核数超过 4 时 plan 拒绝（rc=%d）%s' % (code, out.strip().splitlines()[-1:]))


    # 仅修改临时测试工作区，并还原；正式项目配置不参与。
    cfg = Path(root) / '.abq/config.json'
    saved = cfg.read_bytes()
    try:
        C.write_json(cfg, {'gate': 'human', 'resources': {'max_cpus_per_job': 6, 'max_parallel_jobs': 10}})
        rec.update(name='t_authorized', jobs=9)
        C.write_json(Path(case) / 'recipe_cpus.json', rec)
        args = ['plan', '--recipe', 'recipe_cpus.json', '--grid', 'K=1']
        check(run(args, case)[0] == 0, '工程师上限 6 核 / 10 链允许 5 核 / 9 链计划，不实际派发')
    finally:
        cfg.write_bytes(saved)
    check('派发前须调整' in run(['status', 't_authorized'], case)[1], '上限收紧后旧计划可读且明确提示调整')
    check(run(['run', 't_authorized'], case)[0] == 2, '旧计划不能突破当前并发上限')


def t_trigger(root, case):
    print('\n9) 触发词与文档')
    agents = open(os.path.join(PROJECT, 'AGENTS.md'), encoding='utf-8').read()
    check('批量处理' in agents, 'AGENTS.md 里写了批量处理的触发规则')
    check(os.path.isfile(os.path.join(PROJECT, '.dsh', 'skills', 'abaqus-batch', 'SKILL.md')),
          'skill abaqus-batch 存在')
    check(os.path.isfile(os.path.join(PROJECT, 'abq-batch.cmd')), 'abq-batch.cmd 入口存在')


def t_wave(root, case):
    from batch_server import wave_rows
    print('\n11) 逐阶段生成、审批范围和模拟运行')
    bid = 't_wave'
    keys = ['excavation', 'construction', 'operation']
    stages = [dict(RECIPE['stages'][0], key=key, job='{stage}__{tag}', needs_upstream=i > 0)
              for i, key in enumerate(keys)]
    recipe = dict(RECIPE, name=bid, mode='wave', stages=stages)
    plan_args = ['plan', '--recipe', 'wave.json', '--grid', 'K=1']
    for invalid in ('excavation!', '2'):
        bad = [stages[0], dict(stages[1], key=invalid)]
        C.write_json(os.path.join(case, 'wave.json'), dict(recipe, stages=bad))
        rc, out = run(plan_args, case)
        check(rc == 2 and not os.path.exists(C.plan_path(root, bid)),
              '建计划前拒绝规范化后重复或纯数字的阶段名: ' + invalid)
    C.write_json(os.path.join(case, 'wave.json'), recipe)
    rc, out = run(plan_args, case)
    if not check(rc == 0, '三阶段 wave 计划生成'):
        return
    plan = C.load_plan(root, bid)
    variant = plan['variants'][0]
    vdir = C.absp(root, variant['dir'])
    fake = ['--fake', 'fake_solver.py', '--fake-delay', '1']
    for command in ('build', 'run'):
        args = [command, 't_batch', '--stage', '1'] + (fake if command == 'run' else [])
        rc, out = run(args, case)
        check(rc == 2 and 'pre' in out, 'pre 拒绝单阶段 ' + command)
    for i, key in enumerate(keys):
        # 三种调用方式轮换；同一游标下三种方式必须选中同一阶段。
        st = C.load_state(root, bid)
        options = [[], ['--stage', key], ['--stage', str(i + 1)]]
        check(all(C.stage_scope(plan, st, sel) == ([key], i) for sel in (None, key, str(i + 1))),
              '默认、名称、序号一致：' + key)
        rc, out = run(['build', bid] + options[i], case)
        rows, wave, selected = wave_rows(root, plan, C.load_state(root, bid))
        check(rc == 0 and selected == [key] and wave['index'] == i and len(rows) == 1
              and rows[0]['stage'] == key and rows[0]['exists'], '生成与审批范围一致：' + key)
        if i == 0:
            before = C.sha256_file(C.state_path(root, bid))
            rc, out = run(['next', bid], case)
            check(rc != 0, '未完成时不能推进')
            rc, out = run(['build', bid, '--all'], case)
            check(rc == 2 and '--all' in out, 'wave 拒绝整链生成')
            for selector in ('0', '4', 'unknown', 'construction', '2'):
                for command in ('build', 'run'):
                    args = [command, bid, '--stage', selector] + (fake if command == 'run' else [])
                    rc, out = run(args, case)
                    check(rc == 2 and '阶段' in out and 'Traceback' not in out,
                          '拒绝 %s --stage %s' % (command, selector))
            check(C.sha256_file(C.state_path(root, bid)) == before
                  and not os.path.exists(os.path.join(vdir, '_conc.log'))
                  and not os.path.exists(variant['jobs']['construction']['inp']),
                  '无效请求不写状态、不生成下游输入、不启动作业')
        args = ['run', bid] + options[(i + 1) % 3] + fake
        rc, out = run(args, case)
        st = C.load_state(root, bid)
        check(rc == 0 and ('全部阶段完成' if i == 2 else '下一步') in out
              and C.get_job(st, variant['tag'], key)['state'] == 'completed'
              and not st['run']['active'] and not os.path.exists(os.path.join(C.batch_dir(root, bid), 'run.lock')),
              '完成提示、返回码和锁释放：' + key)
        rc, out = run(args, case)
        check(rc == 0, '重复运行正常返回：' + key)
        rc, out = run(['next', bid], case)
        check((rc != 0 and '最后' in out) if i == 2 else (rc == 0 and '--all' not in out),
              '推进提示符合阶段位置：' + key)
    with open(os.path.join(vdir, '_conc.log'), encoding='utf-8') as log:
        started = [line.split()[1] for line in log if line.startswith('START ')]
    check(started == [variant['jobs'][k]['job'] for k in keys], '严格按三个阶段顺序启动，每个恰好一次')


def t_lifecycle(root, case):
    import batch_server as server
    print('\n12) 失败隔离、仅续跑未尝试项和按版本重新送审')
    bid = 't_life'
    args = ['plan', '--recipe', 'batch_recipe.json', '--grid', 'K=1,2,3', '--id', bid]
    if not check(run(args, case)[0] == 0 and run(['build', bid], case)[0] == 0, '建立三条整链'):
        return
    server.ROOT = root
    handler = server.Handler.__new__(server.Handler)
    def decision(action, snap, **extra):
        return handler.decide(dict(id=bid, decision=action, snapshot=snap, **extra))
    def snapshot():
        plan, state = C.load_batch(root, bid)
        return server.review_snapshot(server.wave_rows(root, plan, state)[0])
    def job(tag='K1', stage='static'):
        return C.get_job(C.load_state(root, bid), tag, stage)
    def submit(fail='', tag=None):
        opts = ['--tag', tag] if tag else []
        return run(['run', bid, '--fake', 'fake_solver.py', '--jobs', '1', '--on-fail', 'stop'] + opts,
                   case, {'TEST_FAIL_JOB': fail}, timeout=30)
    plan = C.load_plan(root, bid)
    batchdir = Path(C.batch_dir(root, bid))
    original = plan['variants'][0]['jobs']
    old_input = Path(original['static']['inp'])
    old_job = original['static']['job']
    retry = ['retry', bid, '--tag', 'K1', '--reason', '修订生成脚本']
    old_snap = snapshot()
    check(decision('approved', old_snap)['count'] == 6, '首次批准仅写入测试工作区')
    first_note = batchdir / 'approval-wave1.md'
    old_files = [batchdir / 'plan.json', first_note, old_input, Path(original['explicit']['inp'])]
    rc, out = submit(old_job)
    check(rc == 1 and job()['state'] == 'failed' and job('K2')['state'] == 'approved'
          and job('K3')['state'] == 'approved' and job(stage='explicit')['state'] == 'approved',
          '失败即停不挂起，当前链后续及另外两条链仍未派发')
    old_files.append(Path(root) / job()['run_log'])
    before = [C.sha256_file(f) for f in old_files]
    rc, out = submit()
    check(rc == 1 and out.count('▶') == 4 and job()['state'] == 'failed'
          and all(C.passed(job(t, 'explicit')) for t in ('K2', 'K3')), '仅续跑另两条链，保留原失败并返回非零')
    rc, out = submit()
    check(rc == 1 and '▶' not in out and '全部阶段完成' not in out, '空队列仍有未决，不能宣称成功')
    check(run(args + ['--force'], case)[0] != 0 and run(['build', bid, '--force', '--tag', 'K2'], case)[0] == 1
          and C.passed(job('K2')), '强制重建不覆盖计划和已完成作业')
    check(run(['build', bid, '--force', '--tag', 'K1'], case)[0] == 1 and job()['state'] == 'failed',
          '强制生成不能改写失败终态')
    with C.batch_lock(root, bid):
        check(run(retry, case)[0] == 2 and submit()[0] == 2, '并发修改和并发派发被同一批次锁拒绝')
        try:
            decision('approved', snapshot())
            check(False, '批次锁内禁止重新审批')
        except C.StageError:
            check(True, '批次锁内禁止重新审批')
    check(run(retry, case)[0] == 0 and job()['state'] == 'pending' and job()['revision'] == 2
          and not (Path(root) / job()['inp']).exists(), 'retry 只登记新版本，不生成、批准或提交')
    check(run(['build', bid, '--tag', 'K1'], case)[0] == 0 and job()['job'] == old_job + '__r2'
          and job(stage='explicit')['refs'][0][1] == job()['job'], '重建整链后，下游改引新作业名')
    check(C.review_of(root, job()['inp'])[0] is None and run(['run', bid, '--tag', 'K1'], case)[0] == 3,
          '重算不能继承旧批准，正式入口在预检处返回 3')
    try:
        decision('approved', old_snap)
        check(False, '旧页面不能批准新版本')
    except ValueError as exc:
        check('刷新' in str(exc) and job()['state'] == 'built', '旧页面不能批准新版本')
    check(decision('rejected', snapshot(), note='复核新引用')['count'] == 2 and job()['state'] == 'rejected'
          and run(['run', bid, '--tag', 'K1'], case)[0] == 3, '退回只影响新版本，未重新批准不得提交')
    check(decision('approved', snapshot())['count'] == 2 and job()['state'] == 'approved',
          '重新审批只涉及两份新输入，不改动其他已完成作业')
    rc, out = submit(job()['job'], 'K1')
    check(rc == 1 and run(retry, case)[0] == 0 and job()['revision'] == 3, '再次失败保留第 2 次尝试，登记 r3')
    check(run(['build', bid, '--tag', 'K1'], case)[0] == 0 and decision('approved', snapshot())['count'] == 2
          and submit(tag='K1')[0] == 0 and C.passed(job(stage='explicit')), '第三版经重新生成和审批后模拟通过')
    rc, out = run(['report', bid], case)
    report = C.read_json(batchdir / 'report.json')
    check(rc == 0 and [j['revision'] for j in report['history']] == [1, 2]
          and all(j['state'] == 'failed' for j in report['history']) and report['rows'][0]['revision'] == 3
          and report['rows'][0]['simulated'] and '历史失败尝试' in out, '报告分开显示当前版本及两次历史失败')
    check(before == [C.sha256_file(f) for f in old_files] and C.review_of(root, C.rel(root, str(old_input)))[1],
          '初始计划、原始两份输入、旧批准及失败日志保持不变')
    check(run(retry, case)[0] == 2 and '▶' not in submit()[1], '成功后不能登记失败重算或重复派发')


def t_pending(root, case):
    import abq_batch as batch
    import abq
    print('\n13) 锁、回执、核查和历史状态')
    bid = 't_pending'
    recipe = dict(RECIPE, mode='wave', name=bid)
    C.write_json(os.path.join(case, 'pending.json'), recipe)
    args = ['plan', '--recipe', 'pending.json', '--grid', 'K=1,2,3,4,5,6']
    if not check(run(args, case)[0] == 0 and run(['build', bid], case)[0] == 0, '生成待核实作业夹具'):
        return
    plan, st = C.load_batch(root, bid)
    info = plan['variants'][0]['jobs']['static']
    lock = Path(info['inp']).with_suffix('.lck')
    lock.write_text('test', encoding='utf-8')
    for tag, state in [('K2', 'skipped'), ('K3', 'running'), ('K4', 'unconfirmed'), ('K5', 'failed')]:
        C.set_job(st, tag, 'static', state=state)
    C.save_state(root, st)
    args = ['run', bid, '--fake', 'fake_solver.py']
    rc, out = run(args, case, {'TEST_VERDICT': 'REVIEW'})
    st = C.load_state(root, bid)
    blocked = C.get_job(st, 'K1', 'static')
    check(rc == 1 and out.count('▶') == 1 and blocked['state'] == 'dispatch_blocked'
          and not blocked.get('started_at') and 'rc' not in blocked, '已有 .lck 只隔离冲突，旧状态不派发，其他工况可运行')
    lock.unlink()
    rc, out = run(args, case)
    check(rc == 1 and '▶' not in out and C.get_job(C.load_state(root, bid), 'K1', 'static') == blocked,
          '锁消失不自动认定成功，也不允许原名重提')
    check(all(run(['retry', bid, '--tag', t, '--reason', 'test'], case)[0] == 2 for t in ('K1', 'K5')),
          '冲突或只有旧 failed 标记，均不能当作已确认失败重算')
    review = C.get_job(st, 'K6', 'static')
    check(review['state'] == 'completed' and review['verdict'] == 'REVIEW' and not C.passed(review),
          '完成与核查分离，REVIEW 不是通过')
    # 用独立的小批次验证 REVIEW 是唯一的推进阻碍。
    bid2 = 't_review'
    run(['plan', '--recipe', 'pending.json', '--grid', 'K=6', '--id', bid2], case)
    run(['build', bid2], case)
    rc, out = run(['run', bid2, '--fake', 'fake_solver.py'], case, {'TEST_VERDICT': 'REVIEW'})
    check(rc == 1 and run(['next', bid2], case)[0] == 1 and C.load_state(root, bid2)['stage_cursor'] == 0,
          '只剩 completed + REVIEW 时仍不可 next')
    folder, job = str(lock.parent), info['job']

    def outcome():
        return batch.solver_outcome(abq, folder, job, blocked['inp_sha256'])

    C.write_json(lock.with_suffix('.runinfo.json'), {'job': job, 'inpSha256': blocked['inp_sha256']})
    C.write_text(lock.with_suffix('.abqlog'), 'Abaqus Error: Detected lock file job.lck')
    check(outcome() == 'dispatch_blocked', '包装程序报锁冲突，即使写出 runinfo 也不算求解失败')
    C.write_text(lock.with_suffix('.abqlog'), 'Abaqus Error: launcher exited')
    check(outcome() == 'unconfirmed', '仅包装程序报错，不能推断分析失败')
    C.write_text(lock.with_suffix('.sta'), 'THE ANALYSIS HAS NOT BEEN COMPLETED')
    check(outcome() == 'failed', '匹配输入的明确未完成终态可识别为求解失败')
    C.write_text(lock.with_suffix('.abqlog'), '')
    C.write_text(lock.with_suffix('.sta'), 'THE ANALYSIS HAS COMPLETED SUCCESSFULLY')
    check(outcome() == 'unconfirmed', '完成标记不替代缺失的求解器退出状态')
    for exit_code, timeout in [(2, False), (0, True), (0, False)]:
        C.write_json(lock.with_suffix('.runinfo.json'), {'job': job, 'inpSha256': blocked['inp_sha256'],
                     'solver_exit': exit_code, 'timed_out': timeout})
        if exit_code or timeout:
            check(outcome() == 'unconfirmed', '成功标记与退出状态冲突时隔离：%s / %s' % (exit_code, timeout))
    check(outcome() == 'completed' and batch.solver_outcome(abq, folder, job, 'wrong') == 'unconfirmed',
          '核对真实诊断解析路径：完成证据与输入指纹必须同时匹配')


    rc, out = run(args, case)
    check(rc == 1 and '▶' not in out and C.get_job(C.load_state(root, bid), 'K1', 'static') == blocked,
          '外部完成后保留派发受阻记录，不重提也不自动认领其他队列的成果')


def t_resume_wave(root, case):
    print('\n14) 80 项逐阶段模拟：失败、续跑、单项重算和下游引用')
    bid = 't_resume'
    recipe = dict(RECIPE, mode='wave', name=bid)
    C.write_json(os.path.join(case, 'resume.json'), recipe)
    grid = 'K=' + ','.join(str(i) for i in range(1, 81))
    rc, out = run(['plan', '--recipe', 'resume.json', '--grid', grid], case)
    if not check(rc == 0 and run(['build', bid], case)[0] == 0, '准备 80 个临时工况的第一阶段'):
        return
    args = ['run', bid, '--fake', 'fake_solver.py', '--jobs', '1', '--on-fail', 'stop']
    rc, out = run(args, case, {'TEST_FAIL_JOB': 'base__K13'}, timeout=60)
    st = C.load_state(root, bid)
    failed = C.get_job(st, 'K13', 'static')
    check(rc == 1 and failed['state'] == 'failed' and sum(C.passed(j) for j in st['jobs'].values()) == 12
          and sum(j['state'] == 'built' for j in st['jobs'].values()) == 67, '第 13 项模拟失败，12 项通过、67 项未启动')

    def launches():
        counts = {}
        for v in C.load_plan(root, bid)['variants']:
            log = Path(C.absp(root, v['dir'])) / '_conc.log'
            if log.exists():
                for line in log.read_text(encoding='utf-8').splitlines():
                    if line.startswith('START '):
                        name = line.split()[1]
                        counts[name] = counts.get(name, 0) + 1
        return counts

    before = launches()
    rc, out = run(args, case, timeout=90)
    st = C.load_state(root, bid)
    after = launches()
    check(before == {'base__K%d' % i: 1 for i in range(1, 14)}
          and after == {'base__K%d' % i: 1 for i in range(1, 81)},
          '模拟器启动日志：续跑只启动余下 67 个，全部 80 项各启动一次')
    check(rc == 1 and C.get_job(st, 'K13', 'static') == failed
          and sum(C.passed(j) for j in st['jobs'].values()) == 79, '79 项通过，原失败记录逐字段不变，批次仍未通过')
    check(run(['next', bid], case)[0] == 1 and run(['retry', bid, '--tag', 'K13', '--reason', '测试'], case)[0] == 0
          and run(['build', bid, '--tag', 'K13'], case)[0] == 0, '单项重算不移动游标，保留另外 79 项')
    rc, out = run(args + ['--tag', 'K13'], case)
    check(rc == 0 and out.count('▶') == 1 and run(['next', bid], case)[0] == 0
          and run(['build', bid, '--tag', 'K13'], case)[0] == 0
          and C.get_job(C.load_state(root, bid), 'K13', 'explicit')['refs'][0][1] == 'base__K13__r2',
          '当前波全部通过后推进，下一波正确引用 r2')


def t_abort(root, case):
    print('\n15) 停止派发不打断运行中的作业')
    bid = 't_abort'
    rc, out = run(['plan', '--recipe', 'batch_recipe.json', '--grid', 'K=1,2', '--id', bid], case)
    if not check(rc == 0 and run(['build', bid], case)[0] == 0, '生成中断测试夹具'):
        return
    # Windows 的只读句柄会暂时阻止原子替换。持有后延迟释放，验证状态写入可恢复。
    import threading
    state = C.load_state(root, bid)
    state['io_check'] = 'ok'
    with open(C.state_path(root, bid), 'rb') as reader:
        timer = threading.Timer(0.12, reader.close)
        timer.start()
        try:
            C.save_state(root, state)
        finally:
            timer.join()
    check(C.load_state(root, bid).get('io_check') == 'ok', '状态被短时读取时仍可完成原子更新')
    args = ['run', bid, '--fake', 'fake_solver.py', '--jobs', '1']
    env = dict(os.environ, PYTHONUTF8='1', ABQ_PYTHON=sys.executable)
    with subprocess.Popen([sys.executable, BATCH_PY] + args + ['--fake-delay', '2'], cwd=case,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env) as proc:
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and proc.poll() is None:
            if C.get_job(C.load_state(root, bid), 'K1', 'static')['state'] == 'running':
                break
            time.sleep(0.05)
        abort_rc, _ = run(['abort', bid], case)
        output, _ = proc.communicate(timeout=20)
    st = C.load_state(root, bid)
    if 'aborted' not in st['run']:
        raise AssertionError('停止时未写入派发终态：' + output.decode('utf-8', 'replace'))
    check(abort_rc == 0 and proc.returncode == 1 and st['run']['aborted'] and not st['run']['active']
          and C.passed(C.get_job(st, 'K1', 'static')) and sum(j['state'] == 'built' for j in st['jobs'].values()) == 3,
          'abort 后运行项正常结束，未派发项保留，不写 skipped')
    rc, out = run(args, case)
    check(rc == 0 and out.count('▶') == 3 and '▶ base__K1（' not in out,
          '停止后从已完成前缀继续，不重算第一项')


# 单作业入口走实际的参数解析、输入审批和回执写入；仅在测试进程的求解器边界截获参数。
CAPTURE = r"""
import sys, json, time
from pathlib import Path
sys.path.insert(0, ABQ_TOOLS)
import abq

def capture(args, cwd, log_path, timeout):
    job = args[0].split('=', 1)[1]
    Path(job + '.captured.json').write_text(json.dumps(args), encoding='utf-8')
    if Path(cwd).parent.name == 't_exp_only':
        # 等四个独立子进程均进入模拟求解边界；用各自的起止时间复核重叠区间。
        start = time.monotonic()
        while len(list(Path(cwd).parent.glob('*/*.captured.json'))) < 4 and time.monotonic() - start < 10:
            time.sleep(0.02)
        time.sleep(0.1)
        Path(job + '.span.json').write_text(json.dumps([start, time.monotonic()]), encoding='utf-8')
    Path(job + '.odb').write_bytes(b'simulated')
    Path(job + '.sta').write_text('THE ANALYSIS HAS COMPLETED SUCCESSFULLY\n', encoding='utf-8')
    return 0, False, 0.1, ''

original_verify = abq.verify_job
def verify(cwd, job, *args):
    result = original_verify(cwd, job, *args)
    if Path(cwd).parent.name == 't_mismatch':
        path = Path(job + '.runinfo.json')
        info = json.loads(path.read_text(encoding='utf-8'))
        info['execution']['solver_args'].append('double=both')
        path.write_text(json.dumps(info), encoding='utf-8')
    return result

abq.run_abaqus = capture
abq.verify_job = verify
abq.extract = lambda *a: ({'steps': [{'name': 'S', 'procedure':'STATIC', 'nFrames':2, 'timePeriod':1}], 'frame': {'index':1, 'step':'S', 'frameValue':1}}, '')
abq.record_experience = lambda *a, **kw: None
# 显式夹具模拟大模型，静力夹具保留真实小网格，测试自动降核。
if abq.is_explicit(sys.argv[2] + '.inp'):
    abq.node_count = lambda inp: 30000
sys.exit(abq.main())
"""


def t_resources(root, case):
    import abq_batch as batch
    import batch_server as server
    import contextlib
    import io
    from unittest.mock import patch
    print('\n16) 资源配置、精度、启动参数与执行回执（截获命令，不运行求解器）')
    bid = 't_resources'
    C.write_text(Path(case) / 'explicit_gen.py', GEN.replace("'*Static'", "'*Dynamic, Explicit'"))
    recipe = dict(RECIPE, name=bid, jobs=1, cpus=2, stages=[
        dict(RECIPE['stages'][0], cpus=3),
        dict(RECIPE['stages'][1], script='explicit_gen.py', cpus=4, precision='double')])
    args = ['plan', '--recipe', 'resources.json', '--grid', 'K=1,2,3']
    for setting in ({'jobs': 9}, {'cpus': 0}, {'precision': 'full'}):
        C.write_json(Path(case) / 'resources.json', dict(recipe, **setting))
        check(run(args, case)[0] == 2 and not os.path.isfile(C.plan_path(root, bid)), '计划拒绝非法设置 %s' % setting)
    C.write_json(Path(case) / 'resources.json', recipe)
    if not check(run(args, case)[0] == 0, '登记混合链夹具'):
        return
    rc, text = run(['build', bid], case)
    if not check(rc == 1 and '没有密度' in text, '缺密度的显式输入被拒绝，不能直接批准'):
        return
    # 仅给显式模拟输入补齐材料，不更改体检判据。采用 mm、N、s、t 单位。
    explicit = GEN.replace("'*Static'", "'*Dynamic, Explicit'").replace(
        "'*Material, name=M',", "'*Material, name=M', '*Density', '7.85e-9,',")
    C.write_text(Path(case) / 'explicit_gen.py', explicit)
    if not check(run(['build', bid], case)[0] == 0, '补齐密度后生成静力 + 显式动力混合链'):
        return
    server.ROOT = root
    handler = server.Handler.__new__(server.Handler)

    def state():
        return handler._state(bid, *C.load_batch(root, bid))

    def save(**kw):
        return handler.decide(dict(id=bid, decision='settings', **kw))

    initial = state()
    req = initial['dispatch']['resolved']['stages']
    check(req['static']['precision'] == 'default' and req['explicit']['precision'] == 'double'
          and req['explicit']['cpus'] == 4, '阶段覆盖计划默认，静力阶段不携带显式精度')
    save(cpus=2, cpus_explicit=1, precision_explicit='single', jobs=2)
    req = state()['dispatch']['resolved']['stages']
    check(req['static']['cpus'] == 2 and req['explicit']['cpus'] == 1
          and req['explicit']['precision'] == 'single', '审批阶段优先于审批全局和计划')
    for invalid in ({'resource_snapshot': initial['resource_snapshot'], 'jobs': 4}, {'precision_explicit': 'unknown'}):
        try:
            save(**invalid)
            check(False, '应拒绝陈旧页面或错误精度')
        except ValueError:
            check(state()['dispatch']['jobs'] == 2, '陈旧页面或错误精度不覆盖设置')
    save(cpus='', cpus_explicit='', precision_explicit='')
    check(state()['dispatch']['resolved']['stages'] == initial['dispatch']['resolved']['stages'],
          '清空页面覆盖，恢复各阶段计划值')
    save(cpus_explicit=1, precision_explicit='double')
    check(not any(r['state'] == 'approved' for r in state()['rows']), '保存参数不等于审批输入')
    handler.decide(dict(id=bid, decision='approved', snapshot=state()['snapshot'], ack='1'))
    stub = Path(case) / 'capture.py'
    C.write_text(stub, CAPTURE.replace('ABQ_TOOLS', repr(os.path.join(TOOLS, 'abq'))))

    def submit(*options):
        out = io.StringIO()
        old = os.getcwd()
        try:
            os.chdir(case)
            with patch.object(batch, 'ABQ_PY', str(stub)), patch.object(batch._abq(), 'commit_headroom_gb', return_value=8), \
                    contextlib.redirect_stdout(out):
                rc = batch.main(['run', bid] + list(options))
        finally:
            os.chdir(old)
        return rc, out.getvalue()

    for opts in (['--jobs', '0'], ['--cpus', '8'], ['--double']):
        rc, out = submit(*opts)
        check(rc == 2 and '▶' not in out and not C.load_state(root, bid)['run'],
              '不合法的请求或精度与分析步冲突，整批未派发：' + ' '.join(opts))
    rc, out = submit('--tag', 'K1', '--jobs', '1')
    if not check(rc == 0 and out.index('覆盖原值 2') < out.index('▶'), '派发前显示临时覆盖，不改审批设置'):
        print(out)
        return
    st = C.load_state(root, bid)
    static, dynamic = (C.get_job(st, 'K1', k) for k in ('static', 'explicit'))
    check(st['dispatch']['jobs'] == 2 and static['resource_request']['cpus'] == 3
          and static['execution']['cpus'] == 1 and static['execution']['cpu_note']
          and not any(a.startswith('double=') for a in static['execution']['solver_args']),
          '小网格请求 3 核、实际传参 1 核，记录降核原因与默认精度')
    check('cpus=1' in dynamic['execution']['solver_args'] and 'double=both' in dynamic['execution']['solver_args'],
          '显式大模型指定 1 核不被提升为 4 核，双精度传至最终命令')
    save(cpus_explicit=4, precision_explicit='single')
    rc, out = submit('--tag', 'K2')
    second = C.get_job(C.load_state(root, bid), 'K2', 'explicit')
    check(rc == 0 and 'cpus=4' in second['execution']['solver_args'] and 'double=off' in second['execution']['solver_args'],
          '显式单精度与 4 核正确传递')
    rc, out = submit('--tag', 'K3', '--precision', 'default', '--cpus', '2')
    third = C.get_job(C.load_state(root, bid), 'K3', 'explicit')
    check(rc == 0 and 'cpus=2' in third['execution']['solver_args']
          and not any(a.startswith('double=') for a in third['execution']['solver_args']),
          '命令行临时覆盖精度和核数；default 不发送 double 参数')
    # 模拟求解完成，但未提供必查项。只补核，不重复运行。
    original_bid = bid
    bid = 't_recheck'
    C.write_json(Path(case) / 'resources.json', dict(recipe, name=bid, stages=recipe['stages'][:1]))
    if check(run(args[:-1] + ['K=91'], case)[0] == 0 and run(['build', bid], case)[0] == 0, '准备缺专项证据的作业'):
        handler.decide(dict(id=bid, decision='approved', snapshot=state()['snapshot'], ack='1'))
        rc, out = submit()
        j = C.get_job(C.load_state(root, bid), 'K91', 'static')
        check(rc != 0 and j['state'] == 'completed' and j['verdict'] == 'REVIEW' and not C.passed(j),
              '缺专项证据保留 completed，核查 REVIEW，不作为求解失败')
        name = j['job']
        folder = (Path(root) / j['inp']).parent
        initial = C.read_json(folder / (name + '.verify.json'))
        script = folder / 'test_post.py'
        script.write_text('# fixture', encoding='utf8')
        C.write_json(folder / (name + '.checks.json'), dict(job=name, inp_sha256=j['inp_sha256'],
            odb_sha256=initial['odb_sha256'], script=script.name, script_sha256=C.V.digest(script),
            items=[dict(name='transfer', criterion='节点一一对应', status='PASS', evidence='合成 4/4')]))
        abq = batch._abq()
        with patch.object(abq, 'run_abaqus', side_effect=AssertionError('不能调用求解器')):
            abq.verify_job(str(folder), name, data={'steps': [{'name': 'S'}], 'frame': {'index': 1}})
        check(not C.passed(C.get_job(C.load_batch(root, bid)[1], 'K91', 'static')), '新回执未关联前不自动变为通过')
        attach = ['recheck', bid, '--tag', 'K91', '--stage', 'static']
        rc, out = run(attach, case)
        now = C.get_job(C.load_batch(root, bid)[1], 'K91', 'static')
        check(rc == 0 and C.passed(now) and now['run_id'] == j['run_id'] and now['run_verdict'] == 'REVIEW'
              and now['started_at'] == j['started_at'], '同次求解 recheck 可补核且保留初判和原始执行时间 ' + out[-100:])
        rc, out = run(['report', bid], case)
        check(rc == 0 and '不代表通过' in out and '合成测试声明 A9' in out, '报告区分程序核查与物理核验声明')
        runfile = folder / (name + '.runinfo.json')
        info = C.read_json(runfile)
        C.write_json(runfile, dict(info, run_id='another'))
        abq.verify_job(str(folder), name, data={'steps': [{'name': 'S'}], 'frame': {'index': 1}})
        check(run(attach, case)[0] != 0 and not C.passed(C.get_job(C.load_batch(root, bid)[1], 'K91', 'static')),
              '即使 INP 一样也不能补入另一次求解的回执')
    bid = original_bid
    # 单独的显式夹具可直接检查 --double，不修改任何作业状态。
    one = dict(recipe, name='t_exp_only', stages=[dict(recipe['stages'][1], key='op', precision='single')])
    C.write_json(Path(case) / 'resources.json', one)
    rc, out = run(args[:-1] + ['K=5,6,7,8'], case)
    if check(rc == 0 and run(['build', 't_exp_only'], case)[0] == 0, '准备四条独立的显式链'):
        bid = 't_exp_only'
        handler.decide(dict(id=bid, decision='approved', snapshot=state()['snapshot'], ack='1'))
        rc, out = submit('--double', '--jobs', '4')
        _, parallel = C.load_batch(root, bid)
        records = list(parallel['jobs'].values())
        check(rc == 0 and len(records) == 4 and all('double=both' in r['execution']['solver_args']
              and 'cpus=4' in r['execution']['solver_args'] for r in records),
              '四条链统一传递双精度和 4 核，覆盖原单精度配置')
        spans = [C.read_json((Path(root) / r['inp']).with_suffix('.span.json')) for r in records]
        check(parallel['run']['peak_wrappers'] == 4 and all(spans)
              and max(t[0] for t in spans) < min(t[1] for t in spans),
              '四个模拟求解区间确实重叠，独立复核队列峰值 4')
        sample = records[0]
        for changed in ('cpus=1', 'double=off'):
            receipt = dict(sample['execution'])
            receipt['solver_args'] = [changed if t.split('=')[0] == changed.split('=')[0] else t
                                      for t in receipt['solver_args']]
            info = {'job': sample['job'], 'inpSha256': sample['inp_sha256'], 'execution': receipt}
            check(batch.matching_execution(info, sample['job'], sample['inp_sha256'], sample['resource_request']) is None,
                  '拒绝字段与求解器命令不符的回执：' + changed)
        bid = 't_resources'
    rc, out = run(['report', bid], case)
    report = C.read_json(Path(C.batch_dir(root, bid)) / 'report.json')
    check(rc == 0 and '包装进程峰值' in out and report['rows'][0]['execution']['cpus'] == 1
          and report['rows'][0]['resource_request']['cpus'] == 3, '汇总保留各次请求与执行参数，不以最新页面值回填')
    for row in report['rows']:
        if row['execution']:
            captured = C.read_json((Path(root) / row['inp']).with_suffix('.captured.json'))
            check(captured == row['execution']['solver_args'], '回执逐项匹配截获的求解器命令：' + row['job'])

    bid = 't_mismatch'
    C.write_json(Path(case) / 'resources.json', dict(recipe, name=bid, mode='wave'))
    rc, out = run(args[:-1] + ['K=9'], case)
    if check(rc == 0 and run(['build', bid], case)[0] == 0, '准备回执异常夹具'):
        handler.decide(dict(id=bid, decision='approved', snapshot=state()['snapshot'], ack='1'))
        rc, out = submit()
        mismatch = C.get_job(C.load_state(root, bid), 'K9', 'static')
        check(rc == 1 and mismatch['state'] == 'unconfirmed' and mismatch['execution'] is None
              and mismatch['verdict'] == 'PASS' and run(['next', bid], case)[0] == 1,
              '即使模拟核查通过，执行命令与请求不符也不推进下一阶段')
        check(run(['report', bid], case)[0] == 0, '异常回执不作为匹配记录写入汇总')


def main():
    root, case = make_workspace()
    print('临时工作区: %s' % root)
    try:
        t_baseline(root, case)
        t_plan(root, case)
        t_build(root, case)
        t_gate(root, case)
        t_approve(root, case)
        t_run(root, case)
        t_stale(root, case)
        t_ref_bad(root, case)
        t_trigger(root, case)
        t_cpus_plan(root, case)
        t_wave(root, case)
        t_lifecycle(root, case)
        t_pending(root, case)
        t_resume_wave(root, case)
        t_abort(root, case)
        t_resources(root, case)
    finally:
        if os.path.dirname(os.path.realpath(root)) != os.path.realpath(os.path.join(PROJECT, 'work')) or not os.path.basename(root).startswith('_batch_test_'):
            raise RuntimeError('unexpected test directory')
        shutil.rmtree(root)
    print('\n%d 项失败' % len(FAILS))
    for f in FAILS:
        print('  FAIL ' + f)
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
