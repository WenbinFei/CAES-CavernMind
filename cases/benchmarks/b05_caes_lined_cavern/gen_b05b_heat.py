# -*- coding: utf-8 -*-
"""B05b heat: 2D steady conduction, three layers, film on steel inner surface.

Same mesh as B05a. Air sink 50 C, h=50 W/(m2 K); outer boundary 20 C.
DC2D4 elements; no mechanical DOF.  Output NT/HFL for the mechanical model.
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
K_S, K_C, K_R = 45.0, 1.4, 3.5
RHO_S, RHO_C, RHO_R = 7850.0, 2400.0, 2500.0
CP_S, CP_C, CP_R = 500.0, 837.0, 1000.0
T_AIR = 50.0
T0 = 20.0
H = 50.0
JOB = "b05b_heat"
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
    L.append("** B05b steady heat: three layers, film on steel inner surface")
    L.append("*Preprint, echo=NO, model=NO, history=NO, contact=NO")
    L.append("*Physical Constants, absolute zero=-273.15")
    L.append("** NODES")
    L.append("*Node")
    for i in range(nrings):
        for j in range(NTH + 1):
            th = 0.5 * math.pi * j / NTH
            L.append("%d, %s, %s" % (nid(i, j), fmt(rings[i] * math.cos(th)), fmt(rings[i] * math.sin(th))))
    L.append("** ELEMENTS DC2D4")
    L.append("*Element, type=DC2D4, elset=STEEL")
    for i in range(NL_S):
        for j in range(NTH):
            L.append("%d, %d, %d, %d, %d" % (
                1 + i * NTH + j, nid(i, j), nid(i + 1, j), nid(i + 1, j + 1), nid(i, j + 1)))
    L.append("*Element, type=DC2D4, elset=CONCRETE")
    for i in range(NL_S, NL_S + NL_C):
        for j in range(NTH):
            L.append("%d, %d, %d, %d, %d" % (
                NL_S * NTH + 1 + (i - NL_S) * NTH + j, nid(i, j), nid(i + 1, j),
                nid(i + 1, j + 1), nid(i, j + 1)))
    L.append("*Element, type=DC2D4, elset=ROCK")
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
    L.append("*Nset, nset=OUTER, generate")
    L.append("%d, %d, 1" % (nid(nrings - 1, 0), nid(nrings - 1, NTH)))
    L.append("*Elset, elset=INNER_ELEMS, generate")
    L.append("1, %d, 1" % NTH)
    L.append("*Surface, type=ELEMENT, name=INNER")
    L.append("INNER_ELEMS, S4")
    L.append("** MATERIALS: conductivity / density / specific heat")
    L.append("*Solid Section, elset=STEEL, material=STEEL")
    L.append("1.0,")
    L.append("*Solid Section, elset=CONCRETE, material=CONCRETE")
    L.append("1.0,")
    L.append("*Solid Section, elset=ROCK, material=ROCK")
    L.append("1.0,")
    for name, k, rho, cp in (("STEEL", K_S, RHO_S, CP_S), ("CONCRETE", K_C, RHO_C, CP_C), ("ROCK", K_R, RHO_R, CP_R)):
        L.append("*Material, name=%s" % name)
        L.append("*Conductivity")
        L.append("%s," % fmt(k))
        L.append("*Density")
        L.append("%s," % fmt(rho))
        L.append("*Specific Heat")
        L.append("%s," % fmt(cp))
    L.append("** INITIAL TEMPERATURE")
    L.append("*Initial Conditions, type=TEMPERATURE")
    L.append("ALLN, %s" % fmt(T0))
    L.append("** STEP: steady heat transfer")
    L.append("*Step, name=HEAT, nlgeom=NO")
    L.append("*Heat Transfer, steady state")
    L.append("1., 1., 1e-5, 1.")
    L.append("*Sfilm")
    L.append("INNER, F, %s, %s" % (fmt(T_AIR), fmt(H)))
    L.append("*Boundary")
    L.append("OUTER, 11, 11, %s" % fmt(T0))
    L.append("*Output, field")
    L.append("*Node Output")
    L.append("NT")
    L.append("*Element Output")
    L.append("HFL")
    L.append("*Output, history, variable=PRESELECT")
    L.append("*End Step")
    with open(os.path.join(HERE, JOB + ".inp"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    meta = {
        "job": JOB, "a_m": A, "b_m": B, "c_m": C, "R_m": R,
        "T_air_C": T_AIR, "T0_C": T0, "h_W_m2K": H,
        "k_steel": K_S, "k_concrete": K_C, "k_rock": K_R,
        "n_nodes": nrings * (NTH + 1), "n_elements": (NL_S + NL_C + NR) * NTH,
        "first_rock_m": FIRST_ROCK,
    }
    with open(os.path.join(HERE, JOB + "_meta.json"), "w") as fh:
        json.dump(meta, fh, indent=1)
    print("wrote", JOB + ".inp", "nodes=%d elements=%d" % (
        nrings * (NTH + 1), (NL_S + NL_C + NR) * NTH))
    return 0


if __name__ == "__main__":
    main()
