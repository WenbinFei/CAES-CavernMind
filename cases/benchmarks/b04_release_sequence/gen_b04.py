# -*- coding: utf-8 -*-
"""B04 release/lining timing: 2D plane-strain quarter model.

Rock: 3.2..30 m, lining: 3.0..3.2 m, shared interface nodes at 3.2 m.
Initial stress 1 MPa in the rock; the lining is removed initially and added at
65% release (35% remaining support).  The hole support is represented by
analytical consistent nodal forces (p=1 MPa), released 1 -> 0.35 -> 0.
"""
from __future__ import print_function

import json
import math
import os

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
JOB = "b04_release"
HERE = os.path.dirname(os.path.abspath(__file__))


def nid(i, j):
    return 1 + i * (NTH + 1) + j


def radial_grid():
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
    rr, q = radial_grid()
    rings = [A] + rr  # ring 0 = lining inner; ring 1 = interface; rings 1..31 = rock
    Ls = []
    Ls.append("*Heading")
    Ls.append("** B04 release/lining timing: rock 3.2-30 m, lining 3.0-3.2 m")
    Ls.append("*Preprint, echo=NO, model=NO, history=NO, contact=NO")
    Ls.append("** NODES")
    Ls.append("*Node")
    for i in range(len(rings)):
        for j in range(NTH + 1):
            th = 0.5 * math.pi * j / NTH
            Ls.append("%d, %.9g, %.9g" % (nid(i, j), rings[i] * math.cos(th), rings[i] * math.sin(th)))
    Ls.append("** ELEMENTS: lining 1..NTH; rock NTH+1..")
    Ls.append("*Element, type=CPE4, elset=LINING")
    for j in range(NTH):
        Ls.append("%d, %d, %d, %d, %d" % (
            1 + j, nid(0, j), nid(1, j), nid(1, j + 1), nid(0, j + 1)))
    Ls.append("*Element, type=CPE4, elset=ROCK")
    for i in range(1, NR + 1):
        for j in range(NTH):
            Ls.append("%d, %d, %d, %d, %d" % (
                NTH + 1 + (i - 1) * NTH + j, nid(i, j), nid(i + 1, j), nid(i + 1, j + 1), nid(i, j + 1)))
    Ls.append("** SETS")
    Ls.append("*Nset, nset=EXC, generate")
    Ls.append("%d, %d, 1" % (nid(1, 0), nid(1, NTH)))
    Ls.append("*Nset, nset=LINER_IN, generate")
    Ls.append("1, %d, 1" % (NTH + 1))
    Ls.append("*Nset, nset=SYM_X, generate")
    Ls.append("%d, %d, %d" % (nid(0, NTH), nid(len(rings) - 1, NTH), NTH + 1))
    Ls.append("*Nset, nset=SYM_Y, generate")
    Ls.append("%d, %d, %d" % (nid(0, 0), nid(len(rings) - 1, 0), NTH + 1))
    Ls.append("*Nset, nset=OUTER, generate")
    Ls.append("%d, %d, 1" % (nid(len(rings) - 1, 0), nid(len(rings) - 1, NTH)))
    Ls.append("** MATERIALS")
    Ls.append("*Solid Section, elset=ROCK, material=ROCK")
    Ls.append("1.0,")
    Ls.append("*Solid Section, elset=LINING, material=LINING")
    Ls.append("1.0,")
    Ls.append("*Material, name=ROCK")
    Ls.append("*Elastic")
    Ls.append("%.9g, %.9g" % (E_ROCK, NU_ROCK))
    Ls.append("*Density")
    Ls.append("2500.,")
    Ls.append("*Material, name=LINING")
    Ls.append("*Elastic")
    Ls.append("%.9g, %.9g" % (E_LIN, NU_LIN))
    Ls.append("*Density")
    Ls.append("2500.,")
    Ls.append("** INITIAL STRESS IN ROCK ONLY")
    Ls.append("*Initial Conditions, type=STRESS")
    Ls.append("ROCK, %s, %s, %s, 0." % (fmt(-SIG0), fmt(-SIG0), fmt(S33)))
    Ls.append("** INITIAL BOUNDARIES")
    Ls.append("*Boundary")
    Ls.append("SYM_X, 1, 1")
    Ls.append("SYM_Y, 2, 2")
    Ls.append("OUTER, 1, 2, 0.")
    Ls.append("** AMPLITUDE: support 1 -> 0.35 at 65% release -> 0")
    Ls.append("*Amplitude, name=REL, time=TOTAL TIME")
    Ls.append("0., 1., 1., 1., 2., 0.35, 3., 0.35")
    Ls.append("4., 0.")
    Ls.append("** STEP HOLD: lining removed, hole supported by nodal forces")
    Ls.append("*Step, name=HOLD, nlgeom=NO")
    Ls.append("*Geostatic, utol")
    Ls.append("0.1, 1., 1e-6, 0.1")
    Ls.append("*Cload, amplitude=REL")
    dtheta = 0.5 * math.pi / NTH
    f_full = SIG0 * B * dtheta
    for j in range(NTH + 1):
        th = 0.5 * math.pi * j / NTH
        f = 0.5 * f_full if j in (0, NTH) else f_full
        fx = f * math.cos(th)
        fy = f * math.sin(th)
        n = nid(1, j)
        if abs(fx) > 1e-9:
            Ls.append("%d, 1, %s" % (n, fmt(fx)))
        if abs(fy) > 1e-9:
            Ls.append("%d, 2, %s" % (n, fmt(fy)))
    Ls.append("*Model Change, remove")
    Ls.append("LINING")
    Ls.append("*Output, field")
    Ls.append("*Node Output")
    Ls.append("U, RF")
    Ls.append("*Element Output, directions=YES")
    Ls.append("S, E")
    Ls.append("*Output, history, variable=PRESELECT")
    Ls.append("*End Step")
    Ls.append("** STEP REL-65: release 65% (support 0.35), lining still absent")
    Ls.append("*Step, name=REL-65, nlgeom=NO, inc=1000")
    Ls.append("*Static")
    Ls.append("0.05, 1., 1e-8, 0.2")
    Ls.append("*Output, field")
    Ls.append("*Node Output")
    Ls.append("U, RF")
    Ls.append("*Element Output, directions=YES")
    Ls.append("S, E")
    Ls.append("*Output, history, variable=PRESELECT")
    Ls.append("*End Step")
    Ls.append("** STEP ADD-LINER: activate lining at 35% remaining support")
    Ls.append("*Step, name=ADD-LINER, nlgeom=NO, inc=1000")
    Ls.append("*Static")
    Ls.append("0.01, 1., 1e-8, 0.2")
    Ls.append("*Model Change, add")
    Ls.append("LINING")
    Ls.append("*Output, field")
    Ls.append("*Node Output")
    Ls.append("U, RF")
    Ls.append("*Element Output, directions=YES")
    Ls.append("S, E")
    Ls.append("*Output, history, variable=PRESELECT")
    Ls.append("*End Step")
    Ls.append("** STEP REL-100: release remaining support")
    Ls.append("*Step, name=REL-100, nlgeom=NO, inc=1000")
    Ls.append("*Static")
    Ls.append("0.01, 1., 1e-8, 0.2")
    Ls.append("*Output, field")
    Ls.append("*Node Output")
    Ls.append("U, RF")
    Ls.append("*Element Output, directions=YES")
    Ls.append("S, E")
    Ls.append("*Output, history, variable=PRESELECT")
    Ls.append("*End Step")
    with open(os.path.join(HERE, JOB + ".inp"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(Ls) + "\n")
    meta = {
        "job": JOB, "a_lining_m": A, "b_interface_m": B, "R_m": R,
        "NTH": NTH, "NR_rock": NR, "first_rock_m": FIRST,
        "n_nodes": len(rings) * (NTH + 1), "n_elements": NTH * (NR + 1),
        "E_rock_Pa": E_ROCK, "nu_rock": NU_ROCK, "E_lining_Pa": E_LIN, "nu_lining": NU_LIN,
        "sigma0_Pa": SIG0, "release_percent": 65.0,
        "nodal_force_full_N": f_full,
    }
    with open(os.path.join(HERE, JOB + "_meta.json"), "w") as fh:
        json.dump(meta, fh, indent=1)
    print("wrote", JOB + ".inp", "nodes=%d elements=%d q=%.6f" % (
        len(rings) * (NTH + 1), NTH * (NR + 1), q))


def fmt(x):
    return "%.9g" % x


if __name__ == "__main__":
    main()
