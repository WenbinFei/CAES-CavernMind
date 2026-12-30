# -*- coding: utf-8 -*-
"""B05b mech: verify NT transfer, thermal-only vs total, pressure increment vs B05a."""
from __future__ import print_function

import json
import math
import sys

from odbAccess import openOdb

ELEMS = {"steel_inner": 1, "steel_outer": 65, "concrete_inner": 129,
         "concrete_mid": 257, "rock_mid": 385}
NODES = {"inner": 1, "steel_concrete": 131, "concrete_rock": 391, "outer": 2341}


def comps(frame, e):
    for v in frame.fieldOutputs["S"].values:
        if int(v.elementLabel) == e:
            d = [float(x) for x in v.data]
            return d[0], d[1], d[2], d[3]
    return None


def nt(frame, n):
    fo = frame.fieldOutputs["NT"] if "NT" in frame.fieldOutputs.keys() else frame.fieldOutputs["NT11"]
    for v in fo.values:
        if int(v.nodeLabel) == n:
            return float(v.data)
    return None


def main(argv):
    odb = openOdb(argv[1] if len(argv) > 1 else "b05b_mech.odb", readOnly=True)
    heat = openOdb("b05b_heat.odb", readOnly=True)
    try:
        fr_t = odb.steps["TEMP"].frames[-1]
        fr_l = odb.steps["LOAD"].frames[-1]
        fr_h = heat.steps["HEAT"].frames[-1]
        out = {}
        # NT transfer check
        max_dnt = 0.0
        for n in NODES.values():
            a = nt(fr_l, n)
            b = nt(fr_h, n)
            out["NT_load_%d_C" % n] = a
            out["NT_heat_%d_C" % n] = b
            max_dnt = max(max_dnt, abs(a - b))
        out["max_NT_difference_K"] = max_dnt
        # stress components at theta=0: S11 radial, S22 hoop, S33 axial
        for name, e in ELEMS.items():
            for tag, fr in (("temp", fr_t), ("load", fr_l)):
                d = comps(fr, e)
                out["%s_%s_S11_MPa" % (name, tag)] = d[0] / 1e6
                out["%s_%s_S22_MPa" % (name, tag)] = d[1] / 1e6
                out["%s_%s_S33_MPa" % (name, tag)] = d[2] / 1e6
            out["%s_pressure_increment_S11_MPa" % name] = (comps(fr_l, e)[0] - comps(fr_t, e)[0]) / 1e6
            out["%s_pressure_increment_S22_MPa" % name] = (comps(fr_l, e)[1] - comps(fr_t, e)[1]) / 1e6
            out["%s_pressure_increment_S33_MPa" % name] = (comps(fr_l, e)[2] - comps(fr_t, e)[2]) / 1e6
        # inner displacement
        for tag, fr in (("temp", fr_t), ("load", fr_l)):
            for v in fr.fieldOutputs["U"].values:
                if int(v.nodeLabel) == 1:
                    out["u_inner_%s_mm" % tag] = float(v.data[0]) * 1000.0
                    break
        # B05a pressure-only components at the same elements
        b05 = openOdb(r"b05a_caes_pressure.odb", readOnly=True)
        try:
            fr_p = b05.steps["LOAD"].frames[-1]
            for name, e in ELEMS.items():
                if e in (1, 257, 385):
                    d = comps(fr_p, e)
                    out["b05a_%s_S11_MPa" % name] = d[0] / 1e6
                    out["b05a_%s_S22_MPa" % name] = d[1] / 1e6
                    out["b05a_%s_S33_MPa" % name] = d[2] / 1e6
        finally:
            b05.close()
        with open("b05b_mech_results.json", "w") as fh:
            json.dump(out, fh, indent=1, sort_keys=True)
        print(json.dumps(out, indent=1, sort_keys=True))
        return 0
    finally:
        heat.close()
        odb.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv))

