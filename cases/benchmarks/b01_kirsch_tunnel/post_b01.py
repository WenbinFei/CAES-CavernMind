# -*- coding: utf-8 -*-
"""Post-process B01 release: U at crown/springline/45deg and S at first-layer IPs.

Run: abq python post_b01.py b01_release.odb RELEASE
"""
from __future__ import print_function

import math
import sys

from odbAccess import openOdb

NTH = 64
A = 3.0
E = 10.0e9
NU = 0.25
SIG0 = 1.0e6
G = E / (2.0 * (1.0 + NU))


def kirsch(r):
    return (-SIG0 * (1.0 + (A / r) ** 2), -SIG0 * (1.0 - (A / r) ** 2))


def main(argv):
    odb_path = argv[1] if len(argv) > 1 else "b01_release.odb"
    step_name = argv[2] if len(argv) > 2 else "RELEASE"
    odb = openOdb(odb_path, readOnly=True)
    try:
        step = odb.steps[step_name]
        frame = step.frames[-1]
        inst = odb.rootAssembly.instances.values()[0]

        print("== displacements (last frame, m) ==")
        u = frame.fieldOutputs["U"]
        want = {1: "SPRING (3,0)", 65: "CROWN (0,3)", 33: "45deg (2.1213,2.1213)"}
        for v in u.values:
            n = int(v.nodeLabel)
            if n in want:
                d = list(v.data)
                print("node %-3d %-28s U1=%.9g U2=%.9g |U|=%.9g" % (
                    n, want[n], d[0], d[1], math.sqrt(d[0] ** 2 + d[1] ** 2)))

        print("")
        print("== first-layer integration-point stresses (Pa) ==")
        s = frame.fieldOutputs["S"]
        for v in s.values:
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
            print("elem %-3d ip %d centroid=(%.4f,%.4f) r=%.6f" % (
                e, v.integrationPoint, cx, cy, r))
            print("   S11=%.6g S22=%.6g S33=%.6g S12=%.6g" % (d[0], d[1], d[2], d[3]))
            print("   Kirsch at r: hoop=%.6g radial=%.6g" % (hoop, radial))

        print("")
        print("== expected wall values ==")
        print("Kirsch hoop at r=a: %.6g Pa" % (-2.0 * SIG0))
        print("Kirsch u_a: %.9g m = %.6f mm" % (-SIG0 * A / (2.0 * G), -SIG0 * A / (2.0 * G) * 1000.0))
        return 0
    finally:
        odb.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
