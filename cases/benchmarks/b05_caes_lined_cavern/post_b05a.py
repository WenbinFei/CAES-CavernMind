# -*- coding: utf-8 -*-
"""Post-process B05a: steel/concrete/rock at representative radii vs 1D reference."""
from __future__ import print_function

import json
import math
import sys

from odbAccess import openOdb

ELEMS = {"steel_mid": 1, "steel_outer": 65, "concrete_mid": 257, "rock_mid": 385}


def principal(s11, s22, s12):
    mean = 0.5 * (s11 + s22)
    rad = math.sqrt((0.5 * (s11 - s22)) ** 2 + s12 * s12)
    return mean + rad, mean - rad


def main(argv):
    odb_path = argv[1] if len(argv) > 1 else "b05a_caes_pressure.odb"
    out_path = argv[2] if len(argv) > 2 else "b05a_results.json"
    ref = json.load(open("reference_b05a.json"))
    odb = openOdb(odb_path, readOnly=True)
    try:
        inst = odb.rootAssembly.instances.values()[0]
        fr = odb.steps["LOAD"].frames[-1]
        out = {}
        for name, e in ELEMS.items():
            for v in fr.fieldOutputs["S"].values:
                if int(v.elementLabel) == e:
                    d = [float(x) for x in v.data]
                    smax, smin = principal(d[0], d[1], d[3])
                    el = inst.getElementFromLabel(e)
                    conn = list(el.connectivity)
                    xs = [inst.getNodeFromLabel(n).coordinates[0] for n in conn]
                    ys = [inst.getNodeFromLabel(n).coordinates[1] for n in conn]
                    r = math.sqrt((sum(xs) / len(xs)) ** 2 + (sum(ys) / len(ys)) ** 2)
                    out[name + "_r_m"] = r
                    out[name + "_hoop_MPa"] = smax / 1e6
                    out[name + "_radial_MPa"] = smin / 1e6
                    out[name + "_s33_MPa"] = d[2] / 1e6
                    break
        u = None
        for v in fr.fieldOutputs["U"].values:
            if int(v.nodeLabel) == 1:
                u = float(v.data[0])
        out["u_inner_mm"] = u * 1000.0
        # reference comparison
        for name, refname in [("steel_mid", "steel_mid"), ("concrete_mid", "concrete_mid"),
                              ("rock_mid", "rock_mid")]:
            for q in ("hoop", "radial", "s33", "u"):
                key = "%s_%s_MPa" % (refname, q)
                if q == "u":
                    key = "%s_u_mm" % refname
                if key in ref:
                    out["ref_%s_%s" % (name, q)] = ref[key]
        out["ref_u_inner_mm"] = ref["inner_u_mm"]
        out["steel_thin_ring_upper_MPa"] = ref["steel_thin_ring_upper_MPa"]
        out["interface_ref_3_05_MPa"] = ref["interface_3_05_radial_MPa"]
        out["interface_ref_3_25_MPa"] = ref["interface_3_25_radial_MPa"]
        with open(out_path, "w") as fh:
            json.dump(out, fh, indent=1, sort_keys=True)
        print(json.dumps(out, indent=1, sort_keys=True))
        return 0
    finally:
        odb.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
