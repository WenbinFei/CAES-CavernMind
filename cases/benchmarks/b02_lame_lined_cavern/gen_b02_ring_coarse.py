# -*- coding: utf-8 -*-
"""B02 coarse mesh: 2D plane-strain quarter annulus, NTH=32, NR=5.

First radial layer is kept at 0.02 m (same as the fine mesh) so the first
integration point is at r~=2.01 m and can be compared directly.  The outer
layers grow geometrically to fill 0.2 m.
"""
from __future__ import print_function

import json
import math
import os

A = 2.0
B = 2.2
NTH = 32
NR = 5
FIRST = 0.02
E = 210.0e9
NU = 0.3
P = 4.0e6
RHO = 7850.0
JOB = "b02_lame_ring_coarse"
HERE = os.path.dirname(os.path.abspath(__file__))


def nid(i, j):
    return 1 + i * (NTH + 1) + j


def radial_grid():
    target = B - A
    lo, hi = 1.0, 2.0
    for _ in range(200):
        q = 0.5 * (lo + hi)
        s = FIRST * (q ** NR - 1.0) / (q - 1.0)
        if s < target:
            lo = q
        else:
            hi = q
    q = 0.5 * (lo + hi)
    r = [A]
    for i in range(NR):
        r.append(r[-1] + FIRST * q ** i)
    return r, q


def main():
    r, q = radial_grid()
    Ls = []
    Ls.append("*Heading")
    Ls.append("** B02 coarse mesh: 2D plane-strain quarter annulus, NTH=32 NR=5")
    Ls.append("*Preprint, echo=NO, model=NO, history=NO, contact=NO")
    Ls.append("** NODES")
    Ls.append("*Node")
    for i in range(NR + 1):
        for j in range(NTH + 1):
            th = 0.5 * math.pi * j / NTH
            Ls.append("%d, %.9g, %.9g" % (nid(i, j), r[i] * math.cos(th), r[i] * math.sin(th)))
    Ls.append("** ELEMENTS")
    Ls.append("*Element, type=CPE4, elset=ALL")
    for i in range(NR):
        for j in range(NTH):
            Ls.append("%d, %d, %d, %d, %d" % (
                1 + i * NTH + j, nid(i, j), nid(i + 1, j), nid(i + 1, j + 1), nid(i, j + 1)))
    Ls.append("** SETS")
    Ls.append("*Nset, nset=INNER, generate")
    Ls.append("1, %d, 1" % (NTH + 1))
    Ls.append("*Nset, nset=OUTER, generate")
    Ls.append("%d, %d, 1" % (nid(NR, 0), nid(NR, NTH)))
    Ls.append("*Nset, nset=SYM_X, generate")
    Ls.append("%d, %d, %d" % (nid(0, NTH), nid(NR, NTH), NTH + 1))
    Ls.append("*Nset, nset=SYM_Y, generate")
    Ls.append("%d, %d, %d" % (nid(0, 0), nid(NR, 0), NTH + 1))
    Ls.append("*Elset, elset=INNER_ELEMS, generate")
    Ls.append("1, %d, 1" % NTH)
    Ls.append("*Surface, type=ELEMENT, name=INNER")
    Ls.append("INNER_ELEMS, S4")
    Ls.append("** MATERIAL")
    Ls.append("*Solid Section, elset=ALL, material=STEEL")
    Ls.append("1.0,")
    Ls.append("*Material, name=STEEL")
    Ls.append("*Elastic")
    Ls.append("%.9g, %.9g" % (E, NU))
    Ls.append("*Density")
    Ls.append("%.9g," % RHO)
    Ls.append("** BOUNDARIES")
    Ls.append("*Boundary")
    Ls.append("SYM_X, 1, 1")
    Ls.append("SYM_Y, 2, 2")
    Ls.append("** STEP")
    Ls.append("*Step, name=LOAD, nlgeom=NO, inc=100")
    Ls.append("*Static")
    Ls.append("0.1, 1., 1e-6, 0.1")
    Ls.append("*Dsload")
    Ls.append("INNER, P, %.9g" % P)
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
        "job": JOB, "a_m": A, "b_m": B, "nth": NTH, "nr": NR,
        "first_radial_m": FIRST, "grading_ratio": q,
        "n_nodes": (NR + 1) * (NTH + 1), "n_elements": NR * NTH,
    }
    with open(os.path.join(HERE, JOB + "_meta.json"), "w") as fh:
        json.dump(meta, fh, indent=1)
    print("wrote", JOB + ".inp", "nodes=%d elements=%d q=%.6f first=%.6f last=%.6f" % (
        (NR + 1) * (NTH + 1), NR * NTH, q, r[1] - r[0], r[-1] - r[-2]))


if __name__ == "__main__":
    main()
