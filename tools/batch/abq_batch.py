# -*- coding: utf-8 -*-
"""abq-batch — 成熟模型系统的批量建模、批量审批、批量求解。

用法（完整说明见 `abq-batch -h` 与 skill `abaqus-batch`）：

    abq-batch baseline <基线作业名...>     认定成熟基线（必须先跑通并核查过）
    abq-batch plan --recipe batch_recipe.json --params params.csv
    abq-batch build  <批次> [--all]
    abq-batch approve <批次>                           打开批量审批页，等人点“批准”
    abq-batch run    <批次> --jobs 2                   并发求解，跑完一个补一个
    abq-batch retry  <批次> --tag <工况> --reason <原因>   仅登记新版本，须重新生成、审批
    abq-batch recheck <批次> --tag <工况> --stage <阶段键>   只关联同次求解的核查记录
    abq-batch status <批次>
    abq-batch report <批次>

设计要点（有意为之）：
  * 求解一律走 `abq run`，逐个 INP 核 `abq gate_check()`，审批结论写进同一份
    `.abq/review.json`；本工具不直接调用 abaqus，不绕过人工审查闸门。
  * 计划与状态在 `.abq/batch/<id>/`，不覆盖任何已有文件。
  * 一次只允许一个 run 进程；run 只派发明确未尝试的作业，失败后须显式登记 retry。
"""
import argparse
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
import csv
import io
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import batch_core as C  # noqa: E402
import batch_sources as S  # noqa: E402

ABQ_PY = os.path.join(C.TOOLS, 'abq', 'abq.py')
SERVER = os.path.join(HERE, 'batch_server.py')
PREVIEW_PORT = int(os.environ.get('ABQ_PREVIEW_PORT', '8767'))
BATCH_PORT = int(os.environ.get('ABQ_BATCH_PORT', '8766'))
STAGE_TIMEOUT = 3600
RUN_MARGIN = 300

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except AttributeError:
    pass


def P(*lines):
    for l in lines:
        print(l, flush=True)


# ================================================================ 小工具
def _abq():
    """延迟 import 工具箱模块（复用它的闸门、诊断、核查与取数，绝不重复实现）。"""
    sys.path.insert(0, os.path.join(C.TOOLS, 'abq'))
    sys.path.insert(0, os.path.join(C.TOOLS, 'preview'))
    import abq
    return abq


def sanitize(s, fallback='v'):
    s = re.sub(r'[^0-9A-Za-z_.-]+', '_', str(s)).strip('_.-')
    return s[:60] or fallback


def variant_folder(v):
    """变体的文件夹名：参数-值（多个用 _ 连接），例如 T_HOT-60_T_COLD-20；没有参数就用 tag。

    分隔符用 '-' 而不是 '='：Abaqus 的启动器把命令行里的 `名字=值` 当参数解析，
    路径里一旦出现 '=' 就会被截断（实测 `...\\T_HOT=60\\x.odb` 传给 python 变成 `b\\x.odb`），
    读结果、核查、探针全部失效。页面和报告里显示参数时仍然用 `T_HOT=60` 的写法。
    """
    parts = ['%s-%s' % (k, v['params'][k]) for k in sorted(v['params'])]
    name = '_'.join(parts) if parts else v['tag']
    name = re.sub(r'[<>:"/\\|?*=\x00-\x1f]+', '-', str(name)).strip(' .-')
    name = name[:90].rstrip(' .-')
    return name or v['tag']


def coerce(v):
    if not isinstance(v, str):
        return v
    t = v.strip()
    if t == '':
        return t
    try:
        if re.fullmatch(r'[-+]?\d+', t):
            return int(t)
        if re.fullmatch(r'[-+]?\d*\.\d+(?:[eE][-+]?\d+)?', t) or re.fullmatch(r'[-+]?\d+[eE][-+]?\d+', t):
            return float(t)
    except ValueError:
        pass
    if t.lower() in ('true', 'false'):
        return t.lower() == 'true'
    return t


def http_json(url, payload=None, timeout=10):
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode('utf-8')
        headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(url, data=data, headers=headers,
                                 method='POST' if data is not None else 'GET')
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8'))


