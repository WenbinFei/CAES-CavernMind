"""数值与任务核查。只读取专项报告，不执行其中的脚本，不作物理核验裁决。"""
from fnmatch import fnmatchcase
import hashlib
import json
import math
import os
from pathlib import Path
import re
import time
import uuid

PASS = ('PASS', 'PASS(有警告)')
SCHEMA = 2
PHYSICS = {'required': '需要，最终结论由工程师另行签署',
           'not_required': '工程师已声明本工程不要求；不代表通过',
           'undecided': '未声明，不能视为豁免或通过'}


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def read(path):
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError('JSON 字段重复')
        return result
    doc = json.loads(Path(path).read_text(encoding='utf-8-sig'), object_pairs_hook=unique)
    if not isinstance(doc, dict) or not finite(doc):
        raise ValueError('需要 JSON 对象，不能包含非有限数')
    return doc


def finite(value):
    if isinstance(value, dict):
        return all(finite(v) for v in value.values())
    if isinstance(value, list):
        return all(finite(v) for v in value)
    return not isinstance(value, float) or math.isfinite(value)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def check_name(value):
    return text(value) and not value.strip().lower().startswith(('physical_', 'physics_', '物理核验'))


def diagnostics(directory, job):
    files = [Path(directory) / (job + ext) for ext in ('.sta', '.msg', '.dat', '.log', '.abqlog')]
    return {p.suffix: digest(p) for p in files if p.is_file()}


def project(directory):
    """一个任务仅一份工程声明；不允许工况子目录静默覆盖。"""
    here = Path(directory).resolve()
    paths = []
    for folder in (here, *here.parents):
        path = folder / 'verification_plan.json'
        if path.exists():
            paths.append(path)
        if (folder / '.abq').is_dir() or (folder / '.git').exists():
            break
    if len(paths) > 1:
        raise ValueError('检测到嵌套 verification_plan.json，须由工程师统一工程范围。')
    if paths and (folder / '.abq').is_dir():
        rel = here.relative_to(folder)
        if len(rel.parts) >= 2 and rel.parts[0].lower() == 'work' and paths[0].parent != folder.joinpath(*rel.parts[:2]):
            raise ValueError('工程声明须放在 work/<任务>/，不能跨工程或由单个工况覆盖。')
    doc = read(paths[0]) if paths else {}
    mode = doc.get('physical_validation', 'undecided')
    source = doc.get('engineer_statement', '')
    rules = doc.get('checks', {})
    if (set(doc) - {'physical_validation', 'engineer_statement', 'checks'} or
            not isinstance(mode, str) or mode not in PHYSICS or not isinstance(source, str) or
            (mode != 'undecided' and not text(source))):
        raise ValueError('工程声明只接受 required / not_required / undecided；明确选择需工程师声明出处，不能写入物理结论。')
    if not isinstance(rules, dict) or not all(text(k) and isinstance(items, dict) and items and
            all(check_name(name) and text(basis) for name, basis in items.items()) for k, items in rules.items()):
        raise ValueError('checks 格式为 {作业名模式: {必查项名: 判据说明}}。')
    return {'physical_validation': mode, 'engineer_statement': source, 'checks': rules,
            'plan_sha256': digest(paths[0]) if paths else None}


def physical_label(policy):
    return '物理核验：' + PHYSICS[policy['physical_validation']]


def required(policy, job):
    result = {}
    for pattern, checks in policy['checks'].items():
        if any(fnmatchcase(key, pattern) for key in (job, re.sub(r'__r\d+$', '', job))):
            for name, basis in checks.items():
                if result.setdefault(name, basis) != basis:
                    raise ValueError('同一核查项存在冲突判据：' + name)
    return result


def tools():
    return {name: digest(Path(__file__).with_name(name)) for name in
            ('abq.py', 'abq_diag.py', 'abq_verify.py', 'odb_extract.py')}


