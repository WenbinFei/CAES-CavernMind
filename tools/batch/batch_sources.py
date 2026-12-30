"""批次中显式声明的数据依赖。只读检查，不推断物理相容性，不调度或改写作业。"""
import json
import os
import re

import batch_core as C


def _require(ok, message):
    if not ok:
        raise C.StageError(message)


def _files(values, name):
    _require(isinstance(values, list) and values and
             all(isinstance(v, str) and v.strip() for v in values) and
             len(set(v.lower() for v in values)) == len(values),
             '%s：files 必须是不重复的非空文件列表。' % name)
    return values


def _path(root, path):
    path = os.path.abspath(path)
    try:
        valid = C.inside(root, path) and C.inside(os.path.realpath(root), os.path.realpath(path))
    except ValueError:
        valid = False
    _require(valid, '来源必须位于工作区内：%s' % path)
    return C.rel(root, path)


def _fingerprint(root, relpath, cache):
    path = C.absp(root, relpath)
    _path(root, path)

    def identity(stat):
        return os.path.normcase(path), stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns

    try:
        stat = os.stat(path)
        key = identity(stat)
        _require(os.path.isfile(path) and stat.st_size, '来源不是非空文件：%s' % relpath)
        if key not in cache:
            digest = C.sha256_file(path)
            _require(identity(os.stat(path)) == key, '取指纹时来源变化：%s' % relpath)
            cache[key] = digest
        return cache[key]
    except OSError as exc:
        raise C.StageError('来源缺失或不可读：%s (%s)' % (relpath, exc)) from exc


def configure(root, directory, recipe, plan):
    """共享文件在 plan 时固定；同工况的文件后缀在 build 时绑定到实际作业。"""
    shared = recipe.get('shared_sources', {})
    _require(isinstance(shared, dict), 'shared_sources 必须是对象。')
    registered, cache, prior = {}, {}, set()
    for name, item in shared.items():
        _require(name.strip() and isinstance(item, dict) and set(item) == {'basis', 'files'} and
                 isinstance(item['basis'], str) and item['basis'].strip(),
                 '共享来源 %s 需声明 files 和复用依据 basis。' % name)
        files = {}
        for path in _files(item['files'], name):
            _require(not os.path.isabs(path), '共享来源使用相对配方的路径。')
            path = _path(root, os.path.join(directory, path))
            files[path] = _fingerprint(root, path, cache)
        registered[name] = {'basis': item['basis'], 'files': files}
    if registered:
        plan['shared_sources'] = registered
    for stage, raw in zip(plan['stages'], recipe['stages']):
        key = stage['key']
        specs = raw.get('sources', {})
        _require(isinstance(specs, dict), '%s：sources 必须是对象。' % key)
        for role, spec in specs.items():
            label = '%s/%s' % (key, role)
            _require(role.strip() and isinstance(spec, dict), label + '：来源格式无效。')
            uses = spec.get('use')
            _require(isinstance(uses, list) and uses and
                     all(u in ('generate', 'library', 'file') for u in uses) and
                     len(set(uses)) == len(uses), label + '：use 应列出 generate、library 或 file。')
            if 'shared' in spec:
                _require(set(spec) == {'shared', 'use'} and isinstance(spec['shared'], str) and
                         spec['shared'] in registered and uses == ['generate'],
                         label + '：共享来源须登记，仅用于生成。')
            else:
                _require(plan['mode'] == 'wave' and set(spec) == {'stage', 'files', 'use'} and
                         isinstance(spec['stage'], str) and spec['stage'] in prior,
                         label + '：同工况来源须在 wave 中指定既有前序 stage、files、use。')
                for suffix in _files(spec['files'], label):
                    _require(re.fullmatch(r'(?:\.[A-Za-z0-9_-]+)+', suffix),
                             label + '：files 使用作业后缀，如 .odb、.wall.json。')
                stage['needs_upstream'] = True
        if specs:
            stage['sources'] = specs
        prior.add(key)


def signature(sources):
    if sources:
        return C.sha256_text(json.dumps(sources, sort_keys=True, ensure_ascii=False))
    return None


def reference_errors(sources, refs):
    """多次引用同一来源合法，但每个声明的关键字/作业组合至少出现一次。"""
    if not sources:
        return []
    expected = {(u, src['job']) for src in sources.values() for u in src['use'] if u != 'generate'}
    actual = set(map(tuple, refs))
    return (['缺少声明引用 %s=%s' % pair for pair in sorted(expected - actual)] +
            ['用途或来源不符 %s=%s' % pair for pair in sorted(actual - expected)])


