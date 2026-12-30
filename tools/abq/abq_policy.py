"""单作业和批次共用工程师配置。只读取，不建立审批或改写授权。"""
import os
from pathlib import Path

from abq_verify import read


DEFAULTS = {'max_cpus_per_job': 4, 'max_parallel_jobs': 8}


def limits(root):
    path = Path(root) / '.abq' / 'config.json'
    try:
        doc = read(path)
    except (OSError, ValueError) as exc:
        raise ValueError('无法确认工作区人工审批配置 %s：%s' % (path, exc)) from exc
    if doc.get('gate') != 'human' or os.environ.get('ABQ_GATE', 'human').lower() != 'human':
        raise ValueError('必须启用人工审批；请工程师核对 .abq/config.json 与 ABQ_GATE。')
    values = doc.get('resources', {})
    if (not isinstance(values, dict) or set(values) - set(DEFAULTS) or
            any(type(n) is not int or n < 1 for n in values.values())):
        raise ValueError('resources 仅接受正整数 max_cpus_per_job、max_parallel_jobs。')
    return dict(DEFAULTS, **values)


def validate(policy, cpus, jobs=1):
    for value, key, label in ((cpus, 'max_cpus_per_job', '每作业核数'),
                              (jobs, 'max_parallel_jobs', '并发链数')):
        if type(value) is not int or not 1 <= value <= policy[key]:
            raise ValueError('%s须为 1..%d，超出范围需工程师核对授权。' % (label, policy[key]))
