# -*- coding: utf-8 -*-
"""Generate the B01 Kirsch benchmark (2D plane strain, quarter model).

Geometry: quarter annulus, hole radius a=3 m, outer radius R=300 m (100a), so
the fixed outer boundary is a good approximation of the infinite domain.
Initial stress: uniform 1 MPa compression (S11=S22=-1 MPa, S33=-0.5 MPa for
plane strain).  The hole is fixed in HOLD; the reactions are the in-situ
tractions.  RELEASE removes the hole fix and applies the extracted reactions
with an amplitude 1 -> 0.

Outputs (no solve):
    b01_hold.inp                HOLD step only (extract RF)
    b01_release_template.inp.tmpl  HOLD + RELEASE, with {{CLOAD_BLOCK}} placeholder
    b01_meta.json               parameters and expected values
"""
from __future__ import print_function

import json
import math
import os

# ---------------- parameters ----------------
NTH = 64
NR = 60
A = 3.0
R = 300.0
FIRST = 0.1
E = 10.0e9
NU = 0.25
SIG0 = 1.0e6
S33 = -NU * 2.0 * SIG0  # plane strain: s33 = nu*(s11+s22), s11=s22=-sig0
JOB_HOLD = "b01_hold"
JOB_REL = "b01_release"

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


def common_block(r):
    L = []
    L.append("*Heading")
    L.append("** B01 Kirsch benchmark: quarter annulus, plane strain")
    L.append("** a=%.6g m, R=%.6g m, E=%.6g Pa, nu=%.6g, sigma0=%.6g Pa" % (A, R, E, NU, SIG0))
    L.append("*Preprint, echo=NO, model=NO, history=NO, contact=NO")
    L.append("**")
    L.append("** NODES")
    L.append("*Node")
    for i in range(NR + 1):
        for j in range(NTH + 1):
            th = 0.5 * math.pi * j / NTH
            x = r[i] * math.cos(th)
            y = r[i] * math.sin(th)
            L.append("%d, %s, %s" % (nid(i, j), fmt(x), fmt(y)))
    L.append("**")
    L.append("** ELEMENTS (CPE4R, counter-clockwise: inner j, outer j, outer j+1, inner j+1)")
    L.append("*Element, type=CPE4R, elset=ALL")
    for i in range(NR):
        for j in range(NTH):
            e = 1 + i * NTH + j
            L.append("%d, %d, %d, %d, %d" % (
                e, nid(i, j), nid(i + 1, j), nid(i + 1, j + 1), nid(i, j + 1)))
    L.append("**")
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
    L.append("*Elset, elset=OUTER_ELEMS, generate")
    L.append("%d, %d, 1" % ((NR - 1) * NTH + 1, NR * NTH))
    L.append("*Elset, elset=INNER_ELEMS, generate")
    L.append("1, %d, 1" % NTH)
    L.append("**")
    L.append("** SURFACE: outer arc = face S2 of the outer-layer elements")
    L.append("*Surface, type=ELEMENT, name=OUTER")
    L.append("OUTER_ELEMS, S2")
    L.append("**")
    L.append("** MATERIAL / SECTION")
    L.append("*Solid Section, elset=ALL, material=ROCK")
    L.append("1.0,")
    L.append("*Material, name=ROCK")
    L.append("*Elastic")
    L.append("%s, %s" % (fmt(E), fmt(NU)))
    L.append("*Density")
    L.append("2500.,")
    L.append("**")
    L.append("** INITIAL STRESS: uniform compression, plane-strain S33")
    L.append("*Initial Conditions, type=STRESS")
    L.append("ALL, %s, %s, %s, 0." % (fmt(-SIG0), fmt(-SIG0), fmt(S33)))
    L.append("**")
    L.append("** INITIAL BOUNDARIES")
    L.append("*Boundary")
    L.append("SYM_X, 1, 1")
    L.append("SYM_Y, 2, 2")
    L.append("OUTER, 1, 2, 0.")
    L.append("**")
    return L


def hold_step():
    L = []
    L.append("** ----------------------------------------------------------------")
    L.append("** STEP: HOLD — hole surface fixed; reactions = in-situ tractions")
    L.append("*Step, name=HOLD, nlgeom=NO")
    L.append("*Geostatic, utol")
    L.append("0.1, 1., 1e-6, 0.1")
    L.append("*Boundary")
    L.append("EXC, 1, 2, 0.")
    L.append("**")
    L.append("*Output, field")
    L.append("*Node Output")
    L.append("U, RF")
    L.append("*Element Output, directions=YES")
    L.append("S, E")
    L.append("*Output, history, variable=PRESELECT")
    L.append("*End Step")
    return L


def release_step():
    L = []
    L.append("** ----------------------------------------------------------------")
    L.append("** STEP: RELEASE — remove hole fix, apply extracted RF with REL 1 -> 0")
    L.append("*Step, name=RELEASE, nlgeom=NO, inc=1000")
    L.append("*Static")
    L.append("0.01, 1., 1e-8, 0.1")
    L.append("*Boundary, op=NEW")
    L.append("SYM_X, 1, 1")
    L.append("SYM_Y, 2, 2")
    L.append("OUTER, 1, 2, 0.")
    L.append("{{CLOAD_BLOCK}}")
    L.append("*Output, field")
    L.append("*Node Output")
    L.append("U, RF")
    L.append("*Element Output, directions=YES")
    L.append("S, E")
    L.append("*Output, history, variable=PRESELECT")
    L.append("*End Step")
    return L


def main():
    r, q = radial_grid()
    head = common_block(r)

    with open(os.path.join(HERE, JOB_HOLD + ".inp"), "w", newline="\n") as fh:
        fh.write("\n".join(head + hold_step()) + "\n")

    with open(os.path.join(HERE, JOB_REL + "_template.inp.tmpl"), "w", newline="\n") as fh:
        L = list(head)
        L.append("*Amplitude, name=REL, time=TOTAL TIME")
        L.append("0., 1., 1., 1., 2., 0.")
        L += hold_step()
        L += release_step()
        fh.write("\n".join(L) + "\n")

    meta = {
        "job_hold": JOB_HOLD,
        "job_release": JOB_REL,
        "NTH": NTH,
        "NR": NR,
        "a_m": A,
        "R_m": R,
        "first_radial_step_m": FIRST,
        "grading_ratio": q,
        "E_Pa": E,
        "nu": NU,
        "sigma0_Pa": SIG0,
        "S33_Pa": S33,
        "expected_wall_hoop_Pa": -2.0 * SIG0,
        "expected_wall_displacement_m": -SIG0 * A / (2.0 * (E / (2.0 * (1.0 + NU)))),
        "expected_wall_displacement_mm": -SIG0 * A / (2.0 * (E / (2.0 * (1.0 + NU)))) * 1000.0,
        "kirsch_at_first_ip": {
            "r_m": 0.5 * (r[0] + r[1]),
            "hoop_Pa": -SIG0 * (1.0 + (A / (0.5 * (r[0] + r[1]))) ** 2),
            "radial_Pa": -SIG0 * (1.0 - (A / (0.5 * (r[0] + r[1]))) ** 2),
        },
    }
    with open(os.path.join(HERE, "b01_meta.json"), "w") as fh:
        json.dump(meta, fh, indent=1)
    print("wrote", JOB_HOLD + ".inp", JOB_REL + "_template.inp.tmpl", "b01_meta.json")
    print("nodes=%d elements=%d q=%.9f first=%.6f last=%.6f" % (
        (NR + 1) * (NTH + 1), NR * NTH, q, r[1] - r[0], r[-1] - r[-2]))


if __name__ == "__main__":
    main()