def result(levels):
    for level, outcome in [('FAIL', 'FAIL'), ('REVIEW', 'REVIEW'), ('WARN', PASS[1])]:
        if any(item[0] == level for item in levels):
            return outcome
    return 'PASS'


def observation(verdict):
    return 'verified' if verdict in PASS else 'failed' if verdict == 'FAIL' else 'review'


def exit_code(verdict):
    return 0 if verdict in PASS else 1 if verdict == 'FAIL' else 2


# 命中类别是复核线索，不是工程结论。保留源文件与原消息，不按数字归并后裁决。
CATEGORIES = [
    ('material', r'MATERIAL POINT.*(?:FAIL|CONVERG)|CONSTITUTIVE ROUTINE'),
    ('transfer', r'(?:TEMPERATURE|INITIAL CONDITION).*IGNORED|IMPORT.*STATE'),
    ('constraint', r'ZERO PIVOT|NUMERICAL SINGULARITY|NEGATIVE EIGENVALUE|UNCONNECTED|NOT.{0,20}TIED'),
    ('geometry', r'DISTORT|OVERCLOS'),
    ('output', r'OUTPUT.*(?:NOT AVAILABLE|IGNORED|REMOVED|ONLY AVAILABLE)|NOT VALID.*OUTPUT'),
    ('notice', r'PARAMETER FREQUENCY IS DEPRECATED|ABOVE WARNING MESSAGES WILL NOT BE REPEATED'),
]


def warnings(records, reviewed, add):
    for w in records:
        raw = w['text']
        category = next((key for key, pat in CATEGORIES if re.search(pat, raw, re.I)), 'unknown')
        code = 'warning:' + hashlib.sha256((w['source'] + ':' + raw).encode()).hexdigest()[:16]
        w.update(category=category, check_id=code)
        handled = code in reviewed
        level = 'WARN' if category == 'notice' or handled else 'REVIEW'
        add(level, '%s %s ×%d [%s] %s%s' % (w['source'], category, w['count'], code,
                                           raw[:240], '（专项复核已有说明）' if handled else ''))


def specialty(path, record, mandatory, add):
    """固定伴随文件，避免重验时漏传参数后得到更宽松的结论。"""
    if not path.exists():
        if mandatory or record['prior_checks']:
            add('REVIEW', '缺少专项报告 ' + path.name)
        return set()
    try:
        report = read(path)
        if set(report) != {'job', 'inp_sha256', 'odb_sha256', 'script', 'script_sha256', 'items'}:
            raise ValueError('专项报告字段不完整或含未支持的结论')
        for key in ('job', 'inp_sha256', 'odb_sha256'):
            if not record[key] or report[key] != record[key]:
                raise ValueError('专项报告与当前作业不符：' + key)
        if not text(report['script']) or Path(report['script']).is_absolute():
            raise ValueError('须指定本作业目录下的专项脚本')
        script = (path.parent / report['script']).resolve()
        if path.parent.resolve() not in script.parents or digest(script) != report['script_sha256']:
            raise ValueError('专项核查脚本版本不符')
        rows = report['items']
        if not isinstance(rows, list) or not rows:
            raise ValueError('专项报告没有检查项')
        seen, passed = set(), set()
        for row in rows:
            if (not isinstance(row, dict) or set(row) - {'name', 'status', 'evidence', 'criterion'}
                    or not check_name(row.get('name')) or not text(row.get('evidence'))
                    or row.get('status') not in ('PASS', 'REVIEW', 'FAIL') or row['name'] in seen):
                raise ValueError('专项条目缺少名称、状态或证据，或名称重复')
            name, status = row['name'], row['status']
            seen.add(name)
            if 'criterion' in row and not text(row['criterion']):
                raise ValueError('判据须为非空文本：' + name)
            if name in mandatory and row.get('criterion') != mandatory[name]:
                raise ValueError('判据与已声明内容不同：' + name)
            if name in record['prior_criteria'] and row.get('criterion') != record['prior_criteria'][name]:
                raise ValueError('判据与原核查版本不同，须工程师确认并另立版本：' + name)
            if status == 'PASS':
                passed.add(name)
            add('OK' if status == 'PASS' else status, '%s：%s' % (name, row['evidence']))
        missing = (set(mandatory) | set(record['prior_checks'])) - seen
        if missing:
            add('REVIEW', '缺少核查项：' + ', '.join(sorted(missing)))
        record['specialty'] = report
        record['checks_sha256'] = digest(path)
        return passed
    except (OSError, ValueError) as exc:
        add('REVIEW', '专项报告不可用：' + str(exc))
        return set()


