# -*- coding: utf-8 -*-
"""abq-batch 的共享层：路径解析、文件指纹、审查台账读写、计划/状态读写。

设计约定（不改动原有功能）：
  * 审查结论仍然写进 <root>/.abq/review.json，字段与预览面板完全一致
    （sha256 / status / decidedAt / note / comments），因此 `abq run` 的
    gate_check() 对声明多源依赖的批准额外复核来源。
  * 批量自己的计划与运行状态放在 <root>/.abq/batch/<id>/ 下，不与任何
    现有文件重名。
  * 只使用标准库；不 import `abaqus`，不做任何求解动作。
"""
import sys
import contextlib
import hashlib
import json
import os
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
PROJECT = os.path.dirname(TOOLS)
sys.path.insert(0, os.path.join(TOOLS, 'abq'))
import abq_verify as V  # noqa: E402
import abq_policy as policy_config  # noqa: E402
PYTHON = os.environ.get('ABQ_PYTHON') or sys.executable

STATE_VERSION = 1


# ---------------------------------------------------------------- 路径
def workspace_root(start=None):
    """向上找工作区根：有 .abq 或 .git 的那一级；都找不到就用 start。"""
    d = os.path.abspath(start or os.getcwd())
    while True:
        if os.path.isdir(os.path.join(d, '.abq')) or os.path.exists(os.path.join(d, '.git')):
            return d
        up = os.path.dirname(d)
        if up == d:
            return os.path.abspath(start or os.getcwd())
        d = up


def batch_root(root):
    return os.path.join(root, '.abq', 'batch')


def batch_dir(root, bid):
    return os.path.join(batch_root(root), bid)


def plan_path(root, bid):
    return os.path.join(batch_dir(root, bid), 'plan.json')


def state_path(root, bid):
    return os.path.join(batch_dir(root, bid), 'state.json')


def rel(root, path):
    return os.path.relpath(os.path.abspath(path), root).replace('\\', '/')


def absp(root, relpath):
    return os.path.normpath(os.path.join(root, relpath.replace('/', os.sep)))


def inside(root, path):
    root = os.path.abspath(root)
    p = os.path.abspath(path)
    return os.path.commonpath([root, p]) == root


# ---------------------------------------------------------------- 指纹 / 时间
def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def now():
    return time.strftime('%Y-%m-%dT%H:%M:%S')


# ---------------------------------------------------------------- JSON
def read_json(path, default=None):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _tmp_name(path):
    """临时文件名要带上进程 + 线程 + 纳秒，否则两个进程/线程同时写同一个 json 会互相踩。"""
    import threading
    return '%s.%d.%d.%d.tmp' % (path, os.getpid(), threading.get_ident(), time.time_ns())


def write_json(path, obj):
    """原子写：先写临时文件、fsync，再 os.replace，避免半截文件被别的进程读到。"""
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    tmp = _tmp_name(os.path.abspath(path))
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())
    # Windows 上并发读取会短暂阻止 replace。只重试同一临时文件的原子替换，
    # 不重新派发、不改锁；持续占用或非共享错误仍向调用方报告。
    deadline = time.monotonic() + 1.0
    while True:
        try:
            os.replace(tmp, path)
            return
        except PermissionError as exc:
            if getattr(exc, 'winerror', None) not in (5, 32) or time.monotonic() >= deadline:
                raise
            time.sleep(0.025)


def write_text(path, text):
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    tmp = _tmp_name(os.path.abspath(path))
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


# ---------------------------------------------------------------- 审查台账
LEDGER_NAME = 'review.json'


def ledger_path(root):
    return os.path.join(root, '.abq', LEDGER_NAME)


def load_ledger(root):
    data = read_json(ledger_path(root), None)
    if isinstance(data, dict) and isinstance(data.get('files'), dict):
        data.setdefault('version', 1)
        return data
    return {'version': 1, 'files': {}}


@contextlib.contextmanager
def _lock(root):
    """跨进程互斥：预览面板和批量审批可能同时写台账。用 O_EXCL 建锁文件，超时 30 秒。"""
    path = os.path.join(root, '.abq', '.ledger.lock')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    t0 = time.time()
    fd = None
    while True:
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except OSError:
            if time.time() - t0 > 30:
                raise RuntimeError('台账被另一个进程占用超过 30 秒: %s' % path)
            try:                                    # 陈旧锁：超过 60 秒没释放就接管
                if time.time() - os.path.getmtime(path) > 60:
                    os.remove(path)
                    continue
            except OSError:
                pass
            time.sleep(0.05)
    try:
        yield
    finally:
        try:
            os.close(fd)
        finally:
            try:
                os.remove(path)
            except OSError:
                pass


