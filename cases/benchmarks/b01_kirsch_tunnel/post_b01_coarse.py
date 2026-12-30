# -*- coding: utf-8 -*-
"""Post-process the B01 coarse mesh (NTH=32)."""
from __future__ import print_function

import math
import sys

from odbAccess import openOdb

NTH = 32
A = 3.0
E = 10.0e9
NU = 0.25
SIG0 = 1.0e6
G = E / (2.0 * (1.0 + NU))


def kirsch(r):
    return (-SIG0 * (1.0 + (A / r) ** 2), -SIG0 * (1.0 - (A / r) ** 2))


def main(argv):
    odb = openOdb(argv[1] if len(argv) > 1 else "b01_coarse.odb", readOnly=True)
    try:
        inst = odb.rootAssembly.instances.values()[0]
        frame = odb.steps["RELEASE"].frames[-1]
        print("== coarse displacements (m) ==")
        for v in frame.fieldOutputs["U"].values:
            n = int(v.nodeLabel)
            if n in (1, 17, 33):
                d = list(v.data)
                print("node %-3d U1=%.9g U2=%.9g |U|=%.9g" % (
                    n, d[0], d[1], math.sqrt(d[0] ** 2 + d[1] ** 2)))
        print("== coarse first-layer IP stresses (Pa) ==")
        for v in frame.fieldOutputs["S"].values:
            e = int(v.elementLabel)
            if e not in (1, NTH):
                continue
            el = inst.getElementFromLabel(e)
            conn = list(el.connectivity)
            xs = [inst.getNodeFromLabel(n).coordinates[0] for n in conn]
            ys = [inst.getNodeFromLabel(n).coordinates[1] for n in conn]
            cx = sum(xs) / len(xs)
            cy = sum(ys) / len(ys)
            r = math.sqrt(cx * cx + cy * cy)
            d = list(v.data)
            hoop, radial = kirsch(r)
            print("elem %-3d centroid=(%.4f,%.4f) r=%.6f" % (e, cx, cy, r))
            print("   S11=%.6g S22=%.6g S33=%.6g S12=%.6g" % (d[0], d[1], d[2], d[3]))
            print("   Kirsch hoop=%.6g radial=%.6g" % (hoop, radial))
    finally:
        odb.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