def publish(path, record):
    """每次核查独立留档；最新文件只作为兼容入口。"""
    archive = path.parent / '.verify-history' / record['job']
    archive.mkdir(parents=True, exist_ok=True)
    if path.exists():
        old = archive / (digest(path) + '.json')
        if not old.exists():
            old.write_bytes(path.read_bytes())
    raw = (json.dumps(record, ensure_ascii=False, indent=1, allow_nan=False) + '\n').encode()
    version = archive / (hashlib.sha256(raw).hexdigest() + '.json')
    version.write_bytes(raw)
    temp = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
    temp.write_bytes(raw)
    os.replace(temp, path)


def verify(cwd, job, d, data, results, info, extract, numerical, result_file):
    base = Path(cwd) / job
    def file(ext):
        return Path(str(base) + ext)
    inp, odb, current = file('.inp'), file('.odb'), file('.verify.json')
    checks = []
    def add(level, message):
        checks.append((level, message))
    policy = project(cwd)
    mandatory = required(policy, job)
    old = read(current) if current.exists() else {}
    record = dict(schema=SCHEMA, job=job, solver_state=d['state'], time=time.strftime('%Y-%m-%dT%H:%M:%S'),
                  tools=tools(), policy=policy, run_id=info.get('run_id'),
                  diagnostics=diagnostics(cwd, job),
                  warnings=d.get('warning_records', []), solver_version=d.get('solver_version'),
                  inp_sha256=digest(inp) if inp.is_file() else None,
                  odb_sha256=digest(odb) if odb.is_file() and not d.get('running') else None,
                  prior_criteria={**old.get('prior_criteria', {}), **{
                      i['name']: i['criterion'] for i in old.get('specialty', {}).get('items', []) if 'criterion' in i}},
                  prior_checks=sorted(set(old.get('prior_checks', [])) |
                                      {i['name'] for i in old.get('specialty', {}).get('items', [])}),
                  required_checks=mandatory, result_files={})
    if d['state'] != 'completed' or d.get('running'):
        add('FAIL' if d['state'] == 'failed' else 'REVIEW', '求解终态：' + d['state'])
    else:
        add('OK', '求解完成')
    for n, msg in d['errors']:
        add('FAIL', '求解器错误 ×%d: %s' % (n, msg[:300]))
    if not record['inp_sha256'] or info.get('job') != job or not info.get('inpSha256'):
        add('REVIEW', '缺少匹配的输入或求解回执')
    elif info['inpSha256'] != record['inp_sha256']:
        add('FAIL', '当前 INP 与求解时的指纹不同')
    if info.get('diagnostics') != record['diagnostics']:
        add('REVIEW', '诊断文件与求解结束时不一致，须核对原始日志')
    if info.get('plan_sha256') != policy['plan_sha256']:
        add('REVIEW', '工程声明或核查判据与求解时不同，须工程师复核')
    if not info.get('run_id') or info.get('timed_out') or info.get('solver_exit') != 0:
        add('REVIEW', '缺少本次求解标识，或求解器退出异常')
    if not record['odb_sha256'] or not odb.stat().st_size:
        add('REVIEW', '结果库缺失、为空或仍有作业锁')
    elif record['odb_sha256'] != info.get('odb_sha256'):
        add('REVIEW', '结果库与求解回执未能匹配')
    elif d['state'] == 'completed':
        if data is None:
            data, err = extract(str(odb))
            if data is None:
                add('REVIEW', '结果库读取失败：' + str(err))
        if not data or not data.get('frame') or not data.get('steps') or not finite(data):
            add('REVIEW', '缺少可核查的分析步、帧或摘要含非有限值')
        else:
            record['odb_version'] = data.get('odb_version')
            record['history'] = data.get('history') or {}
            if data.get('error') or record['history'].get('error'):
                add('REVIEW', '结果摘要或历史输出存在读取错误')
            for name, field in (data.get('fields') or {}).items():
                if field.get('error'):
                    add('REVIEW', '场输出读取错误：' + name)
            numerical(cwd, job, data, add)
    if d['sta']['cutbacks']:
        add('INFO', '增量折减 %d 次' % d['sta']['cutbacks'])
    reviewed = specialty(file('.checks.json'), record, mandatory, add)
    warnings(record['warnings'], reviewed, add)
    for name in sorted(set(results or []) | set(old.get('result_files', {}))):
        result_file(cwd, name, str(odb), add)
        path = Path(cwd) / name
        record['result_files'][name] = digest(path) if path.is_file() else None
    verdict = result(checks)
    record.update(verdict=verdict, items=[dict(level=level, text=msg) for level, msg in checks])
    publish(current, record)
    return verdict, checks, data


