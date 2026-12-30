# -*- coding: utf-8 -*-
"""B03 2D plane-strain block, fully constrained (all nodes U1=U2=0).

Plane strain + all in-plane displacements zero => eps_xx=eps_yy=eps_zz=0,
so sigma_xx=sigma_yy=sigma_zz = -E*alpha*dT/(1-2*nu) = -300 MPa.
Constraining only the four edges would leave the interior free and produce a
boundary-layer stress, not the uniform -300 MPa; that is a different model.
"""
from __future__ import print_function

import json
import os

L = 1.0
H = 0.1
NX = 10
NY = 2
E = 200.0e9
NU = 0.3
ALPHA = 1.2e-5
DT = 50.0
JOB = "b03_2d_fixed"
HERE = os.path.dirname(os.path.abspath(__file__))


def nid(i, j):
    return 1 + i * (NY + 1) + j


def main():
    Ls = []
    Ls.append("*Heading")
    Ls.append("** B03 2D plane strain, fully constrained (all nodes U1=U2=0)")
    Ls.append("*Preprint, echo=NO, model=NO, history=NO, contact=NO")
    Ls.append("** NODES")
    Ls.append("*Node")
    for i in range(NX + 1):
        for j in range(NY + 1):
            Ls.append("%d, %.9g, %.9g" % (nid(i, j), i * L / NX, j * H / NY))
    Ls.append("** ELEMENTS")
    Ls.append("*Element, type=CPE4, elset=ALL")
    for i in range(NX):
        for j in range(NY):
            Ls.append("%d, %d, %d, %d, %d" % (
                1 + i * NY + j, nid(i, j), nid(i + 1, j), nid(i + 1, j + 1), nid(i, j + 1)))
    Ls.append("** SETS")
    Ls.append("*Nset, nset=ALLN, generate")
    Ls.append("1, %d, 1" % ((NX + 1) * (NY + 1)))
    Ls.append("*Nset, nset=X0")
    Ls.append("1, 2, 3")
    Ls.append("*Nset, nset=X1")
    Ls.append("%d, %d, %d" % (nid(NX, 0), nid(NX, 1), nid(NX, 2)))
    Ls.append("*Nset, nset=Y0")
    Ls.append(", ".join(str(nid(i, 0)) for i in range(NX + 1)))
    Ls.append("*Nset, nset=Y1")
    Ls.append(", ".join(str(nid(i, NY)) for i in range(NX + 1)))
    Ls.append("** MATERIAL")
    Ls.append("*Solid Section, elset=ALL, material=STEEL")
    Ls.append("1.0,")
    Ls.append("*Material, name=STEEL")
    Ls.append("*Elastic")
    Ls.append("%.9g, %.9g" % (E, NU))
    Ls.append("*Expansion, zero=0.")
    Ls.append("%.9g," % ALPHA)
    Ls.append("*Density")
    Ls.append("7850.,")
    Ls.append("** INITIAL TEMPERATURE: all nodes 0 C")
    Ls.append("*Initial Conditions, type=TEMPERATURE")
    Ls.append("ALLN, 0.")
    Ls.append("** BOUNDARY: all nodes U1=U2=0 (fully constrained plane strain)")
    Ls.append("*Boundary")
    Ls.append("ALLN, 1, 2, 0.")
    Ls.append("** STEP: uniform temperature rise on ALL nodes")
    Ls.append("*Step, name=HEAT, nlgeom=NO, inc=10")
    Ls.append("*Static")
    Ls.append("0.1, 1., 1e-6, 0.1")
    Ls.append("*Temperature")
    Ls.append("ALLN, %.9g" % DT)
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
        "job": JOB, "length_m": L, "height_m": H, "E_Pa": E, "nu": NU,
        "alpha_1_K": ALPHA, "dT_K": DT,
        "expected_sigma_Pa": -E * ALPHA * DT / (1.0 - 2.0 * NU),
        "expected_reaction_x_N": E * ALPHA * DT / (1.0 - 2.0 * NU) * H * 1.0,
        "expected_reaction_y_N": E * ALPHA * DT / (1.0 - 2.0 * NU) * L * 1.0,
        "n_nodes": (NX + 1) * (NY + 1), "n_elements": NX * NY,
    }
    with open(os.path.join(HERE, JOB + "_meta.json"), "w") as fh:
        json.dump(meta, fh, indent=1)
    print("wrote", JOB + ".inp", "nodes=%d elements=%d sigma=%.6f MPa rx=%.6f MN ry=%.6f MN" % (
        (NX + 1) * (NY + 1), NX * NY, -E * ALPHA * DT / (1.0 - 2.0 * NU) / 1e6,
        E * ALPHA * DT / (1.0 - 2.0 * NU) * H / 1e6,
        E * ALPHA * DT / (1.0 - 2.0 * NU) * L / 1e6))


if __name__ == "__main__":
    main()
