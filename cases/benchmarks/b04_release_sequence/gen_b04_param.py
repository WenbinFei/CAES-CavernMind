# -*- coding: utf-8 -*-
"""Parameterized B04: NL lining layers, release percentage.

Usage: python gen_b04_param.py NL REL_PCT JOB
Example: python gen_b04_param.py 2 65 b04_lining2
"""
from __future__ import print_function

import json
import math
import os
import sys

A = 3.0
B = 3.2
R = 30.0
NTH = 64
NR = 30
FIRST = 0.1
E_ROCK = 10.0e9
NU_ROCK = 0.25
E_LIN = 30.0e9
NU_LIN = 0.20
SIG0 = 1.0e6
S33 = -NU_ROCK * 2.0 * SIG0
HERE = os.path.dirname(os.path.abspath(__file__))


def nid(i, j):
    return 1 + i * (NTH + 1) + j


def fmt(x):
    return "%.9g" % x


def rock_grid():
    target = R - B
    lo, hi = 1.0, 1.5
    for _ in range(200):
        q = 0.5 * (lo + hi)
        s = FIRST * (q ** NR - 1.0) / (q - 1.0)
        if s < target:
            lo = q
        else:
            hi = q
    q = 0.5 * (lo + hi)
    rr = [B]
    for i in range(NR):
        rr.append(rr[-1] + FIRST * q ** i)
    return rr, q


