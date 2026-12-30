#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DSH-Abaqus: evidence-gated, persistent modeling/error experience.

Only the standard library is used. Observations are collected automatically at
normal toolbox execution points; diagnoses are hypotheses until a reviewer
confirms a cause/fix and an independent result is provided. Approved records
are searchable and optionally become literal (non-regex) diagnostic hints.

NOT an LLM weight-training module, and NOT a substitute for model validation.
"""
import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import sys
import uuid

SCHEMA = 1
MAX_ERRORS = 7
MAX_LEN = 420


def _now():
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec='seconds')


def _location(root):
    return os.path.join(root, '.abq', 'experience')


def _knowledge_location(root):
    return os.path.join(root, 'knowledge', 'experiences')


def _knowledge_items(root):
    path = _knowledge_location(root)
    if not os.path.isdir(path):
        return []
    docs = []
    for name in os.listdir(path):
        if name.endswith('.json'):
            doc = _read(os.path.join(path, name))
            if isinstance(doc, dict) and doc.get('state') == 'approved':
                docs.append(doc)
    return docs


def _atomic_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.' + uuid.uuid4().hex + '.tmp'
    try:
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    finally:
        if os.path.isfile(tmp):
            os.remove(tmp)


def _read(path):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _items(root, folder):
    path = os.path.join(_location(root), folder)
    if not os.path.isdir(path):
        return []
    records = []
    for name in os.listdir(path):
        if name.endswith('.json'):
            doc = _read(os.path.join(path, name))
            if isinstance(doc, dict):
                records.append(doc)
    return sorted(records, key=lambda d: d.get('created_at', ''), reverse=True)


def _private_safe(s):
    """Do not store complete logs, user directories, tokens or credentials."""
    s = str(s).strip().replace('\x00', '')
    s = re.sub(r'(?i)(password|token|apikey|api_key|authorization)\s*[:=]\s*[^\s,;]+', r'\1=[REDACTED]', s)
    s = re.sub(r'[A-Za-z]:\\(?:[^\s,;\\]+\\){2,}[^\s,;]+', '<local-path>', s)
    s = re.sub(r'(?<![A-Za-z0-9])/(?:home|users|mnt)/[^\s,;]+', '<local-path>', s, flags=re.I)
    return re.sub(r'\s+', ' ', s)[:MAX_LEN]


def _signature(error):
    value = _private_safe(error).casefold()
    value = re.sub(r'[-+]?\d+(?:\.\d+)?(?:e[-+]?\d+)?', '#', value)
    return value[:180]


def _rel(root, path):
    path = os.path.abspath(path)
    try:
        rel = os.path.relpath(path, root)
        if rel != '..' and not rel.startswith('..' + os.sep):
            return rel.replace('\\', '/')
    except ValueError:
        pass
    return '<external>/' + os.path.basename(path)


def _sha(path):
    if not path or not os.path.isfile(path):
        return None
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def _extract_errors(d, raw=''):
    errors = []
    for _, msg in (d or {}).get('errors', [])[:MAX_ERRORS]:
        if msg:
            errors.append(_private_safe(msg))
    if not errors and raw:
        lines = raw.splitlines()
        found = [x for x in lines if re.search(r'(?i)(\*\*\*\s*error|Abaqus Error|Traceback|Exception:|Error:|failed to launch|does not converge)', x)]
        errors = [_private_safe(x) for x in found[-MAX_ERRORS:]]
    if not errors:
        errors = ['未提取到明确报错；需检查原始日志']
    return errors[:MAX_ERRORS]


def _candidate_id(job_key, signature):
    return 'E-' + hashlib.sha256((job_key + '\n' + signature).encode('utf-8')).hexdigest()[:12]


def capture(root, cwd, job, stage, status, diagnosis=None, log_text='', verification=None, inp=None):
    """Automatically retain an observation. Never modifies approved knowledge.

    Called by abq run / script / datacheck / verify. No solver reruns are needed.
    """
    if os.getenv('ABQ_EXPERIENCE_OFF', '').strip().lower() in ('1', 'true', 'yes'):
        return None
    root, cwd = os.path.abspath(root), os.path.abspath(cwd)
    inp = inp or os.path.join(cwd, job + '.inp')
    job_key = _rel(root, os.path.join(cwd, job))
    errors = _extract_errors(diagnosis, log_text) if status == 'failed' else []
    if status == 'failed' and verification == 'FAIL' and errors == ['未提取到明确报错；需检查原始日志']:
        errors = ['abq verify 核查不通过：请核对具体核查条目与结果文件']
    event_id = 'O-' + _dt.datetime.now(_dt.timezone.utc).strftime('%Y%m%dT%H%M%S') + '-' + uuid.uuid4().hex[:8]
    event = {
        'schema_version': SCHEMA, 'id': event_id, 'created_at': _now(),
        'stage': stage, 'status': status, 'job': job, 'job_key': job_key,
        'inp_sha256': _sha(inp), 'inp_path': _rel(root, inp),
        'errors': errors, 'verify_verdict': verification,
        'evidence_files': [_rel(root, os.path.join(cwd, job + ext)) for ext in ('.inp', '.dat', '.msg', '.sta', '.verify.json')
                           if os.path.isfile(os.path.join(cwd, job + ext))],
    }
    _atomic_json(os.path.join(_location(root), 'observations', event_id + '.json'), event)
    if status == 'failed':
        signature = _signature(errors[0])
        cid = _candidate_id(job_key, signature)
        path = os.path.join(_location(root), 'candidates', cid + '.json')
        cand = _read(path)
        if cand is None:
            cand = {
                'schema_version': SCHEMA, 'id': cid, 'created_at': _now(), 'state': 'pending',
                'kind': 'error_resolution', 'job': job, 'job_key': job_key, 'error_signature': signature,
                'sample_errors': errors, 'failure_ids': [], 'resolution_ids': [],
                'proposed_cause': '', 'proposed_fix': '', 'scope': '', 'match_literal': '',
                'evidence_note': '', 'reviewer': '', 'reviewed_at': '',
                'trust': 'unverified', 'related_input_hashes': [],
            }
        if cand.get('state') not in ('approved', 'rejected'):
            if event_id not in cand['failure_ids']:
                cand['failure_ids'].append(event_id)
            if event['inp_sha256'] and event['inp_sha256'] not in cand['related_input_hashes']:
                cand['related_input_hashes'].append(event['inp_sha256'])
            _atomic_json(path, cand)
        return {'id': event_id, 'candidate': cid, 'status': status}
    if status in ('completed', 'verified'):
        for cand in _items(root, 'candidates'):
            if cand.get('state') != 'pending' or cand.get('job_key') != job_key:
                continue
            path = os.path.join(_location(root), 'candidates', cand['id'] + '.json')
            if event_id not in cand.get('resolution_ids', []):
                cand.setdefault('resolution_ids', []).append(event_id)
            cand['latest_resolution_verdict'] = verification or cand.get('latest_resolution_verdict')
            cand['latest_resolution_input_hash'] = event['inp_sha256']
            cand['latest_resolution_at'] = event['created_at']
            # Evidence of chronological association, NOT evidence of root cause.
            _atomic_json(path, cand)
        # Completed, checked single-model tasks may also yield transferable modeling
        # patterns; their content is deliberately blank until domain review.
        if status == 'verified' and str(verification or '').startswith('PASS') and '/batch/' not in job_key.replace('\\', '/').lower():
            mid = 'M-' + hashlib.sha256((job_key + '\n' + str(event['inp_sha256'])).encode('utf-8')).hexdigest()[:12]
            mpath = os.path.join(_location(root), 'candidates', mid + '.json')
            model = _read(mpath)
            if model is None:
                model = {
                    'schema_version': SCHEMA, 'id': mid, 'created_at': _now(),
                    'state': 'pending', 'kind': 'modeling_pattern', 'topic': '已完成模型：' + job,
                    'job': job, 'job_key': job_key, 'error_signature': '',
                    'sample_errors': [], 'failure_ids': [], 'resolution_ids': [event_id],
                    'latest_resolution_verdict': verification, 'latest_resolution_input_hash': event['inp_sha256'],
                    'proposed_cause': '', 'proposed_fix': '', 'scope': '', 'match_literal': '',
                    'evidence_note': '', 'reviewer': '', 'reviewed_at': '', 'trust': 'unverified',
                    'related_input_hashes': [event['inp_sha256']],
                }
            elif model.get('state') == 'pending' and event_id not in model['resolution_ids']:
                model['resolution_ids'].append(event_id)
            if model.get('state') == 'pending':
                _atomic_json(mpath, model)
    return {'id': event_id, 'status': status}


def _candidate(root, item_id):
    path = os.path.join(_location(root), 'candidates', item_id + '.json')
    doc = _read(path)
    if doc is None:
        raise ValueError('找不到经验编号 ' + item_id)
    return path, doc


def annotate(root, item_id, cause, fix, scope, match='', evidence='', topic=''):
    path, doc = _candidate(root, item_id)
    if doc.get('state') != 'pending':
        raise ValueError('该条已审核/拒绝，不能覆盖；需要重新建立条目')
    if len(cause.strip()) < 8 or len(fix.strip()) < 8 or len(scope.strip()) < 4:
        raise ValueError('根因、修复动作与适用条件必须具体，不能只写“重新运行”')
    literal = match.strip()
    if doc.get('kind') == 'modeling_pattern' and literal:
        raise ValueError('成功建模经验不作为错误匹配规则；请不要添加 --match')
    if literal and (len(literal) < 9 or len(literal) > 160 or literal.casefold() in ('abaqus error', 'error in job', 'analysis not completed')):
        raise ValueError('匹配词必须是9-160字符的独特报错片段，不能使用泛泛的 ERROR 词')
    doc.update(proposed_cause=cause.strip(), proposed_fix=fix.strip(), scope=scope.strip(),
               match_literal=literal, evidence_note=evidence.strip(),
               topic=topic.strip() or doc.get('topic', ''))
    _atomic_json(path, doc)
    return doc


def approve(root, item_id, reviewer, evidence='', physically_checked=False):
    path, doc = _candidate(root, item_id)
    if doc.get('state') != 'pending':
        raise ValueError('只能审核待确认的经验')
    if not reviewer.strip() or not doc.get('proposed_cause') or not doc.get('proposed_fix') or not doc.get('scope'):
        raise ValueError('需要审核人，并先 annotate 填写根因、修复方法、适用条件')
    if evidence.strip():
        doc['evidence_note'] = evidence.strip()
    if not doc.get('evidence_note'):
        raise ValueError('必须记录可核查的修复证据（至少写明对应作业、检查或对照结果）')
    # A = reviewer additionally attests to independent physics checking; B = solver verified;
    # C = only reviewer assertion, retained for reference but NOT injected into automatic hints.
    verdict = str(doc.get('latest_resolution_verdict') or '')
    if physically_checked and not doc.get('resolution_ids'):
        raise ValueError('标记独立物理验证前至少要有一条完成/验证记录')
    if physically_checked and verdict.startswith('PASS'):
        trust = 'A'
    elif verdict.startswith('PASS'):
        trust = 'B'
    else:
        trust = 'C'
    doc.update(state='approved', trust=trust, reviewer=reviewer.strip(), reviewed_at=_now(),
               physical_check_attested=bool(physically_checked))
    _atomic_json(path, doc)
    _atomic_json(os.path.join(_location(root), 'approved', item_id + '.json'), doc)
    # Curated, reviewer-approved knowledge is versionable/portable; raw observations
    # remain local and excluded from Git. No model/ODB/raw logs are copied.
    _atomic_json(os.path.join(_knowledge_location(root), item_id + '.json'), doc)
    return doc


def reject(root, item_id, reason):
    path, doc = _candidate(root, item_id)
    if doc.get('state') != 'pending':
        raise ValueError('只能拒绝待确认的条目')
    if not reason.strip():
        raise ValueError('需要拒绝原因')
    doc.update(state='rejected', rejection_reason=reason.strip(), reviewed_at=_now())
    _atomic_json(path, doc)
    return doc


def find(root, query, include_pending=False, limit=12):
    """Deterministic keyword search. Only reviewed entries are normative knowledge."""
    candidates = {x['id']: x for x in _items(root, 'approved')}
    candidates.update({x['id']: x for x in _knowledge_items(root)})
    candidates = list(candidates.values())
    if include_pending:
        candidates += [x for x in _items(root, 'candidates') if x.get('state') == 'pending']
    words = [x.casefold() for x in re.split(r'[\s,，、;；]+', query.strip()) if x]
    ranked = []
    for d in candidates:
        searchable = ' '.join(str(d.get(k, '')) for k in ('sample_errors', 'error_signature', 'proposed_cause', 'proposed_fix', 'scope', 'match_literal', 'topic')).casefold()
        score = sum(4 if w in str(d.get('error_signature', '')).casefold() else 1 for w in words if w in searchable)
        if not words or score > 0:
            ranked.append((score, d))
    return [d for _, d in sorted(ranked, key=lambda p: (p[0], p[1].get('created_at', '')), reverse=True)[:limit]]


def approved_hints(root):
    """Only approved B/A records with a reviewer-chosen *literal* diagnostic key."""
    hints = []
    indexed = {x['id']: x for x in _items(root, 'approved')}
    indexed.update({x['id']: x for x in _knowledge_items(root)})
    for d in indexed.values():
        literal = d.get('match_literal', '')
        if d.get('kind') != 'error_resolution' or d.get('trust') not in ('A', 'B') or not literal:
            continue
        hints.append({'pattern': re.escape(literal),
                      'hint': '[经验库 %s / 证据等级%s] %s；建议：%s；适用条件：%s。请先核对当前模型，勿直接套用。' % (
                          d['id'], d['trust'], d['proposed_cause'], d['proposed_fix'], d['scope'])})
    return hints


def _print_record(d, full=False):
    preview = (d.get('sample_errors') or [d.get('topic', '')])[0][:100]
    print('%s [%s/%s] %s | %s' % (d['id'], d.get('state', '?'), d.get('trust', '?'),
                                d.get('job', '?'), preview))
    if full:
        for k in ('created_at', 'kind', 'topic', 'sample_errors', 'failure_ids', 'resolution_ids',
                  'latest_resolution_verdict', 'proposed_cause', 'proposed_fix', 'scope',
                  'match_literal', 'evidence_note', 'reviewer', 'trust', 'rejection_reason'):
            if k in d:
                print('  %s: %s' % (k, d[k]))



def _matches_jobs(record, jobs):
    if not jobs:
        return True
    hay = (str(record.get('job', '')) + ' ' + str(record.get('job_key', ''))).casefold()
    return any(str(job).casefold() in hay for job in jobs if str(job).strip())


def _within_days(record, since_days):
    if since_days is None:
        return True
    stamp = record.get('created_at') or record.get('latest_resolution_at') or ''
    try:
        dt = _dt.datetime.fromisoformat(str(stamp).replace('Z', '+00:00'))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=_dt.timezone.utc)
        cutoff = _dt.datetime.now(_dt.timezone.utc) - _dt.timedelta(days=max(0, since_days))
        return dt >= cutoff
    except (TypeError, ValueError):
        return False


def build_review_bundle(root, since_days=30, jobs=None, max_events=120, max_candidates=60):
    """Build a compact local evidence bundle. This function never calls an LLM.

    The DSH Skill must combine this local execution evidence with the full
    conversation context available to the agent after the user explicitly says
    '总结经验'. Raw logs, ODBs, credentials and full model files are not copied.
    """
    jobs = [str(x).strip() for x in (jobs or []) if str(x).strip()]
    observations_all = [d for d in _items(root, 'observations')
                        if _within_days(d, since_days) and _matches_jobs(d, jobs)]
    candidates_all = [d for d in _items(root, 'candidates')
                      if d.get('state') == 'pending'
                      and _within_days(d, since_days)
                      and _matches_jobs(d, jobs)]
    # Keep chronology for the model while bounding prompt size.
    observations_all = sorted(observations_all, key=lambda d: d.get('created_at', ''))
    candidates_all = sorted(candidates_all, key=lambda d: d.get('created_at', ''))
    observations = observations_all[-max_events:] if max_events else []
    candidates = candidates_all[-max_candidates:] if max_candidates else []
    def compact_event(d):
        return {k: d.get(k) for k in (
            'id', 'created_at', 'stage', 'status', 'job', 'job_key',
            'inp_sha256', 'inp_path', 'errors', 'verify_verdict', 'evidence_files'
        ) if k in d}
    def compact_candidate(d):
        return {k: d.get(k) for k in (
            'id', 'created_at', 'state', 'kind', 'topic', 'job', 'job_key',
            'error_signature', 'sample_errors', 'failure_ids', 'resolution_ids',
            'latest_resolution_verdict', 'latest_resolution_input_hash',
            'proposed_cause', 'proposed_fix', 'scope', 'match_literal', 'evidence_note'
        ) if k in d}
    approved = {x.get('id') for x in _items(root, 'approved')}
    approved.update(x.get('id') for x in _knowledge_items(root))
    bundle = {
        'schema_version': 1,
        'generated_at': _now(),
        'scope': {
            'source': 'local_abq_execution_records_only',
            'conversation_context_required': True,
            'since_days': since_days,
            'job_filters': jobs,
            'note': 'Combine with the entire current conversation context available to DSH. This bundle is not a transcript and does not contain full logs, ODBs, or model files.'
        },
        'counts': {
            'observations_total': len(observations_all),
            'observations_included': len(observations),
            'observations_truncated': max(0, len(observations_all) - len(observations)),
            'pending_candidates_total': len(candidates_all),
            'pending_candidates_included': len(candidates),
            'pending_candidates_truncated': max(0, len(candidates_all) - len(candidates)),
            'approved_knowledge_count': len(approved),
            'observation_limit': max_events,
            'candidate_limit': max_candidates
        },
        'observations': [compact_event(x) for x in observations],
        'pending_candidates': [compact_candidate(x) for x in candidates]
    }
    return bundle


def create_candidate(root, kind, topic, source_note='', job=''):
    """Create a pending candidate from a conversation-level review, never approve it."""
    allowed = ('error_resolution', 'modeling_pattern', 'workflow_pattern',
               'parameter_rule', 'postprocess_pattern')
    if kind not in allowed:
        raise ValueError('kind必须是：' + ', '.join(allowed))
    if len(str(topic).strip()) < 4:
        raise ValueError('经验标题至少需要4个字符')
    job = str(job or '').strip()
    job_key = ''
    resolution_ids = []
    latest_verdict = ''
    if job:
        matches = [x for x in _items(root, 'observations')
                   if str(x.get('job', '')).casefold() == job.casefold()
                   or str(x.get('job_key', '')).casefold().endswith(('/' + job.casefold(), '\\' + job.casefold()))]
        matches.sort(key=lambda d: d.get('created_at', ''))
        if matches:
            job_key = matches[-1].get('job_key', '')
            verified = [x for x in matches if x.get('status') == 'verified'
                        and str(x.get('verify_verdict') or '').startswith('PASS')]
            if verified:
                resolution_ids = [verified[-1]['id']]
                latest_verdict = verified[-1].get('verify_verdict', '')
    seed = '\n'.join((kind, topic.strip(), job_key, _now(), uuid.uuid4().hex))
    item_id = 'K-' + hashlib.sha256(seed.encode('utf-8')).hexdigest()[:12]
    doc = {
        'schema_version': SCHEMA, 'id': item_id, 'created_at': _now(),
        'state': 'pending', 'kind': kind, 'topic': topic.strip(),
        'source_note': _private_safe(source_note), 'job': job, 'job_key': job_key,
        'error_signature': '', 'sample_errors': [], 'failure_ids': [],
        'resolution_ids': resolution_ids, 'latest_resolution_verdict': latest_verdict,
        'proposed_cause': '', 'proposed_fix': '', 'scope': '', 'match_literal': '',
        'evidence_note': _private_safe(source_note), 'reviewer': '', 'reviewed_at': '',
        'trust': 'unverified', 'related_input_hashes': []
    }
    _atomic_json(os.path.join(_location(root), 'candidates', item_id + '.json'), doc)
    return doc


def write_review_bundle(root, since_days=30, jobs=None, max_events=120, max_candidates=60, out=''):
    bundle = build_review_bundle(root, since_days, jobs, max_events, max_candidates)
    if not out:
        stamp = _dt.datetime.now().strftime('%Y%m%d-%H%M%S')
        out = os.path.join(_location(root), 'reviews', 'review-bundle-' + stamp + '.json')
    elif not os.path.isabs(out):
        out = os.path.join(root, out)
    _atomic_json(out, bundle)
    return out, bundle

def cli(argv, root):
    p = argparse.ArgumentParser(prog='abq learn', description='本地自动记录；用户触发“总结经验”后集中复盘、审核入库与知识复用')
    sub = p.add_subparsers(dest='action', required=True)
    sub.add_parser('status', help='观察、待确认、已审核条目数量')
    x = sub.add_parser('pending', help='列出未经审核的报错经验'); x.add_argument('--max', type=int, default=20)
    x = sub.add_parser('search', help='检索经审核的经验'); x.add_argument('query', nargs='*'); x.add_argument('--pending', action='store_true')
    x = sub.add_parser('show', help='查看经验及证据'); x.add_argument('id')
    x = sub.add_parser('annotate', help='补充根因、修复操作和适用范围（不直接入库）')
    x.add_argument('id'); x.add_argument('--cause', required=True); x.add_argument('--fix', required=True)
    x.add_argument('--scope', required=True); x.add_argument('--topic', default='', help='成功模型经验的标题（可选）'); x.add_argument('--match', default='', help='用于自动提示的独特原文片段，纯文本而非正则')
    x.add_argument('--evidence', default='')
    x = sub.add_parser('approve', help='人工审查确认后入库')
    x.add_argument('id'); x.add_argument('--reviewer', required=True); x.add_argument('--evidence', default='')
    x.add_argument('--physical-check', action='store_true', help='审核人另已做独立物理核查')
    x = sub.add_parser('reject', help='拒绝错误经验'); x.add_argument('id'); x.add_argument('--reason', required=True)
    x = sub.add_parser('capture', help='对既有作业手动回填错误/验证记录')
    x.add_argument('job'); x.add_argument('--stage', choices=('run', 'datacheck', 'verify'), default='run')
    x = sub.add_parser('review-bundle', help='在用户触发“总结经验”后生成精简本地证据包；不调用LLM')
    x.add_argument('--since-days', type=int, default=30, help='默认最近30天；使用--all表示不限制时间')
    x.add_argument('--all', action='store_true', help='包含全部本地观察记录')
    x.add_argument('--job', action='append', default=[], help='按作业名/路径过滤，可重复指定')
    x.add_argument('--max-events', type=int, default=120)
    x.add_argument('--max-candidates', type=int, default=60)
    x.add_argument('--out', default='', help='输出JSON路径；默认写入.abq/experience/reviews/')
    x = sub.add_parser('propose', help='从对话复盘创建待审核经验候选，不会自动入库')
    x.add_argument('--kind', required=True, choices=('error_resolution','modeling_pattern','workflow_pattern','parameter_rule','postprocess_pattern'))
    x.add_argument('--topic', required=True); x.add_argument('--source-note', default=''); x.add_argument('--job', default='')
    a = p.parse_args(argv)
    if a.action == 'status':
        for key, folder in [('观察记录', 'observations'), ('待确认经验', 'candidates'), ('已审核知识', 'approved')]:
            records = _items(root, folder)
            if key == '待确认经验':
                records = [d for d in records if d.get('state') == 'pending']
            print('%s：%d' % (key, len(records)))
        print('目录：' + _location(root))
    elif a.action == 'pending':
        for d in [x for x in _items(root, 'candidates') if x.get('state') == 'pending'][:max(0, a.max)]:
            _print_record(d)
    elif a.action == 'search':
        for d in find(root, ' '.join(a.query), a.pending):
            _print_record(d, full=True)
    elif a.action == 'show':
        doc = (_read(os.path.join(_knowledge_location(root), a.id + '.json'))
               or _read(os.path.join(_location(root), 'approved', a.id + '.json'))
               or _candidate(root, a.id)[1])
        _print_record(doc, full=True)
    elif a.action == 'annotate':
        _print_record(annotate(root, a.id, a.cause, a.fix, a.scope, a.match, a.evidence, a.topic), full=True)
    elif a.action == 'approve':
        doc = approve(root, a.id, a.reviewer, a.evidence, a.physical_check)
        _print_record(doc, full=True)
        if doc['trust'] == 'C':
            print('注意：缺少成功验证记录，仅可供手动参考，不会自动注入报错提示。')
    elif a.action == 'reject':
        _print_record(reject(root, a.id, a.reason), full=True)
    elif a.action == 'review-bundle':
        if a.since_days < 0 or a.max_events < 0 or a.max_candidates < 0:
            raise ValueError('--since-days/--max-events/--max-candidates不能为负数')
        out, bundle = write_review_bundle(root, None if a.all else a.since_days, a.job,
                                          a.max_events, a.max_candidates, a.out)
        print('本地证据包：' + os.path.abspath(out))
        print('观察记录：%d；待审核候选：%d；已审核知识总数：%d' % (
            bundle['counts']['observations_included'], bundle['counts']['pending_candidates_included'],
            bundle['counts']['approved_knowledge_count']))
        print('说明：该文件不是对话记录；DSH必须同时总结当前对话中可见的全部工程任务。')
    elif a.action == 'propose':
        doc = create_candidate(root, a.kind, a.topic, a.source_note, a.job)
        _print_record(doc, full=True)
        print('该条仅为待审核候选；完成 annotate 并经用户明确批准后才会入库。')
    elif a.action == 'capture':
        import abq_diag
        jobfile = os.path.abspath(a.job)
        if jobfile.lower().endswith('.inp'):
            jobfile = jobfile[:-4]
        cwd, job = os.path.dirname(jobfile), os.path.basename(jobfile)
        d = abq_diag.diagnose(cwd, job)
        verification = _read(os.path.join(cwd, job + '.verify.json')) or {}
        if a.stage == 'verify':
            import abq_verify
            status = abq_verify.observation(verification.get('verdict'))
        else:
            status = 'completed' if d['state'] == 'completed' else 'failed'
        print(capture(root, cwd, job, a.stage, status, d, verification=verification.get('verdict')))
    return 0


if __name__ == '__main__':
    sys.exit(cli(sys.argv[1:], os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
