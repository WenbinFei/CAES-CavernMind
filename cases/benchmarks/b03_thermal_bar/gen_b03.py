# -*- coding: utf-8 -*-
"""B03 thermal bar: 1 m steel bar, axial restraint, uniform +50 C.

3D C3D8, 10 elements along x, cross-section 0.1 x 0.1 m.
Expected: sigma_xx = -E*alpha*dT = -120 MPa; U2(y=0.1)=U3(z=0.1)=0.06 mm;
end reaction = 120 MPa * 0.01 m2 = 1.2 MN.
"""
from __future__ import print_function

import json
import os

L = 1.0
B = 0.1
H = 0.1
NX = 10
E = 200.0e9
NU = 0.3
ALPHA = 1.2e-5
DT = 50.0
JOB = "b03_bar"
HERE = os.path.dirname(os.path.abspath(__file__))


def nid(i, j, k):
    return 1 + i * 4 + j * 2 + k


def main():
    Ls = []
    Ls.append("*Heading")
    Ls.append("** B03 thermal bar: axial restraint, uniform +50 C")
    Ls.append("*Preprint, echo=NO, model=NO, history=NO, contact=NO")
    Ls.append("** NODES")
    Ls.append("*Node")
    for i in range(NX + 1):
        for j in range(2):
            for k in range(2):
                Ls.append("%d, %.9g, %.9g, %.9g" % (nid(i, j, k), i * L / NX, j * B, k * H))
    Ls.append("** ELEMENTS")
    Ls.append("*Element, type=C3D8, elset=ALL")
    for i in range(NX):
        e = i + 1
        Ls.append("%d, %d, %d, %d, %d, %d, %d, %d, %d" % (
            e, nid(i, 0, 0), nid(i, 1, 0), nid(i, 1, 1), nid(i, 0, 1),
            nid(i + 1, 0, 0), nid(i + 1, 1, 0), nid(i + 1, 1, 1), nid(i + 1, 0, 1)))
    Ls.append("** SETS")
    Ls.append("*Nset, nset=X0")
    Ls.append("1, 2, 3, 4")
    Ls.append("*Nset, nset=ALLN, generate")
    Ls.append("1, %d, 1" % ((NX + 1) * 4))
    Ls.append("*Nset, nset=X1")
    Ls.append("%d, %d, %d, %d" % (nid(NX, 0, 0), nid(NX, 1, 0), nid(NX, 1, 1), nid(NX, 0, 1)))
    # y=0: j=0, all i,k
    y0 = [nid(i, 0, k) for i in range(NX + 1) for k in range(2)]
    z0 = [nid(i, j, 0) for i in range(NX + 1) for j in range(2)]
    for name, ids in (("Y0", y0), ("Z0", z0)):
        Ls.append("*Nset, nset=%s" % name)
        for n in range(0, len(ids), 16):
            Ls.append(", ".join(str(x) for x in ids[n:n + 16]))
    Ls.append("** MATERIAL")
    Ls.append("*Solid Section, elset=ALL, material=STEEL")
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
    Ls.append("** BOUNDARIES: axial fixed; y=0 and z=0 symmetry (consistent with free lateral expansion)")
    Ls.append("*Boundary")
    Ls.append("X0, 1, 1")
    Ls.append("X1, 1, 1")
    Ls.append("Y0, 2, 2")
    Ls.append("Z0, 3, 3")
    Ls.append("** STEP: uniform temperature rise on ALL nodes (1D restrained-bar benchmark)")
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
        "job": JOB, "length_m": L, "section_m": B, "E_Pa": E, "nu": NU,
        "alpha_1_K": ALPHA, "dT_K": DT,
        "expected_sigma_xx_Pa": -E * ALPHA * DT,
        "expected_u2_m": ALPHA * DT * B,
        "expected_u3_m": ALPHA * DT * H,
        "expected_reaction_N": E * ALPHA * DT * B * H,
        "n_nodes": (NX + 1) * 4, "n_elements": NX,
    }
    with open(os.path.join(HERE, JOB + "_meta.json"), "w") as fh:
        json.dump(meta, fh, indent=1)
    print("wrote", JOB + ".inp", "nodes=%d elements=%d sigma=%.6f MPa reaction=%.6f N" % (
        (NX + 1) * 4, NX, -E * ALPHA * DT / 1e6, E * ALPHA * DT * B * H))


if __name__ == "__main__":
    main()
