# -*- coding: utf-8 -*-
"""Post-process B02 Lame quarter ring: inner/outer principal stresses and U."""
from __future__ import print_function

import json
import math
import sys

from odbAccess import openOdb

A = 2.0
B = 2.2
P = 4.0e6
E = 210.0e9
NU = 0.3
NTH = 64
NR = 10


def lame(r):
    c = P * A * A / (B * B - A * A)
    sr = -c * ((B * B) / (r * r) - 1.0)
    st = c * ((B * B) / (r * r) + 1.0)
    sz = NU * (sr + st)
    return sr, st, sz


def get_set(odb, name):
    try:
        return odb.rootAssembly.nodeSets[name]
    except KeyError:
        for inst in odb.rootAssembly.instances.values():
            if name in inst.nodeSets.keys():
                return inst.nodeSets[name]
    raise RuntimeError("node set %s not found" % name)


def principal(s11, s22, s12):
    mean = 0.5 * (s11 + s22)
    rad = math.sqrt((0.5 * (s11 - s22)) ** 2 + s12 * s12)
    return mean + rad, mean - rad


def main(argv):
    odb_path = argv[1] if len(argv) > 1 else "b02_lame_ring.odb"
    out_path = argv[2] if len(argv) > 2 else "b02_results.json"
    odb = openOdb(odb_path, readOnly=True)
    try:
        inst = odb.rootAssembly.instances.values()[0]
        frame = odb.steps["LOAD"].frames[-1]
        vals = {}
        for v in frame.fieldOutputs["S"].values:
            e = int(v.elementLabel)
            if e not in (1, NR * NTH):
                continue
            el = inst.getElementFromLabel(e)
            conn = list(el.connectivity)
            xs = [inst.getNodeFromLabel(n).coordinates[0] for n in conn]
            ys = [inst.getNodeFromLabel(n).coordinates[1] for n in conn]
            cx = sum(xs) / len(xs)
            cy = sum(ys) / len(ys)
            r = math.sqrt(cx * cx + cy * cy)
            d = [float(x) for x in v.data]
            smax, smin = principal(d[0], d[1], d[3])
            sr, st, sz = lame(r)
            vals[e] = {"r": r, "smax": smax, "smin": smin, "s33": d[2],
                       "sr": sr, "st": st, "sz": sz}
        if 1 not in vals or NR * NTH not in vals:
            raise RuntimeError("inner/outer elements not found")

        u1 = u2 = None
        for v in frame.fieldOutputs["U"].values:
            n = int(v.nodeLabel)
            if n == 1:
                u1 = float(v.data[0])
            elif n == NTH + 1:
                u2 = float(v.data[1])
        if u1 is None or u2 is None:
            raise RuntimeError("inner nodes not found")

        rf = frame.fieldOutputs["RF"]
        rx = sum(float(v.data[0]) for v in rf.getSubset(region=get_set(odb, "SYM_X")).values)
        ry = sum(float(v.data[1]) for v in rf.getSubset(region=get_set(odb, "SYM_Y")).values)

        inner = vals[1]
        outer = vals[NR * NTH]
        res = {
            "nodes": len(inst.nodes),
            "elements": len(inst.elements),
            "inner_r_m": inner["r"],
            "inner_hoop_MPa": inner["smax"] / 1e6,
            "inner_radial_MPa": inner["smin"] / 1e6,
            "inner_s33_MPa": inner["s33"] / 1e6,
            "lame_inner_hoop_MPa": inner["st"] / 1e6,
            "lame_inner_radial_MPa": inner["sr"] / 1e6,
            "lame_inner_s33_MPa": inner["sz"] / 1e6,
            "outer_r_m": outer["r"],
            "outer_hoop_MPa": outer["smax"] / 1e6,
            "outer_radial_MPa": outer["smin"] / 1e6,
            "outer_s33_MPa": outer["s33"] / 1e6,
            "lame_outer_hoop_MPa": outer["st"] / 1e6,
            "lame_outer_radial_MPa": outer["sr"] / 1e6,
            "u_inner_x_mm": u1 * 1000.0,
            "u_inner_y_mm": u2 * 1000.0,
            "u_expected_mm": (1.0 + NU) / E * ((1.0 - 2.0 * NU) * (P * A * A / (B * B - A * A)) * A
                                               + (P * A * A * B * B / (B * B - A * A)) / A) * 1000.0,
            "reaction_x_N": rx,
            "reaction_y_N": ry,
            "reaction_expected_N": -P * A,
        }
        with open(out_path, "w") as fh:
            json.dump(res, fh, indent=1, sort_keys=True)
        print(json.dumps(res, indent=1, sort_keys=True))
        print("wrote", out_path)
        return 0
    finally:
        odb.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
