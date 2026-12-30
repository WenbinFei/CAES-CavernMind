# -*- coding: utf-8 -*-
"""B01 coarse-mesh convergence model (NTH=32, NR=30).

Single RELEASE step: uniform initial stress + analytical consistent nodal
forces on the hole (p=1 MPa), released 1 -> 0.  The outer boundary is fixed.
This isolates the discretization error; the RF extraction itself is validated
on the fine mesh.
"""
from __future__ import print_function

import json
import math
import os

NTH = 32
NR = 30
A = 3.0
R = 300.0
FIRST = 0.1
E = 10.0e9
NU = 0.25
SIG0 = 1.0e6
S33 = -NU * 2.0 * SIG0
JOB = "b01_coarse"
HERE = os.path.dirname(os.path.abspath(__file__))


def fmt(x):
    return "%.9g" % x


def radial_grid():
    target = R - A
    lo, hi = 1.0, 1.5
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


def nid(i, j):
    return 1 + i * (NTH + 1) + j


def main():
    r, q = radial_grid()
    L = []
    L.append("*Heading")
    L.append("** B01 coarse mesh convergence: NTH=32 NR=30, analytical nodal forces")
    L.append("*Preprint, echo=NO, model=NO, history=NO, contact=NO")
    L.append("** NODES")
    L.append("*Node")
    for i in range(NR + 1):
        for j in range(NTH + 1):
            th = 0.5 * math.pi * j / NTH
            L.append("%d, %s, %s" % (nid(i, j), fmt(r[i] * math.cos(th)), fmt(r[i] * math.sin(th))))
    L.append("** ELEMENTS")
    L.append("*Element, type=CPE4R, elset=ALL")
    for i in range(NR):
        for j in range(NTH):
            L.append("%d, %d, %d, %d, %d" % (1 + i * NTH + j, nid(i, j), nid(i + 1, j),
                                              nid(i + 1, j + 1), nid(i, j + 1)))
    L.append("** SETS")
    L.append("*Nset, nset=EXC, generate")
    L.append("1, %d, 1" % (NTH + 1))
    L.append("*Nset, nset=SYM_X, generate")
    L.append("%d, %d, %d" % (nid(0, NTH), nid(NR, NTH), NTH + 1))
    L.append("*Nset, nset=SYM_Y, generate")
    L.append("%d, %d, %d" % (nid(0, 0), nid(NR, 0), NTH + 1))
    L.append("*Nset, nset=OUTER, generate")
    L.append("%d, %d, 1" % (nid(NR, 0), nid(NR, NTH)))
    L.append("*Nset, nset=CROWN")
    L.append("%d" % nid(0, NTH))
    L.append("*Nset, nset=SPRING")
    L.append("%d" % nid(0, 0))
    L.append("*Nset, nset=DIAG")
    L.append("%d" % nid(0, NTH // 2))
    L.append("*Elset, elset=OUTER_ELEMS, generate")
    L.append("%d, %d, 1" % ((NR - 1) * NTH + 1, NR * NTH))
    L.append("*Elset, elset=INNER_ELEMS, generate")
    L.append("1, %d, 1" % NTH)
    L.append("*Surface, type=ELEMENT, name=OUTER")
    L.append("OUTER_ELEMS, S2")
    L.append("** MATERIAL")
    L.append("*Solid Section, elset=ALL, material=ROCK")
    L.append("1.0,")
    L.append("*Material, name=ROCK")
    L.append("*Elastic")
    L.append("%s, %s" % (fmt(E), fmt(NU)))
    L.append("*Density")
    L.append("2500.,")
    L.append("** INITIAL STRESS")
    L.append("*Initial Conditions, type=STRESS")
    L.append("ALL, %s, %s, %s, 0." % (fmt(-SIG0), fmt(-SIG0), fmt(S33)))
    L.append("** BOUNDARIES")
    L.append("*Boundary")
    L.append("SYM_X, 1, 1")
    L.append("SYM_Y, 2, 2")
    L.append("OUTER, 1, 2, 0.")
    L.append("** AMPLITUDE: support = 1 at t=0, 0 at t=1")
    L.append("*Amplitude, name=REL, time=TOTAL TIME")
    L.append("0., 1., 1., 0.")
    L.append("** STEP: RELEASE with analytical consistent nodal forces")
    L.append("*Step, name=RELEASE, nlgeom=NO, inc=1000")
    L.append("*Static")
    L.append("0.01, 1., 1e-8, 0.1")
    L.append("*Cload, amplitude=REL")
    dtheta = 0.5 * math.pi / NTH
    f_full = SIG0 * A * dtheta
    for j in range(NTH + 1):
        th = 0.5 * math.pi * j / NTH
        f = 0.5 * f_full if j in (0, NTH) else f_full
        fx = f * math.cos(th)
        fy = f * math.sin(th)
        n = nid(0, j)
        if abs(fx) > 1e-9:
            L.append("%d, 1, %s" % (n, fmt(fx)))
        if abs(fy) > 1e-9:
            L.append("%d, 2, %s" % (n, fmt(fy)))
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
        "job": JOB, "NTH": NTH, "NR": NR, "a_m": A, "R_m": R, "first_radial_step_m": FIRST,
        "grading_ratio": q, "E_Pa": E, "nu": NU, "sigma0_Pa": SIG0, "S33_Pa": S33,
        "nodal_force_full_N": f_full,
    }
    with open(os.path.join(HERE, JOB + "_meta.json"), "w") as fh:
        json.dump(meta, fh, indent=1)
    print("wrote", JOB + ".inp", "nodes=%d elements=%d q=%.6f f_full=%.6f N" % (
        (NR + 1) * (NTH + 1), NR * NTH, q, f_full))


if __name__ == "__main__":
    main()
