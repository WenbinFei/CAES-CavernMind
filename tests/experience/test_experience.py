#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Safe smoke/regression tests, no Abaqus license or solver required."""
import json
import os
import sys
import tempfile
from pathlib import Path

ABQ_DIR = Path(__file__).resolve().parents[2] / 'tools' / 'abq'
sys.path.insert(0, str(ABQ_DIR))
import abq_experience as E


def test_failure_retry_approve():
    with tempfile.TemporaryDirectory(prefix='abq-experience-') as tmp:
        root = Path(tmp)
        jobdir = root / 'work' / 'caes'
        jobdir.mkdir(parents=True)
        inp = jobdir / 'underground.inp'
        inp.write_text('*HEADING\n** failed input\n', encoding='utf-8')
        failure = {'errors': [(1, 'THE ASSEMBLY NODE SET ENDSET HAS NOT BEEN DEFINED IN THE CURRENT MODEL')]}
        e1 = E.capture(str(root), str(jobdir), 'underground', 'run', 'failed', failure)
        assert e1['candidate'].startswith('E-')
        cand_id = e1['candidate']
        assert len(E._items(str(root), 'candidates')) == 1
        # Repeated failure aggregates into the same candidate, not second diagnosis.
        E.capture(str(root), str(jobdir), 'underground', 'run', 'failed', failure)
        assert len(E._items(str(root), 'candidates')) == 1
        assert len(E._candidate(str(root), cand_id)[1]['failure_ids']) == 2
        assert E.approved_hints(str(root)) == []
        assert E.find(str(root), 'assembly') == []  # unapproved records are not learned knowledge
        # Successful re-run is a chronology, not a root-cause inference.
        inp.write_text('*HEADING\n** corrected input\n', encoding='utf-8')
        e2 = E.capture(str(root), str(jobdir), 'underground', 'run', 'verified', {}, verification='PASS')
        assert e1['id'] != e2['id']
        entry = E._candidate(str(root), cand_id)[1]
        assert entry['latest_resolution_verdict'] == 'PASS'
        assert entry['proposed_cause'] == ''
        # Human diagnosis then explicit approval.
        E.annotate(str(root), cand_id,
                   '装配级集合名未定义；脚本引用了不存在的集合',
                   '将边界条件引用改为真实装配级集合后重跑，并确认约束不变',
                   '适用于Abaqus装配中的节点集合引用错误；不适用于接触不收敛',
                   match='THE ASSEMBLY NODE SET ENDSET HAS NOT BEEN DEFINED',
                   evidence='underground.inp前后对照、underground.verify.json记录PASS')
        approved = E.approve(str(root), cand_id, reviewer='engineer', physically_checked=False)
        assert approved['trust'] == 'B'
        assert approved['state'] == 'approved'
        assert len(E.approved_hints(str(root))) == 1
        assert (root / 'knowledge' / 'experiences' / (cand_id+'.json')).is_file()
        assert '装配级集合' in E.find(str(root), 'assembly')[0]['proposed_cause']
        assert not E.find(str(root), 'contact')  # no blind match unrelated cases
        assert E._sha(str(inp)) == E._candidate(str(root), cand_id)[1]['latest_resolution_input_hash']


def test_unverified_never_auto_injected():
    with tempfile.TemporaryDirectory(prefix='abq-experience-') as tmp:
        root = Path(tmp); jobdir = root/'models'; jobdir.mkdir()
        (jobdir/'bad.inp').write_text('*HEADING\n', encoding='utf-8')
        entry = E.capture(str(root), str(jobdir), 'bad', 'datacheck', 'failed',
                          {'errors': [(1, 'ZERO PIVOT DETECTED AT NODE 123')]})
        cid = entry['candidate']
        E.annotate(str(root), cid, '可能存在没有约束的刚体自由度',
                   '检查节点集合和刚体模态，明确后设置正确约束',
                   '平面应变模型的边界条件排查', match='ZERO PIVOT DETECTED',
                   evidence='尚未得到验证结果，仅作警告')
        d = E.approve(str(root), cid, reviewer='engineer')
        assert d['trust'] == 'C'
        assert E.approved_hints(str(root)) == []


def test_reject_and_redaction():
    with tempfile.TemporaryDirectory(prefix='abq-experience-') as tmp:
        root = Path(tmp); jobdir = root/'model'; jobdir.mkdir()
        source = 'Abaqus Error: password=superSecret detected at C:\\Users\\Alice\\Private\\job.inp'
        d = E.capture(str(root), str(jobdir), 'x', 'script', 'failed', log_text=source)
        item = E._candidate(str(root), d['candidate'])[1]
        assert 'superSecret' not in str(item)
        assert 'Alice' not in str(item)
        assert E.reject(str(root), d['candidate'], '不能明确根因')['state'] == 'rejected'



