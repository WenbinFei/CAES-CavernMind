# -*- coding: utf-8 -*-
"""Abaqus Python：只读取当前工况 LOAD 末帧内壁两端的径向位移。"""
from __future__ import print_function
import hashlib
import json
import math
import os
import re
import sys


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def read(path):
    with open(path, 'rb') as stream:
        return json.loads(stream.read().decode('utf-8'))


def measure(odb, m):
    inst, = list(odb.rootAssembly.instances.values())
    frame = odb.steps['LOAD'].frames[-1]
    if not abs(frame.frameValue - 1.0) < 1e-6:
        raise ValueError('LOAD incomplete')
    a, b = m['a_m'], m['b_m']
    if not (0 < a < b and abs(b - a - m['thickness_m']) < 1e-9):
        raise ValueError('invalid radii')
    # 核对两端和外壁，防止误用基线几何或其他工况的结果。
    top = 1 + m['nth']
    for label, x, y in [(1, a, 0), (top, 0, a), (1 + m['nr'] * top, b, 0)]:
        xy = inst.getNodeFromLabel(label).coordinates
        if not math.hypot(xy[0] - x, xy[1] - y) < 1e-6:
            raise ValueError('wrong ring geometry')
    u = {}
    for v in frame.fieldOutputs['U'].getSubset(region=inst).values:
        n = v.nodeLabel
        if n in (1, top):
            if n in u:
                raise ValueError('duplicate U at inner wall')
            u[n] = 1000.0 * float(v.data[0 if n == 1 else 1])
    # 平面应变、外壁自由，参考解取在内壁节点，不是第一层积分点。
    nu = m['nu']
    ref = (1000.0 * m['pressure_Pa'] * a * (1 + nu) / m['E_Pa'] *
           (b * b + (1 - 2 * nu) * a * a) / (b * b - a * a))
    return dict(thickness_m=m['thickness_m'], inner_x_mm=u[1], inner_y_mm=u[top],
                lame_mm=ref, x_error_pct=100 * (u[1] - ref) / ref,
                y_error_pct=100 * (u[top] - ref) / ref, frame_time=frame.frameValue)


def main(job):
    from odbAccess import openOdb
    if not re.match(r'^[A-Za-z][A-Za-z0-9_]{0,79}\Z', job):
        raise ValueError('invalid JOB')
    path = job + '.odb'
    target = job + '_response.json'
    if os.path.exists(target) or os.path.exists(job + '.lck'):
        raise ValueError('output already exists or job locked')
    meta = read(job + '_meta.json')
    run = read(job + '.runinfo.json')
    if (job != meta['job'] or job != run['job'] or run['solver_exit'] != 0 or run['timed_out']
            or meta['inp_sha256'] != run['inpSha256'] or digest(job + '.inp') != run['inpSha256']
            or digest(path) != run['odb_sha256']):
        raise ValueError('job or run fingerprint mismatch')
    odb = openOdb(path=path, readOnly=True)
    try:
        result = measure(odb, meta)
    finally:
        odb.close()
    payload = json.dumps(result, allow_nan=False, indent=2, sort_keys=True)
    with open(target, 'w') as stream:
        stream.write(payload + '\n')
    print(job, run['run_id'], 'LOAD', target)


if __name__ == '__main__':
    main(sys.argv[1])
