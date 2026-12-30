# -*- coding: utf-8 -*-
"""B02 Lame thick cylinder as a 2D plane-strain quarter annulus (CPE4).

a=2.0 m, b=2.2 m, quarter sector 0..90 deg; inner pressure 4 MPa; outer free;
symmetry planes x=0 and y=0; plane strain (CPE4).  This is the same Lame
problem as the axisymmetric r-z model, but the x-y view is clearly a thick
ring, not a rectangular strip.
"""
from __future__ import print_function

import json
import math
import os

A = 2.0
B = 2.2
NTH = 64
NR = 10
E = 210.0e9
NU = 0.3
P = 4.0e6
RHO = 7850.0
JOB = "b02_lame_ring"
HERE = os.path.dirname(os.path.abspath(__file__))


def nid(i, j):
    return 1 + i * (NTH + 1) + j


def main():
    Ls = []
    Ls.append("*Heading")
    Ls.append("** B02 Lame thick cylinder: 2D plane-strain quarter annulus, CPE4")
    Ls.append("*Preprint, echo=NO, model=NO, history=NO, contact=NO")
    Ls.append("** NODES")
    Ls.append("*Node")
    for i in range(NR + 1):
        r = A + (B - A) * i / NR
        for j in range(NTH + 1):
            th = 0.5 * math.pi * j / NTH
            Ls.append("%d, %.9g, %.9g" % (nid(i, j), r * math.cos(th), r * math.sin(th)))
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
    Ls.append("** BOUNDARIES: quarter symmetry; plane strain")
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

    sh_a = P * (B * B + A * A) / (B * B - A * A)
    sh_b = 2.0 * P * A * A / (B * B - A * A)
    sz = NU * (sh_a - P)
    C = P * A * A / (B * B - A * A)
    D = P * A * A * B * B / (B * B - A * A)
    ua = (1.0 + NU) / E * ((1.0 - 2.0 * NU) * C * A + D / A)
    ub = (1.0 + NU) / E * ((1.0 - 2.0 * NU) * C * B + D / B)
    meta = {
        "job": JOB, "a_m": A, "b_m": B, "nth": NTH, "nr": NR,
        "E_Pa": E, "nu": NU, "pressure_Pa": P,
        "n_nodes": (NR + 1) * (NTH + 1), "n_elements": NR * NTH,
        "sigma_theta_inner_Pa": sh_a, "sigma_r_inner_Pa": -P,
        "sigma_theta_outer_Pa": sh_b, "sigma_z_Pa": sz,
        "u_inner_m": ua, "u_outer_m": ub,
    }
    with open(os.path.join(HERE, JOB + "_meta.json"), "w") as fh:
        json.dump(meta, fh, indent=1)
    print("wrote", JOB + ".inp", "nodes=%d elements=%d s_theta(a)=%.6f MPa s_theta(b)=%.6f MPa u(a)=%.9f mm" % (
        (NR + 1) * (NTH + 1), NR * NTH, sh_a / 1e6, sh_b / 1e6, ua * 1000.0))


if __name__ == "__main__":
    main()
