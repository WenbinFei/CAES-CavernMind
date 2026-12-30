# -*- coding: utf-8 -*-
"""Post-process a B04 release-path variant (NL=1)."""
from __future__ import print_function

import json
import math
import sys

from odbAccess import openOdb

T_LIN = 0.2


def principal(s11, s22, s12):
    mean = 0.5 * (s11 + s22)
    rad = math.sqrt((0.5 * (s11 - s22)) ** 2 + s12 * s12)
    return mean + rad, mean - rad


def stress_at(frame, elem):
    for v in frame.fieldOutputs["S"].values:
        if int(v.elementLabel) == elem:
            d = [float(x) for x in v.data]
            return principal(d[0], d[1], d[3]), d[2]
    return None, None


def u_at(frame, node):
    for v in frame.fieldOutputs["U"].values:
        if int(v.nodeLabel) == node:
            return [float(x) for x in v.data]
    return None


def main(argv):
    odb_path = argv[1] if len(argv) > 1 else "b04_rel80.odb"
    rel_step = argv[2] if len(argv) > 2 else "REL-80"
    out_path = argv[3] if len(argv) > 3 else "b04_rel80_results.json"
    odb = openOdb(odb_path, readOnly=True)
    try:
        inst = odb.rootAssembly.instances.values()[0]
        # lining mid radius from element 1
        el = inst.getElementFromLabel(1)
        conn = list(el.connectivity)
        xs = [inst.getNodeFromLabel(n).coordinates[0] for n in conn]
        ys = [inst.getNodeFromLabel(n).coordinates[1] for n in conn]
        r_lin = math.sqrt((sum(xs) / len(xs)) ** 2 + (sum(ys) / len(ys)) ** 2)

        fr_rel = odb.steps[rel_step].frames[-1]
        s_rock_rel, _ = stress_at(fr_rel, 65)
        u_rel = u_at(fr_rel, 66)

        fr = odb.steps["REL-100"].frames[-1]
        s1, s33_1 = stress_at(fr, 1)
        s24, s33_24 = stress_at(fr, 24)
        s_rock, _ = stress_at(fr, 65)
        u_if = u_at(fr, 66)
        u_in = u_at(fr, 1)

        res = {
            "release_percent": float(rel_step.split("-")[1]),
            "lining_r_m": r_lin,
            "at_release_rock_hoop_MPa": None if s_rock_rel is None else min(s_rock_rel) / 1e6,
            "at_release_u_if_x_mm": None if u_rel is None else u_rel[0] * 1000.0,
            "final_lining_hoop_e1_MPa": min(s1) / 1e6,
            "final_lining_radial_e1_MPa": max(s1) / 1e6,
            "final_lining_pressure_e1_MPa": -min(s1) * T_LIN / r_lin / 1e6,
            "final_lining_hoop_e24_MPa": min(s24) / 1e6,
            "final_lining_pressure_e24_MPa": -min(s24) * T_LIN / r_lin / 1e6,
            "final_lining_s33_MPa": s33_1 / 1e6,
            "final_rock_hoop_MPa": min(s_rock) / 1e6,
            "final_rock_radial_MPa": max(s_rock) / 1e6,
            "final_u_if_x_mm": u_if[0] * 1000.0,
            "final_u_in_x_mm": u_in[0] * 1000.0,
        }
        with open(out_path, "w") as fh:
            json.dump(res, fh, indent=1, sort_keys=True)
        print(json.dumps(res, indent=1, sort_keys=True))
        return 0
    finally:
        odb.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
