# -*- coding: utf-8 -*-
"""Mesh type and quality verdict for the INP preview / abq check.

The primary output is a verdict ("网格正常" / "网格不正常" with locatable
issues), not raw metrics.  Raw metrics are kept in the dict for advanced use.

2D continuum: area, aspect ratio, min interior angle.
3D continuum: volume (basic), aspect ratio.
Beams/shells/membranes: counted, quality not evaluated.
"""
from __future__ import print_function

import math

CAP = 200000  # elements examined per preview; larger models are sampled
ASPECT_LIMIT = 5.0
ANGLE_LIMIT = 15.0


def _node_xyz(mesh, n):
    i = 3 * n
    return mesh.xyz[i], mesh.xyz[i + 1], mesh.xyz[i + 2]


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _norm(a):
    return math.sqrt(_dot(a, a))


def _tet_vol(a, b, c, d):
    return _dot(_sub(b, a), _cross(_sub(c, a), _sub(d, a))) / 6.0


def _quad_area(xy):
    s = 0.0
    for k in range(4):
        x1, y1 = xy[k]
        x2, y2 = xy[(k + 1) % 4]
        s += x1 * y2 - x2 * y1
    return 0.5 * s


def _angles(points):
    out = []
    n = len(points)
    for k in range(n):
        a = points[k]
        b = points[(k - 1) % n]
        c = points[(k + 1) % n]
        v1 = (b[0] - a[0], b[1] - a[1])
        v2 = (c[0] - a[0], c[1] - a[1])
        n1 = math.hypot(*v1)
        n2 = math.hypot(*v2)
        if n1 > 1e-15 and n2 > 1e-15:
            out.append(math.degrees(math.acos(max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2))))))
    return out


def _family(t):
    t = t.upper()
    if t.startswith(('CPE', 'CPS', 'CAX')):
        return '2d'
    if t.startswith('C3D'):
        return '3d'
    if t.startswith(('S', 'M3D', 'R3D', 'B', 'T3D', 'T2D', 'CONN')):
        return 'structural'
    return 'other'


def _where(model, e):
    """element label + instance/part + centroid, for a locatable message."""
    m = model.mesh
    lab = e + 1
    try:
        if e < len(m.e_label) and m.e_label[e]:
            lab = int(m.e_label[e])
    except Exception:
        pass
    inst = ''
    try:
        idx = int(m.e_inst[e])
        if 0 <= idx < len(model.instances):
            inst = model.instances[idx].get('name', '') or ''
    except Exception:
        pass
    conn = m.e_nodes[m.e_off[e]:m.e_off[e + 1]]
    xs = []; ys = []; zs = []
    for n in conn:
        x, y, z = _node_xyz(m, n)
        xs.append(x); ys.append(y); zs.append(z)
    if xs:
        x = sum(xs) / len(xs); y = sum(ys) / len(ys); z = sum(zs) / len(zs)
        loc = 'x=%.3g, y=%.3g' % (x, y)
        if abs(z) > 1e-9:
            loc += ', z=%.3g' % z
    else:
        loc = '坐标未知'
    if inst:
        return '单元 %s（%s，%s）' % (lab, inst, loc)
    return '单元 %s（%s）' % (lab, loc)


