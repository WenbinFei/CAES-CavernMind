# -*- coding: utf-8 -*-
"""Post-process B03 2D fully constrained block and write numeric results."""
from __future__ import print_function

import json
import sys

from odbAccess import openOdb

E = 200.0e9
NU = 0.3
ALPHA = 1.2e-5
DT = 50.0
H = 0.1
L = 1.0


def get_set(odb, name):
    try:
        return odb.rootAssembly.nodeSets[name]
    except KeyError:
        for inst in odb.rootAssembly.instances.values():
            if name in inst.nodeSets.keys():
                return inst.nodeSets[name]
    raise RuntimeError("node set %s not found" % name)


def main(argv):
    odb_path = argv[1] if len(argv) > 1 else "b03_2d_fixed.odb"
    out_path = argv[2] if len(argv) > 2 else "b03_2d_fixed_results.json"
    odb = openOdb(odb_path, readOnly=True)
    try:
        inst = odb.rootAssembly.instances.values()[0]
        frame = odb.steps["HEAT"].frames[-1]
        s11 = s22 = s33 = s12 = None
        for v in frame.fieldOutputs["S"].values:
            if int(v.elementLabel) == 1:
                d = [float(x) for x in v.data]
                s11, s22, s33, s12 = d[0], d[1], d[2], d[3]
                break
        if s11 is None:
            raise RuntimeError("element 1 not found")
        u1 = u2 = None
        for v in frame.fieldOutputs["U"].values:
            if int(v.nodeLabel) == 18:
                d = [float(x) for x in v.data]
                u1, u2 = d[0], d[1]
                break
        if u1 is None:
            raise RuntimeError("node 18 not found")
        rf = frame.fieldOutputs["RF"]
        r_x0 = sum(float(v.data[0]) for v in rf.getSubset(region=get_set(odb, "X0")).values)
        r_x1 = sum(float(v.data[0]) for v in rf.getSubset(region=get_set(odb, "X1")).values)
        r_y0 = sum(float(v.data[1]) for v in rf.getSubset(region=get_set(odb, "Y0")).values)
        r_y1 = sum(float(v.data[1]) for v in rf.getSubset(region=get_set(odb, "Y1")).values)
        sig = -E * ALPHA * DT / (1.0 - 2.0 * NU)
        res = {
            "nodes": len(inst.nodes),
            "elements": len(inst.elements),
            "sigma_xx_MPa": s11 / 1e6,
            "sigma_yy_MPa": s22 / 1e6,
            "sigma_zz_MPa": s33 / 1e6,
            "sigma_xy_MPa": s12 / 1e6,
            "sigma_expected_MPa": sig / 1e6,
            "sigma_mises_MPa": abs(s11 - s22) / 1e6,
            "u1_m": u1,
            "u2_m": u2,
            "reaction_x0_N": r_x0,
            "reaction_x1_N": r_x1,
            "reaction_y0_N": r_y0,
            "reaction_y1_N": r_y1,
            "reaction_x_expected_N": abs(sig) * H * 1.0,
            "reaction_y_expected_N": abs(sig) * L * 1.0,
        }
        with open(out_path, "w") as fh:
            json.dump(res, fh, indent=1, sort_keys=True)
        print(json.dumps(res, indent=1, sort_keys=True))
        print("wrote", out_path)
        return 0
    finally:
        odb.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