def review_markdown(relpath, entry, checks=None):
    """审查意见单，格式与预览面板一致（Agent 与 abq run 都按这个格式读）。"""
    approved = entry['status'] == 'approved'
    out = ['# 审查意见单：%s' % os.path.basename(relpath), '',
           '- 文件：`%s`' % relpath,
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
        bad = [c for c in checks if c.get('level') in ('error', 'warn')]
        if bad:
            out += ['## 预览工具体检中的错误与警告（供参考）', '']
            for c in bad[:12]:
                out.append('- [%s] %s' % ('错误' if c.get('level') == 'error' else '警告', c.get('msg')))
            if len(bad) > 12:
                out.append('- … 另有 %d 条' % (len(bad) - 12))
            out.append('')
    if approved:
        out += ['> 本批准只对上面指纹对应的文件内容有效；文件一旦改动，需要重新审查。', '']
    else:
        out += ['> 请按上面各项修改建模脚本，重新写出 INP 后再提交审查；未列出的内容不要改动。', '']
    return '\n'.join(out)


def set_reviews(root, items):
    """把若干条审查结论写进台账。items: [{path, status, note, comments}]，path 为相对路径。

    -> 写入后的条目列表（含计算出的 sha256）。文件必须存在且在 .abq 之外。
    基础字段与预览面板一致；显式依赖额外绑定批次、工况、阶段、作业和来源指纹。
    """
    entries = []
    with _lock(root):
        data = load_ledger(root)
        for it in items:
            relpath = str(it['path']).replace('\\', '/')
            p = absp(root, relpath)
            if not inside(root, p) or not os.path.isfile(p):
                raise ValueError('文件不存在或不在工作区内: %s' % relpath)
            status = it.get('status')
            if status not in ('approved', 'rejected'):
                raise ValueError('status 只能是 approved / rejected')
            comments = []
            for c in (it.get('comments') or [])[:200]:
                if isinstance(c, dict):
                    item = {'target': str(c.get('target') or '')[:500],
                            'current': str(c.get('current') or '')[:2000],
                            'note': str(c.get('note') or '')[:2000]}
                    if item['target'] or item['note']:
                        comments.append(item)
            entry = {'sha256': sha256_file(p), 'status': status, 'decidedAt': now(),
                     'note': str(it.get('note') or '')[:8000], 'comments': comments}
            if status == 'approved' and it.get('review_gaps'):
                entry['review_gaps'] = list(it['review_gaps'])
            if it.get('source_binding'):
                entry['source_binding'] = it['source_binding']
            if it.get('expected_sha') and entry['sha256'] != it['expected_sha']:
                raise ValueError('输入已变化，请刷新后重新审查。')
            data['version'] = 1
            data['files'][relpath] = entry
            md = review_markdown(relpath, entry, it.get('checks'))
            base = os.path.splitext(os.path.basename(p))[0]
            write_text(os.path.join(root, '.abq', 'review', base + '.md'), md)
            entries.append({'path': relpath, 'entry': entry, 'markdown': md})
        write_json(ledger_path(root), data)
    return entries


def review_of(root, relpath):
    """-> (entry or None, is_current)"""
    files = load_ledger(root)['files']
    ent = files.get(relpath)
    if ent is None:
        low = dict((k.lower(), v) for k, v in files.items())
        ent = low.get(relpath.lower())
    if ent is None:
        return None, False
    p = absp(root, relpath)
    if not os.path.isfile(p):
        return ent, False
    return ent, ent.get('sha256') == sha256_file(p)


# ---------------------------------------------------------------- 计划 / 状态
class StageError(ValueError):
    """计划或命令选择的阶段与当前可操作范围不一致。"""


PRECISIONS = ('default', 'single', 'double')


def limits(root):
    try:
        return policy_config.limits(root)
    except ValueError as exc:
        raise StageError(str(exc)) from exc


def check_limits(settings, policy, keys=None):
    try:
        policy_config.validate(policy, 1, settings['jobs'])
        for key, row in settings['stages'].items():
            if keys is None or key in keys:
                policy_config.validate(policy, row['cpus'])
    except ValueError as exc:
        raise StageError(str(exc)) from exc


def resource_int(value, name, maximum, minimum=1):
    if not isinstance(value, (int, str)) or not str(value).strip().isdecimal():
        raise StageError('%s 必须为整数。' % name)
    n = int(value)
    if maximum is None:
        if n < minimum:
            raise StageError('%s 不能小于 %d。' % (name, minimum))
        return n
    if not minimum <= n <= maximum:
        raise StageError('%s 必须为 %d..%d。' % (name, minimum, maximum))
    return n


def precision_mode(value):
    if value not in PRECISIONS:
        raise StageError('precision 必须为 default、single 或 double。')
    return value


def dispatch_settings(plan, st, jobs=None, cpus=None, precision=None):
    """状态、审批和派发采用同一套优先级。只解析请求，不推测执行情况。"""
    defaults, saved = plan.get('defaults') or {}, st.get('dispatch') or {}
    def choose(options):
        return next((value, source) for value, source in options if value is not None)

    count, count_src = choose([(jobs, '--jobs'), (saved.get('jobs'), '审批页'),
                               (defaults.get('jobs', 1), '计划')])
    settings = {'jobs': resource_int(count, '并发链数', None), 'jobs_source': count_src, 'stages': {}}
    for stage in plan['stages']:
        key = stage['key']
        n, cpu_src = choose([(cpus, '--cpus'), ((saved.get('stage_cpus') or {}).get(key), '审批页阶段'),
                             (saved.get('cpus'), '审批页全局'), (stage.get('cpus') or None, '计划阶段'),
                             (defaults.get('cpus', 1), '计划全局')])
        mode, mode_src = choose([(precision, '命令行'), ((saved.get('stage_precision') or {}).get(key), '审批页阶段'),
                                 (stage.get('precision'), '计划阶段'), (defaults.get('precision', 'default'), '计划全局')])
        settings['stages'][key] = {'cpus': resource_int(n, key + ' 核数', None), 'cpus_source': cpu_src,
                                   'precision': precision_mode(mode), 'precision_source': mode_src}
    return settings


def stage_keys(stages, mode):
    keys = [stage['key'] for stage in stages]
    if not keys or len(set(keys)) != len(keys):
        raise StageError('计划须包含阶段，且规范化后的阶段名不能重复。')
    if mode == 'wave' and any(key.isdecimal() for key in keys):
        raise StageError('wave 阶段名不能是纯数字，数字保留给从 1 开始的阶段序号。')
    return keys


def stage_scope(plan, st, requested=None, build_all=False):
    """生成、审批和运行使用同一范围。--stage 只核对当前阶段，不移动游标。"""
    mode = plan['mode']
    keys = stage_keys(plan['stages'], mode)
    if mode == 'pre':
        if requested is not None:
            raise StageError('pre 模式按整链处理，不接受 --stage。')
        return keys, 0
    if mode != 'wave':
        raise StageError('未知批量模式：%s' % mode)
    if build_all:
        raise StageError('wave 模式一次只生成当前阶段，请去掉 --all。')
    idx = st.get('stage_cursor', 0)
    if type(idx) is not int or not 0 <= idx < len(keys):
        raise StageError('阶段游标无效：%r，请核对批次状态。' % idx)
    if requested is not None:
        name = str(requested)
        if name.isdecimal():
            try:
                number = int(name)
            except ValueError:
                raise StageError('阶段编号过长。') from None
            if not 1 <= number <= len(keys):
                raise StageError('阶段编号超出范围（1..%d）。' % len(keys))
            name = keys[number - 1]
        elif name not in keys:
            raise StageError('未知阶段 %r，可选阶段：%s。' % (name, ', '.join(keys)))
        if name != keys[idx]:
            raise StageError('指定阶段 %s 与当前阶段 %s（第 %d 阶段）不符。'
                             '请用 status 核对，当前阶段全部完成后用 next 推进。'
                             % (name, keys[idx], idx + 1))
    return [keys[idx]], idx


def load_plan(root, bid):
    plan = read_json(plan_path(root, bid))
    if not plan:
        raise SystemExit('找不到批次 %s 的计划文件 %s' % (bid, plan_path(root, bid)))
    return plan


def save_plan(root, plan):
    write_json(plan_path(root, plan['id']), plan)


def load_state(root, bid, create=False):
    st = read_json(state_path(root, bid))
    if st is None:
        if os.path.exists(state_path(root, bid)):
            raise StageError('批次状态无法读取，不能以空状态覆盖。')
        if not create:
            raise SystemExit('批次 %s 还没有运行状态（先 abq-batch build）' % bid)
        st = {'version': STATE_VERSION, 'id': bid, 'created': now(), 'stage_cursor': 0,
              'jobs': {}, 'waves': {}, 'run': {}, 'abort': False}
    if not isinstance(st, dict) or st.get('id') != bid or not isinstance(st.get('jobs'), dict):
        raise StageError('批次状态格式或编号不符，请先核对原记录。')
    st.setdefault('waves', {})
    st.setdefault('stage_cursor', 0)
    return st


def save_state(root, st):
    write_json(state_path(root, st['id']), st)


def job_key(tag, stage):
    return '%s/%s' % (tag, stage)


def set_job(st, tag, stage, **kw):
    k = job_key(tag, stage)
    j = st['jobs'].setdefault(k, {'tag': tag, 'stage': stage, 'state': 'pending'})
    j.update(kw)
    return j


def get_job(st, tag, stage):
    return st['jobs'].get(job_key(tag, stage))


# ---------------------------------------------------------------- 作业版本与派发保护
# 旧 skipped 可能是人工隔离的失败，不能推断为未提交。未知状态同样保留。
REVIEWABLE = {'built', 'approved', 'rejected', 'gate_blocked'}
EDITABLE = REVIEWABLE | {'pending', 'building', 'build_failed', 'waiting_upstream', 'missing_inp'}


def protected(job):
    return bool(job) and (job.get('state') not in EDITABLE or
                          any(job.get(k) is not None for k in ('started_at', 'finished_at', 'rc', 'run_log')))


def passed(job):
    return (job.get('state') == 'completed' and job.get('verdict') in V.PASS and
            not job.get('verification_issue'))


def verification(info, sha, full=False):
    folder, job = os.path.dirname(info['inp']), info['job']
    doc = V.receipt(folder, job, sha, full=full)
    return {'sha256': sha256_file(os.path.join(folder, job + '.verify.json')),
            'run_id': doc['run_id'], 'solver_version': doc.get('solver_version'),
            'verdict': doc['verdict'], 'warnings': doc.get('warnings', []),
            'attention': [i for i in doc['items'] if i['level'] in ('REVIEW', 'FAIL', 'WARN')]}


def project_policy(folder):
    try:
        return V.project(folder)
    except (ValueError, OSError) as exc:
        raise StageError('工程核查声明不可用：%s' % exc) from exc


def blocked_predecessor(plan, st, tag, key):
    # pre 允许未尝试的上游随整链一起送审，但不能越过失败或尚未核实的历史。
    for stage in plan['stages']:
        if stage['key'] == key:
            break
        prev = get_job(st, tag, stage['key']) or {}
        if not passed(prev) and (plan['mode'] == 'wave' or protected(prev)):
            return stage['key']
    return None


def load_batch(root, bid, full=False):
    """plan.json 是初始计划；版本切换和历史以一次 state.json 原子写入提交。"""
    plan = load_plan(root, bid)
    st = load_state(root, bid)
    if plan.get('id') != bid:
        raise StageError('批次计划编号不符。')
    for v in plan['variants']:
        for key, info in v['jobs'].items():
            j = get_job(st, v['tag'], key) or {}
            revision = j.get('revision', 1)
            if type(revision) is not int or revision < 1:
                raise StageError('作业版本无效，请核对原记录。')
            if revision > 1:
                suffix = '__r%d' % revision
                if j.get('job') != info['job'][:60-len(suffix)] + suffix:
                    raise StageError('重算作业名与计划不符。')
                info['revision'] = revision
                info['job'] = j['job']
                info['inp'] = os.path.join(absp(root, v['dir']), j['job'] + '.inp')
            elif j.get('job') and j['job'] != info['job']:
                raise StageError('作业状态与原计划不符。')
            if j.get('state') == 'completed' and not j.get('simulated'):
                try:
                    current = verification(info, j.get('inp_sha256'), full)
                    if (current != j.get('verification') or current['run_id'] != j.get('run_id')
                            or current['verdict'] != j.get('verdict')
                            or project_policy(os.path.dirname(info['inp'])) != plan.get('verification_policy')):
                        raise ValueError('核查记录变化或未绑定，需 recheck')
                    j.pop('verification_issue', None)
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    j['verification_issue'] = str(exc)
    return plan, st


def existing_run(info, root, bid):
    """运行痕迹只说明可能已有作业，不能推断成功、失败或可安全重提。"""
    base = os.path.splitext(info['inp'])[0]
    log = os.path.join(batch_dir(root, bid), 'logs', os.path.basename(base) + '.run.log')
    if os.path.exists(log):
        return '已有派发日志 %s，须先核实。' % os.path.basename(log)
    for ext in ('.lck', '.runinfo.json', '.verify.json', '_completed.json', '_dispatch.log',
                '.sta', '.odb', '.summary.json', '.msg', '.abqlog', '.log', '.dat'):
        if os.path.exists(base + ext):
            return '发现 %s，停止派发，须核实已有作业或数据检查文件。' % os.path.basename(base + ext)
    return ''


def abort_path(root, bid):
    return os.path.join(batch_dir(root, bid), 'abort.request')


@contextlib.contextmanager
def batch_lock(root, bid):
    """串行化所有改写批次的入口。异常遗留的锁交给操作者核实，不自动接管。"""
    path = os.path.join(batch_dir(root, bid), 'run.lock')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        handle = open(path, 'x', encoding='utf-8')
    except FileExistsError:
        raise StageError('批次 %s 正在操作或有遗留 run.lock，请先核实进程与作业。' % bid) from None
    try:
        with handle:
            json.dump({'pid': os.getpid(), 'startedAt': now()}, handle)
        yield
    finally:
        os.remove(path)