def compute(model):
    m = model.mesh
    types = model.types
    n_e = len(m.e_code)
    checked = min(n_e, CAP)
    q = {
        'elements': 0, 'nodes': len(m.n_label), 'checked': 0, 'sampled': n_e > CAP,
        'types': {}, 'families': {}, 'negative': 0, 'zero': 0,
        'aspect_max': None, 'aspect_mean': None, 'angle_min': None,
        'bad_aspect': 0, 'bad_angle': 0,
        'negative_labels': [], 'zero_labels': [],
        'worst_aspect': None, 'worst_angle': None,
        'issues': [], 'verdict': 'unchecked', 'note': '',
    }
    if not n_e:
        q['note'] = '没有单元'
        return q
    counts = {}
    fams = {}
    aspects = []
    angles = []
    area_min = None
    area_max = None
    for e in range(checked):
        c = m.e_code[e]
        if not c:
            continue
        t = types[c]
        fam = _family(t)
        counts[t] = counts.get(t, 0) + 1
        fams[fam] = fams.get(fam, 0) + 1
        conn = m.e_nodes[m.e_off[e]:m.e_off[e + 1]]
        q['elements'] += 1
        q['checked'] += 1
        if fam == '2d' and len(conn) >= 3:
            ncorner = 4 if len(conn) >= 4 else 3
            xy = [(_node_xyz(m, n)[0], _node_xyz(m, n)[1]) for n in conn[:ncorner]]
            if ncorner == 4:
                a = _quad_area(xy)
                ang = _angles(xy)
                edges = [math.hypot(xy[(k + 1) % 4][0] - xy[k][0], xy[(k + 1) % 4][1] - xy[k][1]) for k in range(4)]
            else:
                a = 0.5 * abs((xy[1][0] - xy[0][0]) * (xy[2][1] - xy[0][1]) -
                             (xy[2][0] - xy[0][0]) * (xy[1][1] - xy[0][1]))
                ang = _angles(xy)
                edges = [math.hypot(xy[(k + 1) % 3][0] - xy[k][0], xy[(k + 1) % 3][1] - xy[k][1]) for k in range(3)]
            if a <= 1e-15:
                if a < 0:
                    q['negative'] += 1
                    if len(q['negative_labels']) < 3:
                        q['negative_labels'].append(_where(model, e))
                else:
                    q['zero'] += 1
                    if len(q['zero_labels']) < 3:
                        q['zero_labels'].append(_where(model, e))
            if edges:
                emin = min(edges); emax = max(edges)
                if emin > 1e-15:
                    ar = emax / emin
                    aspects.append(ar)
                    if q['worst_aspect'] is None or ar > q['worst_aspect'][0]:
                        q['worst_aspect'] = (ar, _where(model, e))
            if ang:
                mn = min(ang)
                angles.append(mn)
                if q['worst_angle'] is None or mn < q['worst_angle'][0]:
                    q['worst_angle'] = (mn, _where(model, e))
            area_min = a if area_min is None else min(area_min, a)
            area_max = a if area_max is None else max(area_max, a)
        elif fam == '3d' and len(conn) >= 4:
            xyz = [_node_xyz(m, n) for n in conn]
            if len(conn) >= 8:
                tets = [(0, 1, 2, 6), (0, 2, 3, 6), (0, 3, 7, 6), (0, 7, 4, 6), (0, 4, 5, 6)]
                vols = [_tet_vol(xyz[a], xyz[b], xyz[c], xyz[d]) for a, b, c, d in tets]
                v = sum(vols)
                if any(x < 0 for x in vols):
                    q['negative'] += 1
                    if len(q['negative_labels']) < 3:
                        q['negative_labels'].append(_where(model, e))
                edges = []
                for k in range(4):
                    edges.append(_norm(_sub(xyz[(k + 1) % 4], xyz[k])))
                    edges.append(_norm(_sub(xyz[4 + (k + 1) % 4], xyz[4 + k])))
                    edges.append(_norm(_sub(xyz[4 + k], xyz[k])))
            else:
                v = _tet_vol(xyz[0], xyz[1], xyz[2], xyz[3])
                edges = [_norm(_sub(xyz[1], xyz[0])), _norm(_sub(xyz[2], xyz[0])),
                         _norm(_sub(xyz[3], xyz[0])), _norm(_sub(xyz[2], xyz[1])),
                         _norm(_sub(xyz[3], xyz[1])), _norm(_sub(xyz[3], xyz[2]))]
            if abs(v) <= 1e-18:
                q['zero'] += 1
                if len(q['zero_labels']) < 3:
                    q['zero_labels'].append(_where(model, e))
            if edges:
                emin = min(edges); emax = max(edges)
                if emin > 1e-15:
                    ar = emax / emin
                    aspects.append(ar)
                    if q['worst_aspect'] is None or ar > q['worst_aspect'][0]:
                        q['worst_aspect'] = (ar, _where(model, e))
    q['types'] = dict(sorted(counts.items()))
    q['families'] = fams
    if aspects:
        q['aspect_max'] = max(aspects)
        q['aspect_mean'] = sum(aspects) / len(aspects)
        q['bad_aspect'] = sum(1 for a in aspects if a > ASPECT_LIMIT)
    if angles:
        q['angle_min'] = min(angles)
        q['bad_angle'] = sum(1 for a in angles if a < ANGLE_LIMIT)
    q['area_min'] = area_min
    q['area_max'] = area_max
    if q['sampled']:
        q['note'] = '只检查前 %d 个单元（共 %d）' % (checked, n_e)

    issues = []
    if q['negative']:
        issues.append('%d 个单元面积为负/体积为负（%s）' % (
            q['negative'], '；'.join(q['negative_labels']) or '位置未记录'))
    if q['zero']:
        issues.append('%d 个单元面积/体积为零（%s）' % (
            q['zero'], '；'.join(q['zero_labels']) or '位置未记录'))
    if q['bad_aspect']:
        w = q['worst_aspect']
        issues.append('%d 个单元长宽比超过 %.1f（最大 %.2f，%s）' % (
            q['bad_aspect'], ASPECT_LIMIT, w[0], w[1]))
    if q['bad_angle']:
        w = q['worst_angle']
        issues.append('%d 个单元最小内角小于 %.0f°（最小 %.2f°，%s）' % (
            q['bad_angle'], ANGLE_LIMIT, w[0], w[1]))
    q['issues'] = issues
    if q['elements'] == 0:
        q['verdict'] = 'unchecked'
    elif issues:
        q['verdict'] = 'bad'
    else:
        q['verdict'] = 'ok'
    return q
