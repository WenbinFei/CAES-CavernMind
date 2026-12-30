# -*- coding: utf-8 -*-
"""Post-process B04 thickness variants (NL lining layers)."""
from __future__ import print_function

import json
import math
import sys

from odbAccess import openOdb

NTH = 64
T_TOTAL = 0.2


def principal(s11, s22, s12):
    mean = 0.5 * (s11 + s22)
    rad = math.sqrt((0.5 * (s11 - s22)) ** 2 + s12 * s12)
    return mean + rad, mean - rad


def main(argv):
    odb_path = argv[1] if len(argv) > 1 else "b04_lining4.odb"
    nl = int(argv[2]) if len(argv) > 2 else 4
    out_path = argv[3] if len(argv) > 3 else "b04_lining4_results.json"
    odb = openOdb(odb_path, readOnly=True)
    try:
        inst = odb.rootAssembly.instances.values()[0]
        fr = odb.steps["REL-100"].frames[-1]
        hoops = []
        radials = []
        s33s = []
        for layer in range(nl):
            for j in (0, 23):
                e = 1 + layer * NTH + j
                for v in fr.fieldOutputs["S"].values:
                    if int(v.elementLabel) == e:
                        d = [float(x) for x in v.data]
                        smax, smin = principal(d[0], d[1], d[3])
                        hoops.append(smin)
                        radials.append(smax)
                        s33s.append(d[2])
                        break
        # lining mid radius from element 1
        el = inst.getElementFromLabel(1)
        conn = list(el.connectivity)
        xs = [inst.getNodeFromLabel(n).coordinates[0] for n in conn]
        ys = [inst.getNodeFromLabel(n).coordinates[1] for n in conn]
        r_lin = math.sqrt((sum(xs) / len(xs)) ** 2 + (sum(ys) / len(ys)) ** 2)
        avg_hoop = sum(hoops) / len(hoops)
        # rock first element
        rock_e = nl * NTH + 1
        s_rock = None
        for v in fr.fieldOutputs["S"].values:
            if int(v.elementLabel) == rock_e:
                d = [float(x) for x in v.data]
                s_rock = principal(d[0], d[1], d[3])
                break
        u_if = u_in = None
        iface_node = 1 + nl * (NTH + 1)
        for v in fr.fieldOutputs["U"].values:
            n = int(v.nodeLabel)
            if n == iface_node:
                u_if = [float(x) for x in v.data]
            elif n == 1:
                u_in = [float(x) for x in v.data]
        res = {
            "nl": nl,
            "lining_r_m": r_lin,
            "layer_hoops_MPa": [x / 1e6 for x in hoops],
            "layer_radials_MPa": [x / 1e6 for x in radials],
            "avg_lining_hoop_MPa": avg_hoop / 1e6,
            "avg_lining_pressure_MPa": -avg_hoop * T_TOTAL / r_lin / 1e6,
            "avg_lining_s33_MPa": sum(s33s) / len(s33s) / 1e6,
            "rock_hoop_MPa": min(s_rock) / 1e6,
            "rock_radial_MPa": max(s_rock) / 1e6,
            "u_if_x_mm": u_if[0] * 1000.0,
            "u_in_x_mm": u_in[0] * 1000.0,
        }
        with open(out_path, "w") as fh:
            json.dump(res, fh, indent=1, sort_keys=True)
        print(json.dumps(res, indent=1, sort_keys=True))
        return 0
    finally:
        odb.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
