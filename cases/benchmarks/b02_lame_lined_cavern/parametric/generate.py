"""系统 Python：每个变体一个进程，复用上一级任务副本的 B02 细网格生成器。"""
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re


def main():
    params = json.loads(os.environ['ABQ_PARAMS'])
    job = params['JOB']
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,79}', job):
        raise ValueError('invalid JOB')
    t = float(params['LINING_T'])
    if not math.isfinite(t) or t <= 0:
        raise ValueError('LINING_T must be positive and finite (m)')
    here = Path.cwd().resolve()
    src = Path(__file__).resolve().parents[1] / 'gen_b02_ring.py'
    if here != Path(params['ABQ_VARIANT_DIR']).resolve() or src.parent not in here.parents:
        raise ValueError('use a separate variant folder under the task copy')
    if here == src.parent / 'parametric' or any(here.glob(job + '.*')) or (here / (job + '_meta.json')).exists():
        raise FileExistsError('use an empty variant directory or a new job name')
    spec = importlib.util.spec_from_file_location('b02_fine', src)
    ring = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ring)
    if job.lower() == ring.JOB.lower():
        raise ValueError('baseline name is reserved')
    ring.JOB, ring.HERE, ring.B = job, str(here), ring.A + t
    ring.main()
    meta = here / (job + '_meta.json')
    data = json.loads(meta.read_text(encoding='utf8'))
    data.update(thickness_m=t, tag=params['ABQ_TAG'],
                inp_sha256=hashlib.sha256((here / (job + '.inp')).read_bytes()).hexdigest(),
                generator_sha256=hashlib.sha256(src.read_bytes()).hexdigest())
    meta.write_text(json.dumps(data, indent=2) + '\n', encoding='utf8')


if __name__ == '__main__':
    main()
