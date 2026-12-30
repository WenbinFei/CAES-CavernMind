# -*- coding: utf-8 -*-
"""B05a: CAES three-layer lined cavern, 2D plane strain quarter, internal pressure.

Steel 3.00-3.05 m, concrete 3.05-3.25 m, rock 3.25-30 m; shared interface nodes.
Internal pressure 4 MPa on the steel inner surface; outer free; symmetry planes.
No initial stress, no temperature (B05a isolates the pressure load sharing).
"""
from __future__ import print_function

import json
import math
import os

A = 3.0
B = 3.05
C = 3.25
R = 30.0
NTH = 64
NL_S = 2
NL_C = 4
NR = 30
FIRST_ROCK = 0.1
E_S, NU_S = 210.0e9, 0.30
E_C, NU_C = 30.0e9, 0.20
E_R, NU_R = 10.0e9, 0.25
P = 4.0e6
JOB = "b05a_caes_pressure"
HERE = os.path.dirname(os.path.abspath(__file__))


def nid(i, j):
    return 1 + i * (NTH + 1) + j


def fmt(x):
    return "%.9g" % x


def rock_grid():
    target = R - C
    lo, hi = 1.0, 1.5
    for _ in range(200):
        q = 0.5 * (lo + hi)
        s = FIRST_ROCK * (q ** NR - 1.0) / (q - 1.0)
        if s < target:
            lo = q
        else:
            hi = q
    q = 0.5 * (lo + hi)
    rr = [C]
    for i in range(NR):
        rr.append(rr[-1] + FIRST_ROCK * q ** i)
    return rr, q


def main():
    # rings: 0 inner; 1..NL_S steel; NL_S+1..NL_S+NL_C concrete; then rock (C shared)
    rings = [A]
    for i in range(1, NL_S + 1):
        rings.append(A + (B - A) * i / NL_S)
    for i in range(1, NL_C + 1):
        rings.append(B + (C - B) * i / NL_C)
    rr, q = rock_grid()
    # rr[0] = C equals last concrete ring; append rr[1:]
    rings += rr[1:]
    nrings = len(rings)

    L = []
    L.append("*Heading")
    L.append("** B05a CAES three-layer lined cavern: steel/concrete/rock, internal pressure 4 MPa")
    L.append("*Preprint, echo=NO, model=NO, history=NO, contact=NO")
    L.append("** NODES")
    L.append("*Node")
    for i in range(nrings):
        for j in range(NTH + 1):
            th = 0.5 * math.pi * j / NTH
            L.append("%d, %s, %s" % (nid(i, j), fmt(rings[i] * math.cos(th)), fmt(rings[i] * math.sin(th))))
    L.append("** ELEMENTS")
    L.append("*Element, type=CPE4, elset=STEEL")
    for i in range(NL_S):
        for j in range(NTH):
            L.append("%d, %d, %d, %d, %d" % (
                1 + i * NTH + j, nid(i, j), nid(i + 1, j), nid(i + 1, j + 1), nid(i, j + 1)))
    L.append("*Element, type=CPE4, elset=CONCRETE")
    for i in range(NL_S, NL_S + NL_C):
        for j in range(NTH):
            L.append("%d, %d, %d, %d, %d" % (
                NL_S * NTH + 1 + (i - NL_S) * NTH + j, nid(i, j), nid(i + 1, j),
                nid(i + 1, j + 1), nid(i, j + 1)))
    L.append("*Element, type=CPE4, elset=ROCK")
    for i in range(NL_S + NL_C, nrings - 1):
        for j in range(NTH):
            L.append("%d, %d, %d, %d, %d" % (
                (NL_S + NL_C) * NTH + 1 + (i - NL_S - NL_C) * NTH + j,
                nid(i, j), nid(i + 1, j), nid(i + 1, j + 1), nid(i, j + 1)))
    L.append("** SETS")
    L.append("*Nset, nset=INNER, generate")
    L.append("1, %d, 1" % (NTH + 1))
    L.append("*Nset, nset=SYM_X, generate")
    L.append("%d, %d, %d" % (nid(0, NTH), nid(nrings - 1, NTH), NTH + 1))
    L.append("*Nset, nset=SYM_Y, generate")
    L.append("%d, %d, %d" % (nid(0, 0), nid(nrings - 1, 0), NTH + 1))
    L.append("*Nset, nset=OUTER, generate")
    L.append("%d, %d, 1" % (nid(nrings - 1, 0), nid(nrings - 1, NTH)))
    L.append("*Elset, elset=INNER_ELEMS, generate")
    L.append("1, %d, 1" % NTH)
    L.append("*Surface, type=ELEMENT, name=INNER")
    L.append("INNER_ELEMS, S4")
    L.append("** MATERIALS / SECTIONS")
    L.append("*Solid Section, elset=STEEL, material=STEEL")
    L.append("1.0,")
    L.append("*Solid Section, elset=CONCRETE, material=CONCRETE")
    L.append("1.0,")
    L.append("*Solid Section, elset=ROCK, material=ROCK")
    L.append("1.0,")
    L.append("*Material, name=STEEL")
    L.append("*Elastic")
    L.append("%s, %s" % (fmt(E_S), fmt(NU_S)))
    L.append("*Material, name=CONCRETE")
    L.append("*Elastic")
    L.append("%s, %s" % (fmt(E_C), fmt(NU_C)))
    L.append("*Material, name=ROCK")
    L.append("*Elastic")
    L.append("%s, %s" % (fmt(E_R), fmt(NU_R)))
    L.append("** BOUNDARIES: quarter symmetry; outer free")
    L.append("*Boundary")
    L.append("SYM_X, 1, 1")
    L.append("SYM_Y, 2, 2")
    L.append("** STEP")
    L.append("*Step, name=LOAD, nlgeom=NO, inc=100")
    L.append("*Static")
    L.append("0.1, 1., 1e-6, 0.1")
    L.append("*Dsload")
    L.append("INNER, P, %.9g" % P)
    L.append("*Output, field")
    L.append("*Node Output")
    L.append("U, RF")
    L.append("*Element Output, directions=YES")
    L.append("S, E")
    L.append("*Output, history, variable=PRESELECT")
    L.append("*End Step")
    with open(os.path.join(HERE, JOB + ".inp"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    meta = {
        "job": JOB, "a_m": A, "steel_outer_m": B, "concrete_outer_m": C, "R_m": R,
        "nth": NTH, "nl_steel": NL_S, "nl_concrete": NL_C, "nr_rock": NR,
        "n_nodes": nrings * (NTH + 1), "n_elements": (NL_S + NL_C + NR) * NTH,
        "first_rock_m": FIRST_ROCK, "grading_ratio": q,
        "pressure_Pa": P,
    }
    with open(os.path.join(HERE, JOB + "_meta.json"), "w") as fh:
        json.dump(meta, fh, indent=1)
    print("wrote", JOB + ".inp", "nodes=%d elements=%d rings=%d" % (
        nrings * (NTH + 1), (NL_S + NL_C + NR) * NTH, nrings))
    return 0


if __name__ == "__main__":
    main()
