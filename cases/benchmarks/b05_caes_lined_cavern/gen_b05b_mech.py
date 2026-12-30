# -*- coding: utf-8 -*-
"""B05b mechanical: same three-layer mesh, temperature from b05b_heat + 4 MPa.

CPE4 plane strain; *Temperature, file=b05b_heat reads the steady temperature
field; *Expansion, zero=20 C gives thermal strain relative to the initial 20 C.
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
E_S, NU_S, A_S = 210.0e9, 0.30, 1.2e-5
E_C, NU_C, A_C = 30.0e9, 0.20, 1.0e-5
E_R, NU_R, A_R = 10.0e9, 0.25, 1.2e-5
P = 4.0e6
T0 = 20.0
JOB = "b05b_mech"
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
    rings = [A]
    for i in range(1, NL_S + 1):
        rings.append(A + (B - A) * i / NL_S)
    for i in range(1, NL_C + 1):
        rings.append(B + (C - B) * i / NL_C)
    rr, q = rock_grid()
    rings += rr[1:]
    nrings = len(rings)

    L = []
    L.append("*Heading")
    L.append("** B05b mechanical: three layers, temperature from b05b_heat + 4 MPa")
    L.append("*Preprint, echo=NO, model=NO, history=NO, contact=NO")
    L.append("*Physical Constants, absolute zero=-273.15")
    L.append("** NODES")
    L.append("*Node")
    for i in range(nrings):
        for j in range(NTH + 1):
            th = 0.5 * math.pi * j / NTH
            L.append("%d, %s, %s" % (nid(i, j), fmt(rings[i] * math.cos(th)), fmt(rings[i] * math.sin(th))))
    L.append("** ELEMENTS CPE4")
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
    L.append("*Nset, nset=ALLN, generate")
    L.append("1, %d, 1" % (nrings * (NTH + 1)))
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
    for name, E, nu, al in (("STEEL", E_S, NU_S, A_S), ("CONCRETE", E_C, NU_C, A_C), ("ROCK", E_R, NU_R, A_R)):
        L.append("*Material, name=%s" % name)
        L.append("*Elastic")
        L.append("%s, %s" % (fmt(E), fmt(nu)))
        L.append("*Expansion, zero=%s" % fmt(T0))
        L.append("%s," % fmt(al))
    L.append("** INITIAL TEMPERATURE (reference for expansion)")
    L.append("*Initial Conditions, type=TEMPERATURE")
    L.append("ALLN, %s" % fmt(T0))
    L.append("** BOUNDARIES")
    L.append("*Boundary")
    L.append("SYM_X, 1, 1")
    L.append("SYM_Y, 2, 2")
    L.append("** STEP TEMP: predefined temperature field only (sequential coupling)")
    L.append("*Step, name=TEMP, nlgeom=NO, inc=100")
    L.append("*Static")
    L.append("0.1, 1., 1e-6, 0.1")
    L.append("** PREDEFINED FIELD: read steady temperature from b05b_heat.odb")
    L.append("** (*Temperature with file= is the predefined-field syntax, not a load)")
    L.append("*Temperature, file=b05b_heat, bstep=1, binc=1, estep=1, einc=1")
    L.append("*Output, field")
    L.append("*Node Output")
    L.append("U, RF, NT")
    L.append("*Element Output, directions=YES")
    L.append("S, E")
    L.append("*Output, history, variable=PRESELECT")
    L.append("*End Step")
    L.append("** STEP LOAD: internal pressure; temperature field persists from TEMP")
    L.append("*Step, name=LOAD, nlgeom=NO, inc=100")
    L.append("*Static")
    L.append("0.1, 1., 1e-6, 0.1")
    L.append("*Dsload")
    L.append("INNER, P, %.9g" % P)
    L.append("*Output, field")
    L.append("*Node Output")
    L.append("U, RF, NT")
    L.append("*Element Output, directions=YES")
    L.append("S, E")
    L.append("*Output, history, variable=PRESELECT")
    L.append("*End Step")
    with open(os.path.join(HERE, JOB + ".inp"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    meta = {
        "job": JOB, "pressure_Pa": P, "temperature_file": "b05b_heat",
        "n_nodes": nrings * (NTH + 1), "n_elements": (NL_S + NL_C + NR) * NTH,
        "E_steel": E_S, "E_concrete": E_C, "E_rock": E_R,
        "alpha_steel": A_S, "alpha_concrete": A_C, "alpha_rock": A_R,
    }
    with open(os.path.join(HERE, JOB + "_meta.json"), "w") as fh:
        json.dump(meta, fh, indent=1)
    print("wrote", JOB + ".inp", "nodes=%d elements=%d" % (
        nrings * (NTH + 1), (NL_S + NL_C + NR) * NTH))
    return 0


if __name__ == "__main__":
    main()