def port_alive(port):
    import socket
    s = socket.socket()
    s.settimeout(0.3)
    try:
        s.connect(('127.0.0.1', port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def free_port(start):
    p = start
    while p < start + 40 and port_alive(p):
        p += 1
    return p


# ================================================================ baseline
def cmd_baseline(a):
    root = C.workspace_root(os.getcwd())
    abq = _abq()
    rec_path = os.path.join(C.batch_root(root), 'baseline.json')
    rec = C.read_json(rec_path, None) or {'version': 1, 'jobs': {}}
    rec.setdefault('jobs', {})
    bad = 0
    for arg in a.jobs:
        # 相对路径也按当前目录解析：work\case\job 与 job 两种写法都要能用
        p = os.path.abspath(arg)
        job = os.path.basename(p)
        if job.lower().endswith('.inp'):
            job = job[:-4]
        cwd = os.path.dirname(p) or os.getcwd()
        cwd = os.path.abspath(cwd)
        inp = os.path.join(cwd, job + '.inp')
        P('— 认定基线 %s（%s）' % (job, cwd))
        if not os.path.isfile(inp):
            P('  ✗ 找不到 %s' % inp)
            bad += 1
            continue
        rel_inp = C.rel(root, inp)
        ent, current = C.review_of(root, rel_inp)
        d = abq.diag.diagnose(cwd, job)
        odb = os.path.join(cwd, job + '.odb')
        ver = C.read_json(os.path.join(cwd, job + '.verify.json'), None)
        problems = []
        if not (ent and current and ent.get('status') == 'approved'):
            problems.append('这份 INP 没有有效的批准记录（先走 abq run 闸门并让用户批准）')
        if d['state'] != 'completed':
            problems.append('求解状态不是 completed（当前 %s）' % d['state'])
        if not os.path.isfile(odb):
            problems.append('没有结果库 %s.odb' % job)
        if not ver:
            problems.append('没有 %s.verify.json（先跑 abq verify %s 留档）' % (job, job))
        elif not isinstance(ver, dict) or ver.get('verdict') not in C.V.PASS:
            problems.append('核查未通过或待复核，不能认定基线')
        else:
            try:
                C.V.receipt(cwd, job, C.sha256_file(inp))
            except (ValueError, OSError, TypeError, KeyError) as exc:
                problems.append('基线核查依据不符：%s' % exc)
        for p in problems:
            P('  ✗ ' + p)
        if problems:
            bad += 1
            continue
        still = [it for it in (a.also or []) if it]
        rec['jobs'][job] = {
            'job': job, 'dir': C.rel(root, cwd), 'inp': rel_inp,
            'inp_sha256': C.sha256_file(inp), 'inp_bytes': os.path.getsize(inp),
            'odb': C.rel(root, odb), 'odb_mtime': os.path.getmtime(odb),
            'verify_sha256': C.sha256_file(os.path.join(cwd, job + '.verify.json')),
            'verify_verdict': ver.get('verdict'), 'approved_at': ent.get('decidedAt'),
            'recorded': C.now(), 'note': a.note or '',
            'also': still,
        }
        P('  ✓ 已记录：指纹 %s…，核查 %s，批准于 %s' % (
            rec['jobs'][job]['inp_sha256'][:12], ver.get('verdict'), ent.get('decidedAt')))
    if bad:
        P('', '有 %d 个作业没有通过认定，未写入基线表。' % bad)
        return 1
    rec['updated'] = C.now()
    os.makedirs(C.batch_root(root), exist_ok=True)
    C.write_json(rec_path, rec)
    P('', '基线表: %s（共 %d 个作业）' % (C.rel(root, rec_path), len(rec['jobs'])))
    return 0


def baseline_record(root, job):
    rec = C.read_json(os.path.join(C.batch_root(root), 'baseline.json'), None) or {}
    return (rec.get('jobs') or {}).get(job)


# ================================================================ recipe / plan
def load_variants(recipe, params_file, grid):
    """-> [{tag, params}]，来自 --params（csv/json）、--grid 或 recipe['params']。"""
    rows = []
    if params_file:
        p = os.path.abspath(params_file)
        if not os.path.isfile(p):
            raise SystemExit('找不到参数表: %s' % p)
        if p.lower().endswith('.json'):
            data = C.read_json(p, None)
            if isinstance(data, dict):
                data = data.get('variants') or data.get('params')
            if not isinstance(data, list):
                raise SystemExit('参数 JSON 必须是数组，或 {"variants": [...]}')
            for it in data:
                if not isinstance(it, dict):
                    raise SystemExit('参数 JSON 的每一项必须是对象: %r' % (it,))
                rows.append(dict(it))
        else:
            with io.open(p, encoding='utf-8-sig', newline='') as f:
                for row in csv.DictReader(f):
                    rows.append({k: coerce(v) for k, v in row.items() if k is not None})
    elif grid:
        combos = [{}]
        for item in grid:
            if '=' not in item:
                raise SystemExit('--grid 的格式是 名字=值1,值2: %s' % item)
            k, v = item.split('=', 1)
            vals = [coerce(x) for x in v.split(',') if x.strip() != '']
            combos = [dict(c, **{k.strip(): val}) for c in combos for val in vals]
        rows = combos
    elif isinstance(recipe.get('params'), list):
        rows = [dict(x) for x in recipe['params']]
    if not rows:
        raise SystemExit('没有参数组合：用 --params 表、--grid K=v1,v2，或在 recipe 里写 "params": [...]')

    out, used, n = [], set(), 0
    for i, r in enumerate(rows):
        tag = r.pop('tag', None) or r.pop('TAG', None) or r.pop('_tag', None)
        if tag is None:
            tag = '_'.join('%s%s' % (sanitize(k, 'k'), sanitize(v, 'v')) for k, v in r.items()) or ('v%02d' % (i + 1))
        tag = sanitize(tag, 'v%02d' % (i + 1))
        base, k = tag, 2
        while tag in used:
            tag = '%s_%d' % (base, k)
            k += 1
        used.add(tag)
        out.append({'tag': tag, 'params': r})
        n += 1
    return out


def cmd_plan(a):
    root = C.workspace_root(os.getcwd())
    limits = C.limits(root)
    rpath = os.path.abspath(a.recipe)
    recipe = C.read_json(rpath, None)
    if not isinstance(recipe, dict):
        raise SystemExit('读不了 recipe: %s' % rpath)
    stages = recipe.get('stages') or []
    if not stages:
        raise SystemExit('recipe 里没有 stages')
    base_jobs = []
    for s in stages:
        bj = s.get('baseline_job')
        if bj and bj not in base_jobs:
            base_jobs.append(bj)
    if not base_jobs:
        raise SystemExit('每个 stage 都要写 "baseline_job"：这一阶段在成熟模型里对应的作业名')

    # 成熟基线必须已经认定，且基线 INP 不能再变
    problems = []
    for bj in base_jobs:
        rec = baseline_record(root, bj)
        if not rec:
            problems.append('基线作业 %s 没有认定过：先 abq-batch baseline %s' % (bj, bj))
            continue
        p = C.absp(root, rec['inp'])
        if not os.path.isfile(p):
            problems.append('基线 INP 不见了: %s' % rec['inp'])
        elif C.sha256_file(p) != rec['inp_sha256']:
            problems.append('基线 INP %s 在认定之后改过：这不是当初跑通的那份模型，重新认定基线' % rec['inp'])
        else:
            try:
                folder = os.path.dirname(p)
                verified = C.V.receipt(folder, bj, rec['inp_sha256'])
                if (verified['policy'] != C.project_policy(os.path.dirname(rpath)) or
                        verified['verdict'] not in C.V.PASS or
                        C.sha256_file(os.path.join(folder, bj + '.verify.json')) != rec.get('verify_sha256')):
                    raise ValueError('核查结论或版本变化，请复核后重新登记')
            except (ValueError, OSError, TypeError, KeyError) as exc:
                problems.append('基线 %s：%s' % (bj, exc))
    if problems:
        P('⛔ 成熟基线检查未通过：', *['  - ' + x for x in problems])
        return 3

    mode = (a.mode or recipe.get('mode') or 'pre').lower()
    if mode not in ('pre', 'wave'):
        raise SystemExit('mode 只能是 pre（整链预生成、一次审批、按模型串行跑）或 wave（逐波生成—审批—运行）')
    if mode == 'pre':
        need = [s.get('key') for s in stages if s.get('needs_upstream')]
        if need:
            P('⛔ 这几个阶段声明了 needs_upstream，只能在 wave 模式下跑: %s' % ', '.join(need),
              '（pre 模式要求下游 INP 只用到上游作业名，不需要上游的数值结果）')
            return 3

    bid = sanitize(a.id or recipe.get('name') or 'batch', 'batch')
    # 每个变体一个目录，同一变体的各阶段共用目录，便于按名解析上游。
    wd = recipe.get('workdir') or 'batch/%s' % bid
    wd = wd.replace('{batch}', bid)
    workdir = wd if os.path.isabs(wd) else os.path.join(os.path.dirname(rpath), wd)
    workdir = os.path.abspath(workdir)
    if not C.inside(root, workdir):
        raise SystemExit('工作目录必须在工作区内: %s' % workdir)

    variants = load_variants(recipe, a.params, a.grid)
    scripts_dir = os.path.dirname(rpath)

    plan_stages = []
    for i, s in enumerate(stages):
        key = sanitize(s.get('key') or 'stage%d' % (i + 1), 'stage%d' % (i + 1))
        scr = s.get('script')
        if not scr:
            raise SystemExit('stage %s 没有 script' % key)
        sp = scr if os.path.isabs(scr) else os.path.join(scripts_dir, scr)
        sp = os.path.abspath(sp)
        if not os.path.isfile(sp):
            raise SystemExit('stage %s 的脚本不存在: %s' % (key, sp))
        interp = (s.get('interpreter') or 'py').lower()
        if interp not in ('py', 'cae'):
            raise SystemExit('stage %s 的 interpreter 只能是 py 或 cae' % key)
        if interp == 'py':
            with open(sp, encoding='utf-8', errors='replace') as f:
                src = f.read()
            if 'ABQ_PARAMS' not in src:
                P('⛔ 脚本 %s 没有读取 ABQ_PARAMS，批量没法把参数传进去。加上（Python 3）:' % os.path.basename(sp),
                  "    import os, json",
                  "    PARAMS = json.loads(os.environ.get('ABQ_PARAMS', '{}'))",
                  "    JOB = str(PARAMS.get('JOB', '%s'))          # 作业名由批量给出" % (s.get('baseline_job') or 'job'),
                  "    UP  = str(PARAMS.get('ABQ_UPSTREAM_JOB', '%s'))  # 下游用来替换 library= / file=" % (s.get('baseline_job') or 'job'))
                return 3
        stage_cpus = C.resource_int(s.get('cpus', 0), key + ' 核数', limits['max_cpus_per_job'], minimum=0)
        plan_stages.append({
            'key': key, 'script': C.rel(root, sp), 'interpreter': interp,
            'baseline_job': s.get('baseline_job'),
            'job_tpl': s.get('job') or '{baseline_job}__{tag}',
            'inp_tpl': s.get('inp') or '{job}.inp',
            # needs_upstream 只表示“生成/批准这一阶段前必须等上游跑完”（例如要读上游的数值结果）。
            # 仅仅按名字引用上游（*Import library= / *Temperature file=）不需要它：
            # 作业名在计划阶段就定了，可以提前生成，运行时按模型串行即可。
            'needs_upstream': bool(s.get('needs_upstream')),
            'has_upstream': i > 0,
            'cpus': stage_cpus,
            'precision': C.precision_mode(s['precision']) if 'precision' in s else None,
            'notes': s.get('note') or '',
        })

    C.stage_keys(plan_stages, mode)
    # 变体 × 阶段 -> 作业名与 INP 路径（这一层是静态的，写进 plan.json）
    variants_out, seen, used_dirs = [], set(), set()
    for v in variants:
        # 每个变体一个文件夹，按参数命名（T_HOT=60_T_COLD=20），里面的 INP/结果自成一套
        folder = variant_folder(v)
        base_folder, k = folder, 2
        while folder.lower() in used_dirs:
            folder = '%s_%d' % (base_folder, k)
            k += 1
        used_dirs.add(folder.lower())
        vdir = os.path.join(workdir, folder)
        jobs = {}
        for i, s in enumerate(plan_stages):
            job = s['job_tpl'].format(tag=v['tag'], baseline_job=s['baseline_job'],
                                      baseline_job_short=s['baseline_job'],
                                      stage=s['key'], index=i + 1)
            job = sanitize(job, '%s__%s' % (s['baseline_job'], v['tag']))
            if job.lower() in seen:
                raise SystemExit('作业名重复: %s（检查 stage 的 job 模板）' % job)
            seen.add(job.lower())
            jobs[s['key']] = {'job': job, 'inp': os.path.join(vdir, '%s.inp' % job)}
        variants_out.append({'tag': v['tag'], 'params': v['params'],
                             'dir': C.rel(root, vdir), 'jobs': jobs})

    plan = {
        'version': 1, 'id': bid, 'created': C.now(), 'mode': mode,
        'recipe': {'path': C.rel(root, rpath), 'sha256': C.sha256_file(rpath), 'dir': C.rel(root, scripts_dir)},
        'workdir': C.rel(root, workdir),
        'baseline': {'jobs': base_jobs, 'recorded': C.now()},
        'stages': plan_stages,
        'variants': variants_out,
        'defaults': {'jobs': C.resource_int(a.jobs if a.jobs is not None else recipe.get('jobs', 1), '并发链数', limits['max_parallel_jobs']),
                     'cpus': C.resource_int(a.cpus if a.cpus is not None else recipe.get('cpus', 1), '全局核数', limits['max_cpus_per_job']),
                     'precision': C.precision_mode(recipe.get('precision', 'default')),
                     'on_fail': recipe.get('on_fail') or 'continue',
                     'timeout': int(recipe.get('timeout') or 7200)},
    }
    plan['verification_policy'] = C.project_policy(workdir)
    if plan['verification_policy'] != C.project_policy(scripts_dir):
        raise C.StageError('配方与批次工作目录须使用同一工程核查声明。')
    P(C.V.physical_label(plan['verification_policy']))
    for v in variants_out:
        for info in v['jobs'].values():
            try:
                C.V.required(plan['verification_policy'], info['job'])
            except ValueError as exc:
                raise C.StageError(str(exc)) from exc
    S.configure(root, scripts_dir, recipe, plan)
    with C.batch_lock(root, bid):
        if os.path.exists(C.plan_path(root, bid)) or os.path.exists(C.state_path(root, bid)):
            if not a.force:
                raise SystemExit('批次 %s 已存在，换一个 --id。' % bid)
            previous = C.load_state(root, bid)
            if previous['jobs'] or previous.get('history') or previous.get('run'):
                raise SystemExit('已有作业记录，不能覆盖原计划。请使用新批次和独立工作目录。')
        os.makedirs(workdir, exist_ok=True)
        C.save_plan(root, plan)
        C.save_state(root, {'version': 1, 'id': bid, 'created': C.now(), 'stage_cursor': 0,
                            'jobs': {}, 'waves': {}, 'run': {}, 'abort': False})
    P('批次 %s：%d 个变体 × %d 个阶段 = %d 个作业，模式 %s' % (
        bid, len(variants_out), len(plan_stages), len(variants_out) * len(plan_stages), mode))
    P('工作目录: %s' % C.rel(root, workdir))
    show_settings(C.dispatch_settings(plan, {}))
    for s in plan_stages:
        P('  阶段 %-8s 脚本 %-32s 基线作业 %-16s %s%s' % (
            s['key'], os.path.basename(s['script']), s['baseline_job'],
            '等上游结果' if s['needs_upstream'] else ('按名引用上游' if s['has_upstream'] else ''),
            (' · %d 核' % s['cpus']) if s['cpus'] else ''))
    P('')
    P('  %-14s %-24s %s' % ('tag', '文件夹', ' / '.join(s['key'] for s in plan_stages)))
    for v in variants_out[:12]:
        P('  %-14s %-24s %s' % (v['tag'], os.path.basename(v['dir']),
                                ' / '.join(v['jobs'][s['key']]['job'] for s in plan_stages)))
    if len(variants_out) > 12:
        P('  … 另有 %d 个变体' % (len(variants_out) - 12))
    P('')
    P('下一步: abq-batch build %s%s' % (bid, '' if mode == 'wave' else ' --all'))
    return 0


# ================================================================ build
REF_RE = re.compile(r'(?im)^[ \t]*\*(?:Instance|Import)\s*,[^\n]*?\blibrary\s*=\s*([^,\s]+)')
TEMPFILE_RE = re.compile(r'(?im)^[ \t]*\*Temperature\s*,[^\n]*?\bfile\s*=\s*([^,\s]+)')
RESTART_RE = re.compile(r'(?im)^\*Restart\s*,\s*read')


def scan_refs(path):
    with open(path, encoding='utf-8-sig', errors='replace') as f:
        txt = re.sub(r',[ \t]*\n[ \t]*(?![ \t*])', ',', f.read())
    refs = []
    for m in REF_RE.finditer(txt):
        refs.append(('library', m.group(1).strip()))
    for m in TEMPFILE_RE.finditer(txt):
        refs.append(('file', m.group(1).strip()))
    return refs, bool(RESTART_RE.search(txt))


def inp_stats(root, inp):
    """节点/单元数与体检结果（复用预览面板的解析器，和 abq check 同一套规则）。"""
    sys.path.insert(0, os.path.join(C.TOOLS, 'preview'))
    import inp_model
    m = inp_model.Model(inp)
    v = m.view(geom=False)
    st = v['stats']
    checks = m.checks()
    return {'nodes': st['nodes'], 'elements': st['elements'],
            'types': st.get('types') or {},
            'checks': [dict(c) for c in checks],
            'errors': sum(1 for c in checks if c['level'] == 'error'),
            'warns': sum(1 for c in checks if c['level'] == 'warn')}


def run_generator(root, plan, stage, variant, job, timeout, log_path, sources=None):
    """跑一个阶段的建模脚本，产出 <job>.inp（在变体自己的文件夹里）。-> (ok, note)"""
    vdir = C.absp(root, variant['dir'])
    os.makedirs(vdir, exist_ok=True)
    script = C.absp(root, stage['script'])
    base_dir = os.path.dirname(script)
    ups = upstream_of(plan, variant, stage['key'])
    params = dict(variant['params'])
    if sources:
        params['ABQ_SOURCES'] = {role: dict(src, files={C.absp(root, p): sha for p, sha in src['files'].items()})
                                 for role, src in sources.items()}
    params.update({'JOB': job, 'ABQ_TAG': variant['tag'], 'ABQ_STAGE': stage['key'],
                   'ABQ_REVISION': variant['jobs'][stage['key']].get('revision', 1),
                   'ABQ_BATCH': plan['id'], 'ABQ_MODE': plan['mode'],
                   'ABQ_BASE_DIR': base_dir, 'ABQ_VARIANT_DIR': vdir,
                   'ABQ_UPSTREAM_JOB': ups['job'] if ups else stage['baseline_job'],
                   'ABQ_UPSTREAM_INP': '', 'ABQ_UPSTREAM_ODB': ''})
    if ups:
        params['ABQ_UPSTREAM_INP'] = ups['inp']
        params['ABQ_UPSTREAM_ODB'] = os.path.splitext(ups['inp'])[0] + '.odb'
    env = dict(os.environ)
    env.update({'PYTHONUTF8': '1', 'ABQ_PARAMS': json.dumps(params, ensure_ascii=False),
                'ABQ_BASE_DIR': base_dir, 'ABQ_BATCH': plan['id'],
                'ABQ_TAG': variant['tag'], 'ABQ_STAGE': stage['key'],
                'ABQ_UPSTREAM_JOB': params['ABQ_UPSTREAM_JOB']})
    C.write_json(os.path.join(C.batch_dir(root, plan['id']), 'logs', job + '.params.json'), params)
    if stage['interpreter'] == 'cae':
        # abq script 的 cwd 固定为脚本所在目录；为了让 INP 落在批次目录、并能读到上游
        # 结果文件，把脚本复制进批次目录再跑（脚本里请用 ABQ_BASE_DIR 找基线资料）。
        dst = os.path.join(vdir, '_gen__%s.py' % sanitize(job, 'gen'))
        with open(script, encoding='utf-8', errors='replace') as fi, open(dst, 'w', encoding='utf-8') as fo:
            fo.write(fi.read())
        argv = [C.PYTHON, ABQ_PY, 'script', dst, '--timeout', str(timeout)]
    else:
        argv = [C.PYTHON, script]
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    inp = os.path.join(vdir, job + '.inp')
    # 依赖变更后，成功退出但没有重新写入的脚本不能把旧 INP 绑定到新数据。
    old_input = os.stat(inp) if os.path.isfile(inp) else None
    t0 = time.time()
    with open(log_path, 'wb') as lf:
        p = subprocess.Popen(argv, cwd=vdir, stdout=lf, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL, env=env)
        try:
            rc = p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            p.kill()
            return False, '建模脚本超时（%d 秒）' % timeout
    sec = time.time() - t0
    if rc != 0:
        tail = open(log_path, encoding='utf-8', errors='replace').read().strip().splitlines()[-6:]
        return False, '脚本退出码 %d（%.0f 秒）：%s' % (rc, sec, ' | '.join(tail)[:400])
    if not os.path.isfile(inp) or not os.path.getsize(inp):
        return False, '脚本跑完了但没有生成非空 %s.inp（脚本里是否用 PARAMS["JOB"] 当作业名？）' % job
    if old_input:
        current = os.stat(inp)
        if (old_input.st_ino, old_input.st_mtime_ns) == (current.st_ino, current.st_mtime_ns):
            return False, '脚本未更新既有输入，不能确认其对应本次数据。'
    return True, '%.0f 秒' % sec


def upstream_of(plan, variant, stage_key):
    """本变体在该阶段之前最近的一个上游作业（没有则 None）。"""
    keys = [s['key'] for s in plan['stages']]
    i = keys.index(stage_key)
    for prior in reversed(keys[:i]):
        j = variant['jobs'].get(prior)
        if j:
            return {'stage': prior, 'job': j['job'], 'inp': j['inp']}
    return None


def selected_variants(plan, tag):
    if tag is None:
        return plan['variants']
    found = [v for v in plan['variants'] if v['tag'] == tag]
    if len(found) != 1:
        raise C.StageError('未找到唯一工况：%s' % tag)
    return found


def cmd_retry(a):
    """仅准备版本，不运行生成器，不继承审批，不改写源计划或旧输入。"""
    root = C.workspace_root(os.getcwd())
    plan, st = C.load_batch(root, a.id)
    scope, _ = C.stage_scope(plan, st)
    variant, = selected_variants(plan, a.tag)
    failed = [k for k in scope if (C.get_job(st, a.tag, k) or {}).get('state') == 'failed']
    if len(failed) != 1 or not a.reason.strip():
        raise C.StageError('仅可为当前范围内唯一的已失败作业登记重算，须说明原因。')
    stage = failed[0]
    old = C.get_job(st, a.tag, stage)
    info = variant['jobs'][stage]
    if (old.get('failure_source') not in ('solver', 'simulation') or old.get('job') != info['job']
            or os.path.exists(os.path.splitext(info['inp'])[0] + '.lck')
            or not old.get('finished_at') or old.get('rc') is None):
        raise C.StageError('缺少可靠的失败终态或仍有作业锁，请人工核实。')
    if not os.path.isfile(info['inp']) or C.sha256_file(info['inp']) != old.get('inp_sha256'):
        raise C.StageError('原失败输入缺失或已更改，无法确认重算来源。')
    if not old.get('simulated') and solver_outcome(
            _abq(), os.path.dirname(info['inp']), info['job'], old['inp_sha256']) != 'failed':
        raise C.StageError('作业终态或来源已变化，请先核实原始结果。')
    keys = [s['key'] for s in plan['stages']]
    for key in keys[:keys.index(stage)]:
        upstream = C.get_job(st, a.tag, key) or {}
        if not C.passed(upstream):
            raise C.StageError('上游 %s 未核查通过，不能登记重算。' % key)
    # pre 的后继输入可能写有旧作业名，必须一同换名重建，不能沿用旧批准。
    used = {j['job'].lower() for v in plan['variants'] for j in v['jobs'].values()}
    used.update(j['job'].lower() for j in st.get('history', []))
    directory = C.absp(root, variant['dir'])
    files = [f.lower() for f in os.listdir(directory)]
    for key in keys[keys.index(stage):]:
        prev = C.get_job(st, a.tag, key) or {}
        original = variant['jobs'][key]
        if key != stage:
            if C.protected(prev) or C.existing_run(original, root, a.id):
                raise C.StageError('下游 %s 有运行记录，不能自动替换。' % key)
            if key not in scope and not prev and not os.path.exists(original['inp']):
                continue
        rev = prev.get('revision', 1) + 1
        base = prev.get('original_job', original['job'])
        suffix = '__r%d' % rev
        job = base[:60-len(suffix)] + suffix
        policy = plan.get('verification_policy')
        if policy:
            try:
                before, after = C.V.required(policy, base), C.V.required(policy, job)
            except ValueError as exc:
                raise C.StageError(str(exc)) from exc
            if any(after.get(name) != criterion for name, criterion in before.items()):
                raise C.StageError('重算名未保留原必查判据，请核对名称长度与规则范围。')
        inp = os.path.join(directory, job + '.inp')
        if (job.lower() in used or any(f.startswith(job.lower()+'.') for f in files)
                or C.review_of(root, C.rel(root, inp))[0] or C.existing_run({'inp': inp}, root, a.id)):
            raise C.StageError('重算名 %s 已有记录，停止以免覆盖。' % job)
        used.add(job.lower())
        st['jobs'][C.job_key(a.tag, key)] = {
            'tag': a.tag, 'stage': key, 'job': job, 'inp': C.rel(root, inp), 'state': 'pending',
            'revision': rev, 'original_job': base, 'previous_job': original['job'],
            'retry_reason': a.reason.strip(), 'requested_at': C.now()}
    st.setdefault('history', []).append(dict(old, job=info['job'], tag=a.tag, stage=stage,
                                            revision=old.get('revision', 1), inp=C.rel(root, info['inp'])))
    st['waves'] = {n: wave for n, wave in st['waves'].items() if int(n) < st['stage_cursor']}
    C.save_state(root, st)
    P('已保留 %s，登记 %s。尚未提交。' % (info['job'], C.get_job(st, a.tag, stage)['job']))
    P('下一步：abq-batch build %s --tag %s，检查并重新审批后 run。' % (a.id, a.tag))
    return 0


def cmd_build(a):
    root = C.workspace_root(os.getcwd())
    plan, st = C.load_batch(root, a.id)
    todo, _ = C.stage_scope(plan, st, a.stage, a.all)
    workdir = C.absp(root, plan['workdir'])
    os.makedirs(workdir, exist_ok=True)
    stage_by_key = dict((s['key'], s) for s in plan['stages'])
    base_jobs = set(plan['baseline']['jobs'])
    total, ok_n, fail_n = 0, 0, 0
    audit = S.Audit(root, plan, st)
    for key in todo:
        stage = stage_by_key[key]
        P('—— 阶段 %s（脚本 %s）——' % (key, os.path.basename(stage['script'])))
        k = [s['key'] for s in plan['stages']].index(key)
        for variant in selected_variants(plan, a.tag):
            total += 1
            info = variant['jobs'][key]
            job, inp = info['job'], info['inp']
            prev = C.get_job(st, variant['tag'], key) or {}
            try:
                sources = audit.resolve(variant, key)
                if prev.get('inp_sha256') and (prev.get('sources') or {}) != sources:
                    if C.protected(prev) or not a.force:
                        raise C.StageError('来源变化，保留原记录；复核后仅未尝试项可用 build --force 重建。')
            except C.StageError as exc:
                P('  %s 依赖待复核：%s' % (job, exc))
                fail_n += 1
                continue
            if C.protected(prev):
                P('  %s 已有记录 %s，保留原输入，跳过。' % (job, prev.get('state')))
                if C.passed(prev) and not a.force:
                    ok_n += 1
                else:
                    fail_n += 1
                continue
            blocked = C.blocked_predecessor(plan, st, variant['tag'], key)
            if blocked:
                P('  %s 上游 %s 尚未通过，保留当前输入。' % (job, blocked))
                fail_n += 1
                continue
            conflict = C.existing_run(info, root, a.id)
            if conflict and not a.dry_run:
                C.set_job(st, variant['tag'], key, state='dispatch_blocked', job=job, note=conflict, blocked_at=C.now())
                C.save_state(root, st)
            if conflict or (os.path.exists(inp) and (not prev or prev.get('state') == 'pending')):
                P('  %s: %s' % (job, conflict or '已有未登记输入，拒绝覆盖。'))
                fail_n += 1
                continue
            if (not a.force and not prev.get('ref_bad') and not prev.get('errors') and prev.get('state') in ('built', 'approved')
                    and os.path.isfile(inp) and prev.get('inp_sha256') == C.sha256_file(inp)):
                P('  %-16s %-28s 已建好，跳过' % (variant['tag'], job))
                ok_n += 1
                continue
            if a.dry_run:
                P('  %-16s %-28s 将生成 %s' % (variant['tag'], job, C.rel(root, inp)))
                ok_n += 1
                continue
            log = os.path.join(C.batch_dir(root, a.id), 'logs', job + '.build.log')
            P('  %-16s %-28s 生成中…' % (variant['tag'], job))
            st['waves'].pop(str(st['stage_cursor']), None)
            C.set_job(st, variant['tag'], key, job=job, inp=C.rel(root, inp),
                      state='building', build_log=C.rel(root, log), built_at=C.now())
            C.save_state(root, st)
            good, note = run_generator(root, plan, stage, variant, job, a.timeout, log, sources)
            if good and sources:
                try:
                    if audit.resolve(variant, key) != sources:
                        raise C.StageError('脚本运行期间数据来源改变，请复核。')
                except C.StageError as exc:
                    good, note = False, str(exc)
            if not good:
                C.set_job(st, variant['tag'], key, state='build_failed', note=note)
                C.save_state(root, st)
                P('  %-16s %-28s ✗ %s' % (variant['tag'], job, note))
                fail_n += 1
                continue
            try:
                stats = inp_stats(root, inp)
            except Exception as e:
                C.set_job(st, variant['tag'], key, state='build_failed', note='INP 解析失败: %s' % e)
                C.save_state(root, st)
                P('  %-16s %-28s ✗ INP 解析失败: %s' % (variant['tag'], job, e))
                fail_n += 1
                continue
            refs, restart = scan_refs(inp)
            allowed = set()
            for other in plan['stages'][:k]:
                oi = variant['jobs'].get(other['key'])
                if oi:
                    allowed.add(oi['job'])
            ref_note, ref_bad = [], S.reference_errors(sources, refs)
            for kind, name in refs:
                if name in allowed:
                    ref_note.append('%s=%s' % (kind, name))
                elif name in base_jobs:
                    ref_bad.append('引用的是基线作业 %s（*%s）：下游脚本须按用途使用正确的本工况来源，'
                                   '否则所有变体都在读基线结果' % (name, 'Instance' if kind == 'library' else 'Temperature'))
                else:
                    ref_bad.append('引用了未知作业 %s（*%s）：本变体的上游是 %s' % (
                        name, 'Instance' if kind == 'library' else 'Temperature',
                        ', '.join(sorted(allowed)) or '（无）'))
            if restart:
                ref_note.append('含 *Restart, read（上游作业名由命令行 oldjob= 指定，批量不自动处理，需自行确认）')
            sha = C.sha256_file(inp)
            C.set_job(st, variant['tag'], key, state='built', inp_sha256=sha,
                      generator_sha256=C.sha256_file(C.absp(root, stage['script'])),
                      nodes=stats['nodes'], elements=stats['elements'],
                      checks=stats['checks'], errors=stats['errors'], warns=stats['warns'],
                      refs=refs, ref_note=ref_note, ref_bad=ref_bad, restart=restart, sources=sources,
                      built_at=C.now(), note='')
            C.save_state(root, st)
            if ref_bad or stats['errors']:
                fail_n += 1
                P('  %-16s %-28s ✗ 体检 %d 错 %d 警；输入或引用检查不通过:' % (
                    variant['tag'], job, stats['errors'], stats['warns']))
                for b in ref_bad + [c['msg'] for c in stats['checks'] if c['level'] == 'error']:
                    P('      - ' + b)
                continue
            ok_n += 1
            P('  %-16s %-28s ✓ %d 节点 %d 单元，体检 %d 错 %d 警%s' % (
                variant['tag'], job, stats['nodes'], stats['elements'], stats['errors'], stats['warns'],
                ('；引用 ' + ', '.join(ref_note)) if ref_note else ''))
            for c in stats['checks']:
                if c.get('incomplete'):
                    P('      [需补查] ' + str(c['msg'])[:200])
    P('')
    P('检查 %d 个，可用或已通过 %d，未就绪或受保护 %d。' % (total, ok_n, fail_n))
    if fail_n:
        P('请用 abq-batch status %s 区分生成错误、受保护作业和求解失败。' % a.id)
        return 1
    P('下一步: abq-batch approve %s   （打开审批页，等用户批准）' % a.id)
    return 0


# ================================================================ approve
def cmd_approve(a):
    root = C.workspace_root(os.getcwd())
    plan, st = C.load_batch(root, a.id)
    scope, _ = C.stage_scope(plan, st)
    if not any(not C.protected(C.get_job(st, v['tag'], k) or {})
               and not C.blocked_predecessor(plan, st, v['tag'], k)
               for v in plan['variants'] for k in scope):
        P('当前没有可审批的输入。请用 status 核对已有作业。')
        return 1
    port = a.port or free_port(BATCH_PORT)
    url = 'http://127.0.0.1:%d/?id=%s' % (port, a.id)
    log = os.path.join(C.batch_dir(root, a.id), 'server.log')
    os.makedirs(os.path.dirname(log), exist_ok=True)

    def up():
        try:
            return bool(http_json('http://127.0.0.1:%d/api/health' % port, timeout=2).get('ok'))
        except Exception:
            return False

    srv = None
    if port_alive(port) and up():
        P('审批服务已经开着: %s' % url)
    else:
        env = dict(os.environ)
        env['PYTHONUTF8'] = '1'
        flags = 0
        if a.detach and os.name == 'nt':
            flags = 0x00000008 | 0x00000200        # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        with open(log, 'ab') as lf:
            srv = subprocess.Popen([C.PYTHON, SERVER, '--root', root, '--id', a.id, '--port', str(port)],
                                   cwd=root, stdout=lf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                   env=env, creationflags=flags)
        t0 = time.time()
        while time.time() - t0 < 20:
            if up():
                break
            time.sleep(0.3)
        else:
            P('审批服务没有起来，看日志: %s' % C.rel(root, log))
            return 1
        P('批量审批页: %s' % url)
        P('页面里会列出这一波每个 INP 的参数、体检结果和上游引用；点「批准」后结论写进 .abq/review.json。')

    if a.detach:
        P('（服务已脱离本进程在后台运行。用户批准后运行: abq-batch run %s）' % a.id)
        return 0

    # 默认：服务跟着这个命令活着，等审批结论；被 Ctrl-C 打断时服务一起停
    minutes = a.wait if a.wait else 120
    P('等待审批结论（最多 %d 分钟，Ctrl-C 可退出）…' % minutes)
    t0 = time.time()
    try:
        while time.time() - t0 < minutes * 60:
            try:
                d = http_json('http://127.0.0.1:%d/api/state?id=%s&wait=1' % (port, a.id), timeout=minutes * 60)
            except Exception:
                time.sleep(1)
                continue
            wave = d.get('wave') or {}
            if wave.get('decision') == 'approved':
                P('已批准（%s，%s 个 INP）。下一步: abq-batch run %s'
                  % (wave.get('decidedAt'), len(d.get('rows') or []), a.id))
                return 0
            if wave.get('decision') == 'rejected':
                P('已退回（%s）。意见单: %s' % (wave.get('decidedAt'), wave.get('note') or '见 .abq/review/*.md'))
                return 4
            time.sleep(1)
        P('等待超时，仍未审批。页面还开着: %s' % url)
        return 5
    finally:
        if srv is not None:
            srv.terminate()
            try:
                srv.wait(timeout=5)
            except subprocess.TimeoutExpired:
                srv.kill()


# ================================================================ run
def queue_entries(plan, st, variants, scope):
    """单一候选清单供审批预检、派发共用。pre 只继续已成功前缀后的未尝试部分。"""
    entries = []
    stages = {s['key']: s for s in plan['stages']}
    for v in variants:
        pending = []
        for key in scope:
            j = C.get_job(st, v['tag'], key) or {}
            if C.passed(j) and not pending:
                continue
            if C.protected(j):
                # 上游失败、结果待核实或不连续的历史链均先隔离。
                pending = []
                break
            pending.append(stages[key])
        if pending:
            entries.append((v, pending))
    return entries


def outstanding(st, variants, scope):
    return [(v['tag'], k) for v in variants for k in scope
            if not C.passed(C.get_job(st, v['tag'], k) or {})]


def solver_outcome(abq, vdir, job, expected_sha):
    """单作业包装程序也会在启动失败时写 runinfo；不能仅凭退出码或日志报错认定求解失败。"""
    base = os.path.join(vdir, job)
    if os.path.exists(base + '.lck'):
        return 'unconfirmed'
    log = abq.diag.read_text(base + '.abqlog')
    if re.search(r'\.lck\b|lock file', log, re.I):
        return 'dispatch_blocked'
    info = abq.read_runinfo(vdir, job)
    if info.get('job') != job or not expected_sha or info.get('inpSha256') != expected_sha:
        return 'unconfirmed'
    result = abq.diag.diagnose(vdir, job)
    if result['running']:
        return 'unconfirmed'
    if result['state'] == 'completed':
        return 'completed' if info.get('solver_exit') == 0 and not info.get('timed_out') else 'unconfirmed'
    if result['state'] == 'failed' and result['sta']['notCompleted'] and not result['sta']['completed']:
        return 'failed'
    return 'unconfirmed'


def matching_execution(info, job, sha, request):
    """回执必须归属本输入；同时检查实际命令中的精度、核数及自动降核说明。"""
    if info.get('job') != job or info.get('inpSha256') != sha:
        return None
    receipt = info.get('execution')
    if not isinstance(receipt, dict):
        return None
    cpus, mode = request['cpus'], request['precision']
    sent = receipt.get('cpus')
    if (receipt.get('requested_cpus') != cpus or receipt.get('precision') != mode
            or type(sent) is not int or sent not in (1, cpus)
            or (sent != cpus and not receipt.get('cpu_note'))):
        return None
    args = receipt.get('solver_args')
    if not isinstance(args, list) or not all(isinstance(arg, str) for arg in args):
        return None
    expected = ['job=' + job, 'cpus=%d' % sent]
    if mode != 'default':
        expected.append('double=both' if mode == 'double' else 'double=off')
    actual = [arg for arg in args if arg.startswith(('job=', 'cpus=', 'double='))]
    return receipt if sorted(actual) == sorted(expected) else None


class Runner:
    def __init__(self, root, plan, st, a):
        self.root, self.plan, self.st, self.a = root, plan, st, a
        self.lock = threading.Lock()
        self.active_wrappers = 0
        self.stop = threading.Event()
        self.abort_file = C.abort_path(root, plan['id'])
        self.abq = _abq()

    def save(self):
        with self.lock:
            C.save_state(self.root, self.st)

    # ---- 单个作业
    def one_job(self, variant, stage, info):
        root, plan, st = self.root, self.plan, self.st
        tag, key, job, inp = variant['tag'], stage['key'], info['job'], info['inp']
        vdir = C.absp(root, variant['dir'])                  # 这个变体自己的文件夹
        rel_inp = C.rel(root, inp)
        j = C.get_job(st, tag, key) or {}
        if C.protected(j):
            return 'dispatch_blocked'
        if self.stop.is_set() or os.path.exists(self.abort_file):
            return 'not_dispatched'

        # 内存闸：并发时不能把机器挤垮（这一条比 abq.py 的单作业下限更保守）
        if not self.a.fake:
            need = 3.0 + 1.0
            t0 = time.time()
            while True:
                free = self.abq.commit_headroom_gb()
                if free is None or free >= need or time.time() - t0 > 180:
                    break
                P('  ⏸ 可用内存 %s GB，等待后再启动 %s…' % (self.abq.fnum(free, 3), job))
                if self.stop.wait(2) or os.path.exists(self.abort_file):
                    return 'not_dispatched'

        if self.stop.is_set() or os.path.exists(self.abort_file):
            return 'not_dispatched'
        conflict = C.existing_run(info, root, plan['id'])
        if conflict:
            self._mark(tag, key, 'dispatch_blocked', note=conflict, blocked_at=C.now())
            P('  %s: %s' % (job, conflict))
            return 'dispatch_blocked'
        if not os.path.isfile(inp) or C.sha256_file(inp) != j.get('inp_sha256'):
            self._mark(tag, key, 'gate_blocked', note='输入缺失或与生成时不符，需重新检查并送审')
            return 'gate_blocked'
        try:
            C.check_limits(self.a.settings, C.limits(root), [key])
        except C.StageError as exc:
            self._mark(tag, key, 'gate_blocked', note=str(exc))
            return 'gate_blocked'
        if 'verification_policy' in plan and plan['verification_policy'] != C.project_policy(vdir):
            self._mark(tag, key, 'gate_blocked', note='工程核查声明变化，不能沿用原计划')
            return 'gate_blocked'
        if self.a.fake:
            issue = S.Audit(root, plan, st).issue(variant, key)
            if issue:
                self._mark(tag, key, 'gate_blocked', note=issue)
                return 'gate_blocked'
        else:
            ent, current = C.review_of(root, rel_inp)
            allowed, lines = self.abq.gate_check(inp)
            if not (ent and current and ent.get('status') == 'approved' and allowed and
                    ent.get('source_binding') == S.binding(plan, variant, key, j.get('sources'))):
                self._mark(tag, key, 'gate_blocked', note='批准失效：' + '；'.join(lines)[:500])
                return 'gate_blocked'
        log = os.path.join(C.batch_dir(root, plan['id']), 'logs', job + '.run.log')
        os.makedirs(os.path.dirname(log), exist_ok=True)
        request = self.a.settings['stages'][key]
        cpus, precision = request['cpus'], request['precision']
        if self.stop.is_set() or os.path.exists(self.abort_file):
            return 'not_dispatched'
        if self.a.fake:
            argv = [C.PYTHON, os.path.abspath(self.a.fake), job, str(self.a.fake_delay), tag]
        else:
            argv = [C.PYTHON, ABQ_PY, 'run', job, '--cpus', str(cpus),
                    '--timeout', str(self.a.timeout)]
            if precision != 'default':
                argv.append('--' + precision)
        self._mark(tag, key, 'running', started_at=C.now(), run_log=C.rel(root, log),
                   rc=None, cpus=cpus, simulated=bool(self.a.fake), revision=j.get('revision', 1),
                   resource_request=dict(request, jobs=self.a.jobs, jobs_source=self.a.settings['jobs_source']),
                   execution=None,
                   approval=None if self.a.fake else {'sha256': ent['sha256'], 'decidedAt': ent.get('decidedAt'),
                                                       'source_binding': ent.get('source_binding')})
        self.save()
        P('  ▶ %s（%s）开始' % (job, tag))
        t0 = time.time()
        with open(log, 'xb') as lf:
            p = subprocess.Popen(argv, cwd=vdir, stdout=lf, stderr=subprocess.STDOUT,
                                 stdin=subprocess.DEVNULL, env=dict(os.environ, PYTHONUTF8='1'))
            # 计量本队列存活的包装进程，不将它解释为求解器线程数或硬件利用率。
            with self.lock:
                self.active_wrappers += 1
                run = st['run']
                run['peak_wrappers'] = max(run['peak_wrappers'], self.active_wrappers)
            try:
                rc = p.wait(timeout=self.a.timeout + RUN_MARGIN)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
                rc = -9
            finally:
                with self.lock:
                    self.active_wrappers -= 1
        sec = time.time() - t0
        ver = C.read_json(os.path.join(vdir, job + '.verify.json'), None) or {}
        summary = C.read_json(os.path.join(vdir, job + '.summary.json'), None) or {}
        verdict = (ver.get('verdict') or '') if ver.get('job') == job else ''
        # 包装程序退出码、求解终态与核查结论不能混用。
        execution = None
        run_id = None
        if rc == 3:
            state = 'gate_blocked'
        elif rc == -9 or os.path.exists(os.path.join(vdir, job + '.lck')):
            state = 'unconfirmed'
        elif self.a.fake:
            state = 'completed' if rc == 0 else 'failed'
        else:
            state = solver_outcome(self.abq, vdir, job, j['inp_sha256'])
            if state in ('completed', 'failed'):
                info = self.abq.read_runinfo(vdir, job)
                run_id = info.get('run_id')
                execution = matching_execution(info, job, j['inp_sha256'], request)
                if execution is None:
                    state = 'unconfirmed'
                    P('  %s：未取得匹配的执行参数回执，请核对。' % job)
        failure_source = ('simulation' if self.a.fake else 'solver') if state == 'failed' else None
        verification, issue = None, ''
        if state == 'completed' and not self.a.fake:
            try:
                verification = C.verification(variant['jobs'][key], j['inp_sha256'])
                verdict = verification['verdict']
                if rc != C.V.exit_code(verdict):
                    verification = None
                    raise ValueError('包装程序退出码与核查回执不符')
            except (OSError, ValueError, TypeError, KeyError) as exc:
                issue = str(exc)
                P('  %s 核查待复核：%s' % (job, issue))
        metrics = []
        if state == 'completed' and summary and summary.get('job', job) == job:
            try:
                metrics = self.abq.sweep_metrics(summary)[:5]
            except Exception:
                metrics = []
        self._mark(tag, key, state, finished_at=C.now(), sec=sec, rc=rc, verdict=verdict,
                   execution=execution, metrics=metrics, failure_source=failure_source,
                   run_id=run_id, run_verdict=verdict, verification=verification, verification_issue=issue,
                   note='' if state == 'completed' else '见 %s' % C.rel(root, log))
        self.save()
        P('  %s %s（%s）%s %s' % ('✔' if state == 'completed' else '✗', job, tag,
                                 ('%d 秒' % sec), ('核查 %s' % verdict) if verdict else ''))
        if state != 'completed' and rc != 3:
            tail = open(log, encoding='utf-8', errors='replace').read().strip().splitlines()[-8:]
            for l in tail:
                P('     ' + l[:200])
        return state

    def _mark(self, tag, key, state, **kw):
        with self.lock:
            C.set_job(self.st, tag, key, state=state, **kw)

    def one_entry(self, entry):
        variant, stages = entry
        for stage in stages:
            key, tag = stage['key'], variant['tag']
            try:
                result = self.one_job(variant, stage, variant['jobs'][key])
            except Exception as exc:
                # 启动或回执异常时不能推断求解失败，更不能直接覆盖旧文件重跑。
                self._mark(tag, key, 'unconfirmed', note='派发或核实异常：%s' % exc)
                self.stop.set()
                self.save()
                return
            if result != 'completed' or not C.passed(C.get_job(self.st, tag, key) or {}):
                if result == 'gate_blocked' or self.a.on_fail == 'stop':
                    self.stop.set()
                self.save()
                return


def show_settings(settings, keys=None, saved=None):
    def change(old, new):
        return '，覆盖原值 %s' % old if old is not None and old != new else ''

    P('资源请求：同时 %d 条链（来自%s%s）' % (settings['jobs'], settings['jobs_source'],
      change(saved['jobs'] if saved else None, settings['jobs'])))
    for key, row in settings['stages'].items():
        if keys is not None and key not in keys:
            continue
        old = saved['stages'][key] if saved else {}
        P('  %s：%d 核（%s%s），精度 %s（%s%s）' % (
            key, row['cpus'], row['cpus_source'], change(old.get('cpus'), row['cpus']),
            row['precision'], row['precision_source'], change(old.get('precision'), row['precision'])))


def cmd_run(a):
    root = C.workspace_root(os.getcwd())
    plan, st = C.load_batch(root, a.id, full=True)
    d = plan.get('defaults') or {}
    saved = C.dispatch_settings(plan, st)
    a.settings = C.dispatch_settings(plan, st, a.jobs, a.cpus, a.precision)
    limits = C.limits(root)
    C.check_limits(a.settings, limits, [])
    a.jobs = a.settings['jobs']
    a.on_fail = a.on_fail or d.get('on_fail') or 'continue'
    a.timeout = int(a.timeout or d.get('timeout') or 7200)

    todo_stage_keys, current_idx = C.stage_scope(plan, st, a.stage)
    keys = [s['key'] for s in plan['stages']]
    variants = selected_variants(plan, a.tag)
    audit = S.Audit(root, plan, st)
    entries, unapproved = [], []
    for v in variants:
        for key in todo_stage_keys:
            if C.passed(C.get_job(st, v['tag'], key) or {}):
                issue = audit.issue(v, key)
                if issue:
                    unapproved.append('%s/%s 依赖待复核：%s' % (v['tag'], key, issue))
    for v, stages in queue_entries(plan, st, variants, todo_stage_keys):
        # 先隔离整条有冲突的链，避免一边重跑上游一边保有旧下游结果。
        conflicts = []
        for stage in stages:
            key = stage['key']
            info = v['jobs'][key]
            conflict = C.existing_run(info, root, a.id)
            if conflict:
                conflicts.append((key, conflict))
        if conflicts:
            for key, note in conflicts:
                C.set_job(st, v['tag'], key, state='dispatch_blocked', note=note,
                          job=v['jobs'][key]['job'], blocked_at=C.now())
                P('  %s/%s：%s' % (v['tag'], key, note))
            C.save_state(root, st)
            continue
        entries.append((v, stages))
        for prior in keys[:keys.index(stages[0]['key'])]:
            upstream = C.get_job(st, v['tag'], prior) or {}
            if not C.passed(upstream) or bool(upstream.get('simulated')) != bool(a.fake):
                unapproved.append('%s/%s：上游未通过或模拟与真实来源不一致' % (v['tag'], prior))
        for stage in stages:
            key = stage['key']
            info = v['jobs'][key]
            j = C.get_job(st, v['tag'], key) or {}
            inp, job = info['inp'], info['job']
            if j.get('state') not in C.REVIEWABLE or not os.path.isfile(inp):
                unapproved.append('%s：未生成有效输入，请先 build' % job)
            elif j.get('errors') or any(c['level'] == 'error' for c in j.get('checks') or []):
                unapproved.append('%s：静态检查有错误，需修正后重新生成' % job)
            elif j.get('ref_bad') or j.get('inp_sha256') != C.sha256_file(inp):
                unapproved.append('%s：上游引用错误或输入改过，请重新检查并送审' % job)
            elif (issue := audit.issue(v, key)):
                unapproved.append('%s 依赖待复核：%s' % (job, issue))
            elif not a.fake:
                ent, current = C.review_of(root, C.rel(root, inp))
                gaps = [c['msg'] for c in j.get('checks') or [] if c.get('incomplete')]
                if gaps and (not ent or ent.get('review_gaps') != gaps or not str(ent.get('note') or '').strip()):
                    unapproved.append('%s：当前缺项需要工程师补查并重新审批' % job)
                if not (ent and current and ent.get('status') == 'approved' and
                        ent.get('source_binding') == S.binding(plan, v, key, j.get('sources')) and
                        (not j.get('sources') or j['state'] == 'approved')):
                    unapproved.append('%s：未审查、已退回或文件改过' % job)
    selected = {stage['key'] for _, stages in entries for stage in stages}
    if entries:
        show_settings(a.settings, selected, saved)
        C.check_limits(a.settings, limits, selected)
    if unapproved:
        P('⛔ 有 %d 项没有有效的人工批准或未通过预检，一个也不会启动:' % len(unapproved))
        for reason in unapproved[:20]:
            P('  - ' + reason)
        return 3

    if entries:
        # 全部候选先查，再派发。不得把显式精度选项静默应用于不支持的分析步。
        abq = _abq()
        for v, stages in entries:
            for stage in stages:
                key = stage['key']
                if (a.settings['stages'][key]['precision'] != 'default'
                        and not abq.is_explicit(v['jobs'][key]['inp'])):
                    raise C.StageError('%s/%s 未识别到显式动力步，不能指定单/双精度。请核实输入或分阶段设置。'
                                       % (v['tag'], key))
        runner = Runner(root, plan, st, a)
        if os.path.isfile(runner.abort_file):
            os.remove(runner.abort_file)
        st['run'] = {'active': True, 'pid': os.getpid(), 'startedAt': C.now(),
                     'jobs': a.jobs, 'jobs_source': a.settings['jobs_source'], 'peak_wrappers': 0, 'limits': limits,
                     'stages': {k: v for k, v in a.settings['stages'].items() if k in selected},
                     'on_fail': a.on_fail, 'simulated': bool(a.fake)}
        st.pop('abort', None)
        C.save_state(root, st)
        try:
            P('队列: %d 条链，同时最多 %d 个%s' % (
                len(entries), a.jobs, '，失败即停' if a.on_fail == 'stop' else ''))
            queue, running = list(reversed(entries)), set()
            with ThreadPoolExecutor(max_workers=a.jobs) as pool:
                while queue or running:
                    if runner.stop.is_set() or os.path.exists(runner.abort_file):
                        queue.clear()  # 保留未启动项的原状态，不能写成 skipped
                    while queue and len(running) < a.jobs and not runner.stop.is_set():
                        running.add(pool.submit(runner.one_entry, queue.pop()))
                    if running:
                        done, running = wait(running, timeout=0.2, return_when=FIRST_COMPLETED)
                        for future in done:
                            future.result()
        finally:
            st['run'].update(active=False, finishedAt=C.now(), aborted=os.path.exists(runner.abort_file))
            C.save_state(root, st)
    remaining = outstanding(st, variants, todo_stage_keys)
    if remaining:
        P('当前选择仍有 %d 项未通过，未自动重投已尝试或待核实的作业。' % len(remaining))
        for tag, key in remaining[:10]:
            j = C.get_job(st, tag, key) or {}
            P('  %s/%s: %s %s' % (tag, key, j.get('state', 'pending'), j.get('verdict', '')))
        P('请用 status 或 report 核实。明确求解失败才可登记 retry。')
        return 1
    if any((C.get_job(st, v['tag'], k) or {}).get('simulated') for v in variants for k in todo_stage_keys):
        P('注意：包含模拟作业，不能作为实际求解证据。')
    if outstanding(st, plan['variants'], todo_stage_keys):
        P('所选工况已通过，本批次仍有其他未通过项。')
    elif plan['mode'] == 'wave' and current_idx + 1 < len(keys):
        P('这一波已通过。下一步: abq-batch next %s → build → approve → run' % a.id)
    else:
        P('全部阶段完成。出汇总: abq-batch report %s' % a.id)
    return 0


# ================================================================ next / status / report / abort
def cmd_recheck(a):
    """只关联已完成作业的新核查，不修改求解记录、审批或游标。"""
    root = C.workspace_root(os.getcwd())
    plan, st = C.load_batch(root, a.id)
    variant, = selected_variants(plan, a.tag)
    j = C.get_job(st, a.tag, a.stage) or {}
    if (j.get('state') != 'completed' or j.get('simulated') or not j.get('execution')
            or a.stage not in variant['jobs']):
        raise C.StageError('仅能补核有正式执行回执的已完成作业。')
    info = variant['jobs'][a.stage]
    if C.project_policy(os.path.dirname(info['inp'])) != plan.get('verification_policy'):
        raise C.StageError('工程核查声明与批次计划不符。')
    receipt = _abq().read_runinfo(os.path.dirname(info['inp']), info['job'])
    if matching_execution(receipt, info['job'], j['inp_sha256'], j['resource_request']) != j['execution']:
        raise C.StageError('执行回执与原记录不符。')
    S.Audit(root, plan, st).verify(variant, a.stage)
    try:
        rec = C.verification(info, j['inp_sha256'], full=True)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise C.StageError('核查记录不匹配：%s' % exc) from exc
    if not j.get('run_id') or j['run_id'] != rec['run_id']:
        raise C.StageError('缺少本次求解标识或回执来自其他求解。')
    j.update(verdict=rec['verdict'], verification=rec, verification_issue='', rechecked_at=C.now())
    C.save_state(root, st)
    P('%s 更新核查：%s；未提交求解。' % (info['job'], rec['verdict']))
    return C.V.exit_code(rec['verdict'])


def cmd_next(a):
    root = C.workspace_root(os.getcwd())
    plan, st = C.load_batch(root, a.id, full=True)
    keys = [s['key'] for s in plan['stages']]
    if plan['mode'] != 'wave':
        raise SystemExit('next 仅用于 wave 模式；pre 模式按整链处理。')
    _, cur = C.stage_scope(plan, st)
    if cur >= len(keys) - 1:
        P('已经是最后一个阶段（%s）。' % keys[cur])
        return 1
    missing = [(v['tag'], v['jobs'][key]['job']) for v in plan['variants'] for key in keys[:cur+1]
               if not C.passed(C.get_job(st, v['tag'], key) or {})]
    if missing:
        P('阶段 %s 还有 %d 个作业未完成或未通过核查，不能进入下一阶段:' % (keys[cur], len(missing)))
        for t, j in missing[:15]:
            P('  - %s %s' % (t, j))
        return 1
    audit = S.Audit(root, plan, st)
    for v in plan['variants']:
        for key in keys[:cur+1]:
            audit.verify(v, key)
    st['stage_cursor'] = cur + 1
    C.save_state(root, st)
    P('阶段游标 → %s（第 %d/%d 阶段）。下一步: abq-batch build %s 然后 approve/run'
      % (keys[cur + 1], cur + 2, len(keys), a.id))
    return 0


def cmd_status(a):
    root = C.workspace_root(os.getcwd())
    plan, st = C.load_batch(root, a.id)
    keys = [s['key'] for s in plan['stages']]
    marks = {'pending': '·', 'building': '…', 'built': 'o', 'approved': 'A', 'running': 'R',
             'completed': '✓', 'failed': '✗', 'build_failed': 'B', 'skipped': '-',
             'dispatch_blocked': 'D', 'unconfirmed': 'U', 'rejected': '退',
             'gate_blocked': 'G', 'missing_inp': '?', 'waiting_upstream': 'w'}
    P('批次 %s（%s，模式 %s）' % (plan['id'], C.rel(root, C.batch_dir(root, plan['id'])), plan['mode']))
    P('基线: %s' % ', '.join(plan['baseline']['jobs']))
    if 'verification_policy' in plan:
        P(C.V.physical_label(plan['verification_policy']))
    scope, _ = C.stage_scope(plan, st)
    P('阶段游标: %s' % (scope[0] if plan['mode'] == 'wave' else '整链'))
    P('下一次运行的默认配置：')
    current = C.dispatch_settings(plan, st)
    show_settings(current)
    try:
        limits = C.limits(root)
        P('当前上限：每作业 %(max_cpus_per_job)d 核，单批 %(max_parallel_jobs)d 条并发链。' % limits)
        C.check_limits(current, limits)
    except C.StageError as exc:
        P('派发前须调整：%s' % exc)
    P('')
    P('  %-16s %s' % ('tag', '  '.join('%-8s' % k for k in keys)))
    for v in plan['variants']:
        cells = []
        for k in keys:
            j = C.get_job(st, v['tag'], k) or {}
            mark = marks.get(j.get('state', 'pending'), '?')
            if j.get('state') == 'completed' and not C.passed(j):
                mark = 'V'
            cells.append('%-8s' % (mark + ('/r%d' % j['revision'] if j.get('revision', 1) > 1 else '')))
        P('  %-16s %s' % (v['tag'], '  '.join(cells)))
    P('  （· 未建  o 已生成  A 已批准  R 运行中  ✓ 完成且核查通过  V 完成待核查  ✗ 求解失败  B 生成失败  D 派发冲突  U 终态未明  G 闸门拦住  w 等上游  - 历史跳过）')
    changes = S.Audit(root, plan, st).impacts(plan['variants'])
    if changes:
        P('依赖待复核 %d 项（不改原求解状态、不自动重算）：' % len(changes))
        for name, issue in changes.items():
            P('  %s：%s' % (name, issue))
    P('历史失败尝试：%d；模拟作业：%d（不可用于工程结论）' % (
        len(st.get('history', [])), sum(bool(j.get('simulated')) for j in st['jobs'].values())))
    bad = [(k, j) for k, j in st['jobs'].items() if j.get('state') in
           ('failed', 'build_failed', 'gate_blocked', 'dispatch_blocked', 'unconfirmed', 'skipped')
           or (j.get('state') == 'completed' and not C.passed(j))]
    if bad:
        P('')
        P('异常 %d 个:' % len(bad))
        for k, j in bad[:10]:
            P('  %s %s: %s %s' % (j.get('tag'), j.get('stage'), j.get('state'), (j.get('verification_issue') or j.get('note') or '')[:200]))
    run = st.get('run') or {}
    if run.get('stages'):
        P('最近一次派发%s：包装进程峰值 %d（不是硬件核数）' % (
            '（模拟）' if run.get('simulated') else '', run.get('peak_wrappers', 0)))
        show_settings(run)
    if run.get('active'):
        P('run 进程 %s 正在跑（最多 %s 个并发）' % (run.get('pid'), run.get('jobs')))
    return 0


def cmd_report(a):
    root = C.workspace_root(os.getcwd())
    plan, st = C.load_batch(root, a.id, full=True)
    keys = [s['key'] for s in plan['stages']]
    policy = plan.get('verification_policy', {'physical_validation': 'undecided'})
    lines = ['# 批次结果汇总：%s' % plan['id'], '', '- ' + C.V.physical_label(policy),
             '- 工程师声明出处：' + (policy.get('engineer_statement') or '未登记'),
             '- 下表仅为数值与任务核查；不包含工程师的物理核验结论。',
             '- 模式：%s' % plan['mode'],
             '- 基线：%s' % ', '.join(plan['baseline']['jobs']),
             '- 变体数：%d，阶段数：%d' % (len(plan['variants']), len(keys)),
             '- 生成时间：%s' % C.now(), '']
    changes = S.Audit(root, plan, st).impacts(plan['variants'])
    rows = []
    for v in plan['variants']:
        for k in keys:
            j = C.get_job(st, v['tag'], k) or {}
            metric = ''
            if j.get('metrics'):
                metric = '；'.join('%s=%s' % (m, v2) for m, v2 in j['metrics'][:3])
            rows.append({'tag': v['tag'], 'stage': k, 'job': v['jobs'][k]['job'],
                         'state': j.get('state') or 'pending', 'verdict': j.get('verdict') or '',
                         'sec': j.get('sec'), 'params': v['params'], 'metrics': metric,
                         'note': j.get('note') or '', 'revision': j.get('revision', 1),
                         'dependency_issue': changes.get(C.job_key(v['tag'], k)), 'sources': j.get('sources'),
                         'verification': j.get('verification'), 'verification_issue': j.get('verification_issue'),
                         'run_verdict': j.get('run_verdict'), 'run_id': j.get('run_id'), 'rechecked_at': j.get('rechecked_at'),
                         'inp': C.rel(root, v['jobs'][k]['inp']), 'passed': C.passed(j)})
            for field in ('resource_request', 'execution', 'failure_source', 'previous_job', 'retry_reason',
                          'inp_sha256', 'generator_sha256', 'approval',
                          'rc', 'started_at', 'finished_at', 'run_log', 'simulated', 'blocked_at'):
                rows[-1][field] = j.get(field)
    lines += ['| tag | 阶段 | 作业 | 状态 | 核查 | 耗时(s) | 参数 | 关键量 |', '|-|-|-|-|-|-|-|-|']
    for r in rows:
        ps = ', '.join('%s=%s' % kv for kv in (r['params'] or {}).items())
        lines.append('| %s | %s | %s | %s | %s | %s | %s | %s |' % (
            r['tag'], r['stage'], r['job'], r['state'], '待复核（原 %s）' % r['verdict'] if r['verification_issue'] else r['verdict'],
            '' if r['sec'] is None else '%.0f' % r['sec'], ps.replace('|', '/'), r['metrics'].replace('|', '/')))
    lines += ['', '求解完成不等于核查通过；本表不自动选定论文结果。模拟作业不能作为实际求解证据。']
    for r in rows:
        if r['verification_issue']:
            lines.append('- %s 核查待复核：%s' % (r['job'], r['verification_issue']))
        for item in (r['verification'] or {}).get('attention', []):
            lines.append('- %s [%s] %s' % (r['job'], item['level'], item['text']))
        if r['simulated']:
            lines.append('- 模拟作业：%s' % r['job'])
        if r['previous_job']:
            lines.append('- %s → %s：%s' % (r['previous_job'], r['job'], r['retry_reason']))
    if changes:
        lines += ['', '## 依赖待复核（原核查结论仅代表历史，不能据此复用）', '']
        lines.extend('- %s：%s' % pair for pair in changes.items())
    last_run = st.get('run') or {}
    if 'peak_wrappers' in last_run:
        lines += ['', '## 派发与执行参数', '',
                  '最近一次派发%s：并发上限 %s，包装进程峰值 %s。核数是传参，不是硬件实测。' % (
                      '（模拟）' if last_run.get('simulated') else '', last_run['jobs'], last_run['peak_wrappers']), '',
                  '| 作业 | 请求核数 / 精度 | 求解器命令核数 / 精度 |', '|-|-|-|']
        for row in rows:
            req, sent = row['resource_request'], row['execution']
            if req:
                actual = ('%s / %s' % (sent['cpus'], sent['precision']) if sent else
                          '模拟，无求解器' if row['simulated'] else '无匹配回执')
                lines.append('| %s | %s / %s | %s |' % (row['job'], req['cpus'], req['precision'], actual))
    if st.get('history'):
        lines += ['', '## 历史失败尝试', '']
        for old in st['history']:
            lines.append('- %s / %s / %s：%s，日志 %s' % (
                old['tag'], old['stage'], old['job'], old['state'], old.get('run_log', '—')))
    bad = [r for r in rows if not r['passed']]
    if bad:
        lines += ['', '## 未完成或未通过核查的作业', '']
        for r in bad:
            lines.append('- %s / %s / %s：%s %s' % (r['tag'], r['stage'], r['job'], r['state'], r['note'][:200]))
    md = '\n'.join(lines) + '\n'
    path = os.path.join(C.batch_dir(root, a.id), 'report.md')
    C.write_text(path, md)
    C.write_json(os.path.join(C.batch_dir(root, a.id), 'report.json'),
                 {'id': plan['id'], 'generatedAt': C.now(), 'rows': rows, 'history': st.get('history', []),
                  'last_run': last_run, 'verification_policy': policy})
    P(md)
    P('已写入: %s' % C.rel(root, path))
    P('注意：表里的数是各作业自己的结果库摘要，单位是模型自身单位制；写进论文前仍要按任务书核对单位与键名。')
    return 0


def cmd_abort(a):
    root = C.workspace_root(os.getcwd())
    st = C.load_state(root, a.id)
    if not (st.get('run') or {}).get('active'):
        P('当前无活动派发。')
        return 1
    C.write_text(C.abort_path(root, a.id), C.now())
    P('已请求停止派发；已启动的作业不被打断。')
    return 0


# ================================================================ main
def main(argv=None):
    ap = argparse.ArgumentParser(prog='abq-batch', description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd')

    s = sub.add_parser('baseline', help='认定成熟模型基线（必须已跑通、已批准、已 verify）')
    s.add_argument('jobs', nargs='+', help='一个或多个作业名/INP（整条链按顺序写）')
    s.add_argument('--note', default='')
    s.add_argument('--also', action='append', default=[], help='附加说明（可重复）')
    s.set_defaults(fn=cmd_baseline)

    s = sub.add_parser('plan', help='按 recipe + 参数表生成批次计划')
    s.add_argument('--recipe', required=True)
    s.add_argument('--params', help='参数表：csv（表头=参数名，可选 tag 列）或 json 数组')
    s.add_argument('--grid', nargs='*', help='内联参数网格: K=v1,v2 K2=w1,w2（笛卡尔积）')
    s.add_argument('--id')
    s.add_argument('--mode', choices=['pre', 'wave'])
    s.add_argument('--jobs', type=int)
    s.add_argument('--cpus', type=int)
    s.add_argument('--force', action='store_true')
    s.set_defaults(fn=cmd_plan)

    s = sub.add_parser('build', help='批量生成 INP（可重复执行，已建好的跳过）')
    s.add_argument('id')
    s.add_argument('--all', action='store_true', help='仅 pre 模式可用，生成整链（默认）')
    s.add_argument('--stage', help='仅 wave 模式：核对当前阶段名或序号（从 1 开始），不跳阶段')
    s.add_argument('--tag', help='仅生成指定工况')
    s.add_argument('--force', action='store_true', help='仅可重建未尝试的输入')
    s.add_argument('--dry-run', action='store_true')
    s.add_argument('--timeout', type=int, default=STAGE_TIMEOUT)
    s.set_defaults(fn=cmd_build)

    s = sub.add_parser('approve', help='启动批量审批页并等待审批结论')
    s.add_argument('id')
    s.add_argument('--port', type=int)
    s.add_argument('--wait', type=int, default=0, help='最多等几分钟（默认 120）')
    s.add_argument('--detach', action='store_true', help='服务脱离本进程后台运行（终端里手工用）')
    s.set_defaults(fn=cmd_approve)

    s = sub.add_parser('run', help='并发求解，跑完一个补一个')
    s.add_argument('id')
    s.add_argument('--jobs', type=int, help='并发链数，受工程师授权上限约束')
    s.add_argument('--cpus', type=int, help='临时覆盖各阶段核数，不提高工程师授权上限')
    precision = s.add_mutually_exclusive_group()
    precision.add_argument('--precision', choices=C.PRECISIONS, help='临时覆盖所有待运行阶段；单/双精度仅用于显式步')
    precision.add_argument('--double', dest='precision', action='store_const', const='double', help='同 --precision double')
    precision.add_argument('--single', dest='precision', action='store_const', const='single', help='同 --precision single')
    s.add_argument('--on-fail', choices=['continue', 'stop'], help='单个失败后继续还是停（默认 continue）')
    s.add_argument('--timeout', type=int, help='每个作业的求解超时（秒）')
    s.add_argument('--stage', help='仅 wave 模式：核对当前阶段名或序号（从 1 开始），不跳阶段')
    s.add_argument('--tag', help='只派发指定工况中未尝试的作业')
    s.add_argument('--fake', help='[测试用] 用这个脚本代替 abq run')
    s.add_argument('--fake-delay', type=int, default=0)
    s.set_defaults(fn=cmd_run)

    s = sub.add_parser('retry', help='为一次失败登记新版本；不自动生成、审批或提交')
    s.add_argument('id')
    s.add_argument('--tag', required=True, help='失败工况的完整 tag')
    s.add_argument('--reason', required=True, help='失败原因及拟采取的修正')
    s.set_defaults(fn=cmd_retry)

    s = sub.add_parser('recheck', help='将同次求解的新核查回执关联到已完成作业，不求解')
    s.add_argument('id')
    s.add_argument('--tag', required=True)
    s.add_argument('--stage', required=True)
    s.set_defaults(fn=cmd_recheck)

    s = sub.add_parser('next', help='当前波全部完成后进入下一阶段')
    s.add_argument('id')
    s.set_defaults(fn=cmd_next)

    s = sub.add_parser('status', help='批次状态表')
    s.add_argument('id')
    s.set_defaults(fn=cmd_status)

    s = sub.add_parser('report', help='写结果汇总表')
    s.add_argument('id')
    s.set_defaults(fn=cmd_report)

    s = sub.add_parser('abort', help='停止派发新作业')
    s.add_argument('id')
    s.set_defaults(fn=cmd_abort)

    a = ap.parse_args(argv)
    if not getattr(a, 'fn', None):
        ap.print_help()
        return 2
    try:
        if a.cmd in ('run', 'build', 'retry', 'next', 'recheck'):
            root = C.workspace_root(os.getcwd())
            C.load_plan(root, a.id)
            with C.batch_lock(root, a.id):
                return a.fn(a) or 0
        return a.fn(a) or 0
    except C.StageError as exc:
        P(str(exc))
        return 2


if __name__ == '__main__':
    sys.exit(main())