def test_success_case_candidates_and_batch_suppression():
    with tempfile.TemporaryDirectory(prefix='abq-experience-') as tmp:
        root = Path(tmp)
        model = root / 'work' / 'new_tunnel'
        model.mkdir(parents=True)
        (model / 'tunnel.inp').write_text('*HEADING\n', encoding='utf-8')
        E.capture(str(root), str(model), 'tunnel', 'run', 'verified', {}, verification='PASS')
        fresh = [x for x in E._items(str(root), 'candidates') if x.get('kind') == 'modeling_pattern']
        assert len(fresh) == 1 and fresh[0]['id'].startswith('M-')
        cid = fresh[0]['id']
        E.annotate(str(root), cid, '含不规则断面的复杂几何分区需求',
                   '先建立各区拓扑，再按边界一致的分区策略选择网格',
                   '只适用于本模型相同拓扑类型，接触与材料需要另核查', topic='不规则断面隧道建模',
                   evidence='作业tunnel及其独立审核报告')
        assert E.approve(str(root), cid, reviewer='engineer')['trust'] == 'B'
        assert E.approved_hints(str(root)) == []  # success patterns never become error regex hints
        assert len(E.find(str(root), '不规则断面')) == 1
        variant = root / 'work' / 'batch' / 'B01'
        variant.mkdir(parents=True)
        (variant / 'b01.inp').write_text('*HEADING\n', encoding='utf-8')
        E.capture(str(root), str(variant), 'b01', 'run', 'verified', {}, verification='PASS')
        assert len([x for x in E._items(str(root), 'candidates') if x.get('kind') == 'modeling_pattern']) == 1


def test_no_writes_when_disabled():
    with tempfile.TemporaryDirectory(prefix='abq-experience-') as tmp:
        old = os.environ.get('ABQ_EXPERIENCE_OFF')
        try:
            os.environ['ABQ_EXPERIENCE_OFF'] = '1'
            assert E.capture(tmp, tmp, 'x', 'run', 'failed') is None
            assert not (Path(tmp)/'.abq'/'experience').exists()
        finally:
            if old is None: os.environ.pop('ABQ_EXPERIENCE_OFF', None)
            else: os.environ['ABQ_EXPERIENCE_OFF'] = old


def test_input_validation():
    with tempfile.TemporaryDirectory(prefix='abq-experience-') as tmp:
        root = Path(tmp)
        event = E.capture(str(root), str(root), 'job', 'run', 'failed',
                          {'errors': [(1, 'Abaqus Error: Model input has a problem')]})
        cid = event['candidate']
        try:
            E.approve(str(root), cid, 'engineer')
            assert False, 'Approval must require cause/fix/scope'
        except ValueError:
            pass
        try:
            E.annotate(str(root), cid, 'Abaqus模型关键参数不一致导致错误', '通过参数检查纠正相关设置',
                       '压气储能洞室', match='ERROR')
            assert False, 'A generic pattern must not be allowed'
        except ValueError:
            pass


def test_review_bundle_is_local_and_bounded():
    with tempfile.TemporaryDirectory(prefix='abq-experience-') as tmp:
        root = Path(tmp)
        jobdir = root / 'work' / 'caes'
        jobdir.mkdir(parents=True)
        (jobdir / 'caes.inp').write_text('*HEADING\n', encoding='utf-8')
        E.capture(str(root), str(jobdir), 'caes', 'run', 'failed',
                  {'errors': [(1, 'ZERO PIVOT DETECTED AT NODE 10')]})
        bundle = E.build_review_bundle(str(root), since_days=30, jobs=['caes'])
        assert bundle['scope']['conversation_context_required'] is True
        assert bundle['counts']['observations_included'] == 1
        assert bundle['counts']['pending_candidates_included'] == 1
        assert 'full logs' in bundle['scope']['note']
        assert 'ZERO PIVOT' in str(bundle['observations'])
        assert 'password=' not in json.dumps(bundle).lower()
        assert E.build_review_bundle(str(root), jobs=['different'])['counts']['observations_included'] == 0
        path, written = E.write_review_bundle(str(root), jobs=['caes'])
        assert Path(path).is_file() and written['counts']['observations_included'] == 1


def test_conversation_proposal_requires_review():
    with tempfile.TemporaryDirectory(prefix='abq-experience-') as tmp:
        root = Path(tmp)
        doc = E.create_candidate(str(root), 'workflow_pattern', '多INP热-力顺序耦合流程',
                                 '当前对话归纳：先传热后力学，逐阶段检查上游结果引用')
        assert doc['id'].startswith('K-') and doc['state'] == 'pending'
        assert E.approved_hints(str(root)) == []
        E.annotate(str(root), doc['id'], '多INP模型存在阶段依赖和结果映射风险',
                   '按阶段建立上游输出与下游输入映射并逐一核查',
                   '适用于多INP顺序耦合任务；需核对实例及集合映射',
                   evidence='来自当前对话复盘，待独立工程算例验证')
        approved = E.approve(str(root), doc['id'], reviewer='engineer')
        assert approved['trust'] == 'C'
        assert E.approved_hints(str(root)) == []
        assert len(E.find(str(root), '多INP')) == 1


if __name__ == '__main__':
    test_failure_retry_approve()
    test_unverified_never_auto_injected()
    test_reject_and_redaction()
    test_success_case_candidates_and_batch_suppression()
    test_no_writes_when_disabled()
    test_input_validation()
    test_review_bundle_is_local_and_bounded()
    test_conversation_proposal_requires_review()
    print('PASS: 8 groups - local observation, review bundle, conversation proposals, evidence-gated approval, redaction, safe disable, validation')