class Audit:
    """一个检查窗口内共用文件指纹。审批决定、正式派发各自开启新窗口。"""
    def __init__(self, root, plan, st):
        self.root, self.plan, self.st = root, plan, st
        self.stages = {s['key']: s for s in plan['stages']}
        self.cache = {}

    def resolve(self, v, key, verified=None):
        if verified is None:
            verified = set()  # 一次遍历只展开每个前序阶段一次，不能跨生成/审批操作复用。
        tag = v['tag']
        result = {}
        for role, spec in self.stages[key].get('sources', {}).items():
            label = '%s/%s/%s' % (tag, key, role)
            if 'shared' in spec:
                item = self.plan['shared_sources'][spec['shared']]
                for path, expected in item['files'].items():
                    _require(_fingerprint(self.root, path, self.cache) == expected,
                             '%s：公共文件变化 %s，复核后另建批次。' % (label, path))
                result[role] = dict(spec, scope='shared', **item)
                continue
            prior = spec['stage']
            info = v['jobs'][prior]
            j = C.get_job(self.st, tag, prior) or {}
            _require(C.passed(j) and j.get('job') == info['job'], label + '：来源未通过或版本不符。')
            # 递归复核生成该上游时使用的来源；不能把旧施工产生的热场配给新施工。
            if prior not in verified:
                self.verify(v, prior, verified)
                verified.add(prior)
            inp = _path(self.root, info['inp'])
            _require(_fingerprint(self.root, inp, self.cache) == j.get('inp_sha256'),
                     label + '：来源输入变化 ' + inp)
            paths = [_path(self.root, os.path.splitext(info['inp'])[0] + ext) for ext in spec['files']]
            result[role] = dict(scope='case', batch=self.plan['id'], tag=tag, stage=prior,
                                job=info['job'], revision=info.get('revision', 1), use=spec['use'],
                                simulated=bool(j.get('simulated')), inp_sha256=j['inp_sha256'],
                                upstream_signature=signature(j.get('sources')),
                                files={p: _fingerprint(self.root, p, self.cache) for p in paths})
        return result

    def verify(self, v, key, verified=None):
        j = C.get_job(self.st, v['tag'], key) or {}
        sources = self.resolve(v, key, verified)
        old = j.get('sources') or {}
        for role in sorted(set(old) | set(sources)):
            if old.get(role) != sources.get(role):
                before = old.get(role, {}).get('files', {})
                after = sources.get(role, {}).get('files', {})
                changed = [p for p in sorted(set(before) | set(after)) if before.get(p) != after.get(p)]
                raise C.StageError('%s/%s：%s 的来源、版本或内容已变，须复核。%s' % (
                    v['tag'], key, role, ', '.join(changed)))
        return sources

    def issue(self, v, key):
        try:
            self.verify(v, key)
        except C.StageError as exc:
            return str(exc)
        return ''

    def impacts(self, variants):
        """仅报告已有生成记录的受影响项；不改 completed、failed 或历史。"""
        changes = {}
        for v in variants:
            for key in self.stages:
                job = C.get_job(self.st, v['tag'], key) or {}
                if job.get('inp_sha256'):
                    problem = self.issue(v, key)
                    if problem:
                        changes[C.job_key(v['tag'], key)] = problem
        return changes


def binding(plan, v, key, sources):
    if sources:
        return {'batch': plan['id'], 'tag': v['tag'], 'stage': key, 'job': v['jobs'][key]['job'],
                'signature': signature(sources)}
    return None


def check_approval(root, inp, approved):
    """单作业入口也要核实批量批准绑定的来源；不接受模拟结果作为正式来源。"""
    plan, st = C.load_batch(root, approved['batch'])
    v, = [v for v in plan['variants'] if v['tag'] == approved['tag']]
    key = approved['stage']
    j = C.get_job(st, v['tag'], key) or {}
    sources = Audit(root, plan, st).verify(v, key)
    _require(binding(plan, v, key, sources) == approved and
             os.path.samefile(inp, v['jobs'][key]['inp']) and j.get('state') in ('approved', 'running') and
             not j.get('ref_bad') and not any(s.get('simulated') for s in sources.values()),
             '批量依赖批准失效或含模拟来源。')