def receipt(directory, job, inp_sha, full=True):
    """重新核对已有回执，不运行求解器或专项脚本。"""
    def file(ext):
        return Path(directory) / (job + ext)
    doc = read(file('.verify.json'))
    run = read(file('.runinfo.json'))
    if (doc.get('schema') != SCHEMA or not run.get('run_id') or run['run_id'] != doc.get('run_id')
            or doc.get('solver_state') != 'completed' or run.get('job') != job or doc.get('job') != job
            or not inp_sha or doc.get('inp_sha256') != inp_sha or run.get('inpSha256') != inp_sha
            or digest(file('.inp')) != inp_sha or not doc.get('odb_sha256')
            or doc['odb_sha256'] != run.get('odb_sha256') or file('.lck').exists()
            or doc.get('policy') != project(directory) or doc.get('tools') != tools()):
        raise ValueError('核查回执与求解、输入、计划或核查工具版本不符')
    archive = file('.verify.json').parent / '.verify-history' / job / (digest(file('.verify.json')) + '.json')
    if not archive.is_file() or digest(archive) != archive.stem:
        raise ValueError('缺少匹配的核查历史版本')
    if (doc.get('diagnostics') != run.get('diagnostics') or
            (full and diagnostics(directory, job) != doc.get('diagnostics')) or
            run.get('plan_sha256') != doc['policy']['plan_sha256'] or run.get('timed_out') or
            run.get('solver_exit') != 0 or doc.get('required_checks') != required(doc['policy'], job)):
        raise ValueError('求解退出状态、诊断文件或核查判据不匹配')
    if not file('.odb').is_file() or (full and digest(file('.odb')) != doc['odb_sha256']):
        raise ValueError('ODB 缺失或发生变化')
    if doc['verdict'] in PASS and (doc['required_checks'] or doc.get('prior_checks')) and not doc.get('checks_sha256'):
        raise ValueError('必查项缺少专项报告')
    if file('.checks.json').exists() or doc.get('checks_sha256'):
        if digest(file('.checks.json')) != doc.get('checks_sha256'):
            raise ValueError('专项报告变化，须重新核查')
        spec = doc['specialty']
        if digest(Path(directory) / spec['script']) != spec['script_sha256']:
            raise ValueError('专项核查脚本变化，须重新核查')
    for name, sha in doc.get('result_files', {}).items():
        if digest(Path(directory) / name) != sha:
            raise ValueError('数值结果文件变化，须重新核查')
    if not doc.get('items') or result([(i['level'], i['text']) for i in doc['items']]) != doc.get('verdict'):
        raise ValueError('核查结论与条目不一致')
    return doc
