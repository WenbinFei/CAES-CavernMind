# -*- coding: utf-8 -*-
"""Post-process B03 2D plane-strain block and write numeric results."""
from __future__ import print_function

import json
import sys

from odbAccess import openOdb

E = 200.0e9
NU = 0.3
ALPHA = 1.2e-5
DT = 50.0
H = 0.1
THICK = 1.0


def get_set(odb, name):
    try:
        return odb.rootAssembly.nodeSets[name]
    except KeyError:
        for inst in odb.rootAssembly.instances.values():
            if name in inst.nodeSets.keys():
                return inst.nodeSets[name]
    raise RuntimeError("node set %s not found" % name)


def main(argv):
    odb_path = argv[1] if len(argv) > 1 else "b03_2d.odb"
    out_path = argv[2] if len(argv) > 2 else "b03_2d_results.json"
    odb = openOdb(odb_path, readOnly=True)
    try:
        inst = odb.rootAssembly.instances.values()[0]
        frame = odb.steps["HEAT"].frames[-1]
        s11 = s22 = s33 = s12 = None
        for v in frame.fieldOutputs["S"].values:
            if int(v.elementLabel) == 1:
                d = list(v.data)
                s11, s22, s33, s12 = d[0], d[1], d[2], d[3]
                break
        if s11 is None:
            raise RuntimeError("element 1 not found")
        u2 = None
        for v in frame.fieldOutputs["U"].values:
            if int(v.nodeLabel) == 18:
                u2 = list(v.data)[1]
                break
        if u2 is None:
            raise RuntimeError("node 18 not found")
        rf = frame.fieldOutputs["RF"]
        r0 = sum(float(v.data[0]) for v in rf.getSubset(region=get_set(odb, "X0")).values)
        r1 = sum(float(v.data[0]) for v in rf.getSubset(region=get_set(odb, "X1")).values)
        res = {
            "nodes": len(inst.nodes),
            "elements": len(inst.elements),
            "sigma_xx_MPa": s11 / 1e6,
            "sigma_yy_MPa": s22 / 1e6,
            "sigma_zz_MPa": s33 / 1e6,
            "sigma_xy_MPa": s12 / 1e6,
            "u2_mm": u2 * 1000.0,
            "u2_expected_mm": (1.0 + NU) / (1.0 - NU) * ALPHA * DT * H * 1000.0,
            "reaction_x0_N": r0,
            "reaction_x1_N": r1,
            "reaction_expected_N": E * ALPHA * DT / (1.0 - NU) * H * THICK,
            "sigma_expected_MPa": -E * ALPHA * DT / (1.0 - NU) / 1e6,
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