def main():
    if len(sys.argv) < 4:
        print(__doc__)
        return 2
    nl = int(sys.argv[1])
    rel_pct = float(sys.argv[2])
    job = sys.argv[3]
    remain = 1.0 - rel_pct / 100.0
    rr, q = rock_grid()
    r_lin = [A + (B - A) * i / nl for i in range(nl + 1)]
    rings = r_lin[:-1] + rr
    nrings = len(rings)
    iface = nl
    n_lin_elem = nl * NTH
    n_rock_elem = NR * NTH

    L = []
    L.append("*Heading")
    L.append("** B04 NL=%d lining layers, release %.6g%%" % (nl, rel_pct))
    L.append("*Preprint, echo=NO, model=NO, history=NO, contact=NO")
    L.append("** NODES")
    L.append("*Node")
    for i in range(nrings):
        for j in range(NTH + 1):
            th = 0.5 * math.pi * j / NTH
            L.append("%d, %s, %s" % (nid(i, j), fmt(rings[i] * math.cos(th)), fmt(rings[i] * math.sin(th))))
    L.append("** ELEMENTS")
    L.append("*Element, type=CPE4, elset=LINING")
    for i in range(nl):
        for j in range(NTH):
            L.append("%d, %d, %d, %d, %d" % (
                1 + i * NTH + j, nid(i, j), nid(i + 1, j), nid(i + 1, j + 1), nid(i, j + 1)))
    L.append("*Element, type=CPE4, elset=ROCK")
    for i in range(iface, iface + NR):
        for j in range(NTH):
            L.append("%d, %d, %d, %d, %d" % (
                n_lin_elem + 1 + (i - iface) * NTH + j, nid(i, j), nid(i + 1, j),
                nid(i + 1, j + 1), nid(i, j + 1)))
    L.append("** SETS")
    L.append("*Nset, nset=EXC, generate")
    L.append("%d, %d, 1" % (nid(iface, 0), nid(iface, NTH)))
    L.append("*Nset, nset=LINER_IN, generate")
    L.append("1, %d, 1" % (NTH + 1))
    L.append("*Nset, nset=SYM_X, generate")
    L.append("%d, %d, %d" % (nid(0, NTH), nid(nrings - 1, NTH), NTH + 1))
    L.append("*Nset, nset=SYM_Y, generate")
    L.append("%d, %d, %d" % (nid(0, 0), nid(nrings - 1, 0), NTH + 1))
    L.append("*Nset, nset=OUTER, generate")
    L.append("%d, %d, 1" % (nid(nrings - 1, 0), nid(nrings - 1, NTH)))
    L.append("** MATERIALS")
    L.append("*Solid Section, elset=ROCK, material=ROCK")
    L.append("1.0,")
    L.append("*Solid Section, elset=LINING, material=LINING")
    L.append("1.0,")
    L.append("*Material, name=ROCK")
    L.append("*Elastic")
    L.append("%s, %s" % (fmt(E_ROCK), fmt(NU_ROCK)))
    L.append("*Density")
    L.append("2500.,")
    L.append("*Material, name=LINING")
    L.append("*Elastic")
    L.append("%s, %s" % (fmt(E_LIN), fmt(NU_LIN)))
    L.append("*Density")
    L.append("2500.,")
    L.append("** INITIAL STRESS IN ROCK ONLY")
    L.append("*Initial Conditions, type=STRESS")
    L.append("ROCK, %s, %s, %s, 0." % (fmt(-SIG0), fmt(-SIG0), fmt(S33)))
    L.append("** INITIAL BOUNDARIES")
    L.append("*Boundary")
    L.append("SYM_X, 1, 1")
    L.append("SYM_Y, 2, 2")
    L.append("OUTER, 1, 2, 0.")
    L.append("** AMPLITUDE")
    L.append("*Amplitude, name=REL, time=TOTAL TIME")
    L.append("0., 1., 1., 1., 2., %s, 3., %s" % (fmt(remain), fmt(remain)))
    L.append("4., 0.")
    L.append("** STEP HOLD")
    L.append("*Step, name=HOLD, nlgeom=NO")
    L.append("*Geostatic, utol")
    L.append("0.1, 1., 1e-6, 0.1")
    L.append("*Cload, amplitude=REL")
    dtheta = 0.5 * math.pi / NTH
    f_full = SIG0 * B * dtheta
    for j in range(NTH + 1):
        th = 0.5 * math.pi * j / NTH
        f = 0.5 * f_full if j in (0, NTH) else f_full
        fx = f * math.cos(th)
        fy = f * math.sin(th)
        n = nid(iface, j)
        if abs(fx) > 1e-9:
            L.append("%d, 1, %s" % (n, fmt(fx)))
        if abs(fy) > 1e-9:
            L.append("%d, 2, %s" % (n, fmt(fy)))
    L.append("*Model Change, remove")
    L.append("LINING")
    L.append("*Output, field")
    L.append("*Node Output")
    L.append("U, RF")
    L.append("*Element Output, directions=YES")
    L.append("S, E")
    L.append("*Output, history, variable=PRESELECT")
    L.append("*End Step")
    L.append("** STEP REL-%g" % rel_pct)
    L.append("*Step, name=REL-%g, nlgeom=NO, inc=1000" % rel_pct)
    L.append("*Static")
    L.append("0.05, 1., 1e-8, 0.2")
    L.append("*Output, field")
    L.append("*Node Output")
    L.append("U, RF")
    L.append("*Element Output, directions=YES")
    L.append("S, E")
    L.append("*Output, history, variable=PRESELECT")
    L.append("*End Step")
    L.append("** STEP ADD-LINER")
    L.append("*Step, name=ADD-LINER, nlgeom=NO, inc=1000")
    L.append("*Static")
    L.append("0.01, 1., 1e-8, 0.2")
    L.append("*Model Change, add")
    L.append("LINING")
    L.append("*Output, field")
    L.append("*Node Output")
    L.append("U, RF")
    L.append("*Element Output, directions=YES")
    L.append("S, E")
    L.append("*Output, history, variable=PRESELECT")
    L.append("*End Step")
    L.append("** STEP REL-100")
    L.append("*Step, name=REL-100, nlgeom=NO, inc=1000")
    L.append("*Static")
    L.append("0.01, 1., 1e-8, 0.2")
    L.append("*Output, field")
    L.append("*Node Output")
    L.append("U, RF")
    L.append("*Element Output, directions=YES")
    L.append("S, E")
    L.append("*Output, history, variable=PRESELECT")
    L.append("*End Step")
    with open(os.path.join(HERE, job + ".inp"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    meta = {
        "job": job, "nl": nl, "release_percent": rel_pct, "remain": remain,
        "n_nodes": nrings * (NTH + 1), "n_elements": (nl + NR) * NTH,
        "n_lining_elements": n_lin_elem, "n_rock_elements": n_rock_elem,
        "nodal_force_full_N": f_full, "grading_ratio": q,
    }
    with open(os.path.join(HERE, job + "_meta.json"), "w") as fh:
        json.dump(meta, fh, indent=1)
    print("wrote", job + ".inp", "NL=%d release=%.6g%% nodes=%d elements=%d" % (
        nl, rel_pct, nrings * (NTH + 1), (nl + NR) * NTH))
    return 0


if __name__ == "__main__":
    sys.exit(main())
