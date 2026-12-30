# -*- coding: utf-8 -*-
"""Post-process B03 thermal bar and write a numeric result JSON.

Expected:
  sigma_xx = -E*alpha*dT = -120 MPa
  u2_total(y=0.1) = alpha*dT*(1+nu)*0.1 = 0.078 mm
  u2_thermal_only = alpha*dT*0.1 = 0.060 mm
  u2_poisson = -nu*sigma_xx/E*0.1 = 0.018 mm
  reaction = 1.2 MN
  ALLSE = 0.5*sigma*eps_elastic*V = 360 J
"""
from __future__ import print_function

import json
import math
import sys

from odbAccess import openOdb

E = 200.0e9
NU = 0.3
ALPHA = 1.2e-5
DT = 50.0
B = 0.1
H = 0.1
V = 1.0 * B * H


def get_set(odb, name):
    try:
        return odb.rootAssembly.nodeSets[name]
    except KeyError:
        for inst in odb.rootAssembly.instances.values():
            if name in inst.nodeSets.keys():
                return inst.nodeSets[name]
    raise RuntimeError("node set %s not found" % name)


def main(argv):
    odb_path = argv[1] if len(argv) > 1 else "b03_bar.odb"
    out_path = argv[2] if len(argv) > 2 else "b03_results.json"
    odb = openOdb(odb_path, readOnly=True)
    try:
        inst = odb.rootAssembly.instances.values()[0]
        frame = odb.steps["HEAT"].frames[-1]

        s11 = s22 = s33 = s12 = None
        for v in frame.fieldOutputs["S"].values:
            if int(v.elementLabel) == 5:
                d = list(v.data)
                s11, s22, s33, s12 = d[0], d[1], d[2], d[3]
                break
        if s11 is None:
            raise RuntimeError("element 5 not found")

        u2 = u3 = None
        for v in frame.fieldOutputs["U"].values:
            n = int(v.nodeLabel)
            d = list(v.data)
            if n == 23:
                u2 = d[1]
            elif n == 22:
                u3 = d[2]
        if u2 is None or u3 is None:
            raise RuntimeError("nodes 22/23 not found")

        rf = frame.fieldOutputs["RF"]
        rf0 = rf.getSubset(region=get_set(odb, "X0")).values
        rf1 = rf.getSubset(region=get_set(odb, "X1")).values
        r0 = sum(float(v.data[0]) for v in rf0)
        r1 = sum(float(v.data[0]) for v in rf1)

        res = {
            "nodes": len(inst.nodes),
            "elements": len(inst.elements),
            "sigma_xx_MPa": s11 / 1e6,
            "sigma_yy_MPa": s22 / 1e6,
            "sigma_zz_MPa": s33 / 1e6,
            "sigma_xy_MPa": s12 / 1e6,
            "u2_total_mm": u2 * 1000.0,
            "u3_total_mm": u3 * 1000.0,
            "u2_thermal_only_mm": ALPHA * DT * B * 1000.0,
            "u2_poisson_mm": (u2 - ALPHA * DT * B) * 1000.0,
            "reaction_x0_N": r0,
            "reaction_x1_N": r1,
            "reaction_expected_N": E * ALPHA * DT * B * H,
            "strain_energy_J": 0.5 * (E * ALPHA * DT) * (ALPHA * DT) * V,
            "sigma_expected_MPa": -E * ALPHA * DT / 1e6,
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
