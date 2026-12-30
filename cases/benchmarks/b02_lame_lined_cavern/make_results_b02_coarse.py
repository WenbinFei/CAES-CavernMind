# -*- coding: utf-8 -*-
"""Compare B02 fine (NTH=64, NR=10) and coarse (NTH=32, NR=5) meshes."""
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
NTH_C = 32
NR_C = 5


def lame(r):
    c = P * A * A / (B * B - A * A)
    sr = -c * ((B * B) / (r * r) - 1.0)
    st = c * ((B * B) / (r * r) + 1.0)
    sz = NU * (sr + st)
    return sr, st, sz


def principal(s11, s22, s12):
    mean = 0.5 * (s11 + s22)
    rad = math.sqrt((0.5 * (s11 - s22)) ** 2 + s12 * s12)
    return mean + rad, mean - rad


def extract(path, nth, nr, inner_elem, outer_elem, inner_node):
    odb = openOdb(path, readOnly=True)
    try:
        inst = odb.rootAssembly.instances.values()[0]
        frame = odb.steps["LOAD"].frames[-1]
        out = {}
        for v in frame.fieldOutputs["S"].values:
            e = int(v.elementLabel)
            if e not in (inner_elem, outer_elem):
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
            out[e] = {"r": r, "smax": smax, "smin": smin, "s33": d[2],
                      "sr": sr, "st": st, "sz": sz}
        u = None
        for v in frame.fieldOutputs["U"].values:
            if int(v.nodeLabel) == inner_node:
                u = float(v.data[0])
        return out, u
    finally:
        odb.close()


def main():
    fine = json.load(open("b02_results.json"))
    co, u_co = extract("b02_lame_ring_coarse.odb", NTH_C, NR_C, 1, NR_C * NTH_C, 1)
    inner = co[1]
    outer = co[NR_C * NTH_C]
    res = {
        "coarse_nodes": 198,
        "coarse_elements": 160,
        "fine_nodes": fine["nodes"],
        "fine_elements": fine["elements"],
        "coarse_inner_r_m": inner["r"],
        "coarse_inner_hoop_MPa": inner["smax"] / 1e6,
        "coarse_inner_radial_MPa": inner["smin"] / 1e6,
        "coarse_inner_s33_MPa": inner["s33"] / 1e6,
        "lame_coarse_inner_hoop_MPa": inner["st"] / 1e6,
        "lame_coarse_inner_radial_MPa": inner["sr"] / 1e6,
        "coarse_inner_hoop_deviation_percent": (inner["smax"] - inner["st"]) / abs(inner["st"]) * 100.0,
        "coarse_inner_radial_deviation_percent": (inner["smin"] - inner["sr"]) / abs(inner["sr"]) * 100.0,
        "fine_inner_hoop_MPa": fine["inner_hoop_MPa"],
        "fine_inner_radial_MPa": fine["inner_radial_MPa"],
        "fine_inner_s33_MPa": fine["inner_s33_MPa"],
        "fine_inner_hoop_deviation_percent": (fine["inner_hoop_MPa"] * 1e6 - fine["lame_inner_hoop_MPa"] * 1e6)
                                             / abs(fine["lame_inner_hoop_MPa"] * 1e6) * 100.0,
        "hoop_change_percent": (inner["smax"] / 1e6 - fine["inner_hoop_MPa"]) / abs(fine["inner_hoop_MPa"]) * 100.0,
        "radial_change_percent": (inner["smin"] / 1e6 - fine["inner_radial_MPa"]) / abs(fine["inner_radial_MPa"]) * 100.0,
        "s33_change_percent": (inner["s33"] / 1e6 - fine["inner_s33_MPa"]) / abs(fine["inner_s33_MPa"]) * 100.0,
        "coarse_u_inner_mm": u_co * 1000.0,
        "fine_u_inner_mm": fine["u_inner_x_mm"],
        "u_change_percent": (u_co * 1000.0 - fine["u_inner_x_mm"]) / abs(fine["u_inner_x_mm"]) * 100.0,
        "coarse_outer_hoop_MPa": outer["smax"] / 1e6,
        "coarse_outer_radial_MPa": outer["smin"] / 1e6,
        "fine_outer_hoop_MPa": fine["outer_hoop_MPa"],
    }
    with open("b02_coarse_results.json", "w") as fh:
        json.dump(res, fh, indent=1, sort_keys=True)
    print(json.dumps(res, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
