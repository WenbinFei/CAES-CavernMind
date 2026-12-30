# -*- coding: utf-8 -*-
"""Post-process B05b heat: NT at inner/interface/outer, compare cylindrical 1D."""
from __future__ import print_function

import json
import math
import sys

from odbAccess import openOdb

NODES = {"inner": 1, "steel_concrete": 131, "concrete_rock": 391, "outer": 2341}


def main(argv):
    odb_path = argv[1] if len(argv) > 1 else "b05b_heat.odb"
    out_path = argv[2] if len(argv) > 2 else "b05b_heat_results.json"
    ref = json.load(open("reference_b05b_heat.json"))
    odb = openOdb(odb_path, readOnly=True)
    try:
        fr = odb.steps["HEAT"].frames[-1]
        nt = {}
        nt_field = fr.fieldOutputs["NT"] if "NT" in fr.fieldOutputs.keys() else fr.fieldOutputs["NT11"]
        for v in nt_field.values:
            n = int(v.nodeLabel)
            if n in NODES.values():
                nt[n] = float(v.data)
        out = {}
        for name, n in NODES.items():
            out[name + "_node"] = n
            out[name + "_NT_C"] = nt[n]
        # HFL at element 1 (steel inner layer)
        hfl = None
        for v in fr.fieldOutputs["HFL"].values:
            if int(v.elementLabel) == 1:
                d = [float(x) for x in v.data]
                hfl = math.sqrt(sum(x * x for x in d[:2]))
                break
        out["hfl_elem1_W_m2"] = hfl
        out["ref_T_inner_C"] = ref["T_inner_C"]
        out["ref_T_steel_concrete_C"] = ref["T_steel_concrete_C"]
        out["ref_T_concrete_rock_C"] = ref["T_concrete_rock_C"]
        out["ref_T_outer_C"] = ref["T_outer_C"]
        out["ref_q_inner_W_m2"] = ref["q_inner_W_m2"]
        out["ref_Q_W_per_m"] = ref["Q_W_per_m"]
        out["inner_deviation_K"] = out["inner_NT_C"] - ref["T_inner_C"]
        out["steel_concrete_deviation_K"] = out["steel_concrete_NT_C"] - ref["T_steel_concrete_C"]
        out["concrete_rock_deviation_K"] = out["concrete_rock_NT_C"] - ref["T_concrete_rock_C"]
        out["hfl_deviation_percent"] = (hfl - ref["q_inner_W_m2"]) / ref["q_inner_W_m2"] * 100.0
        with open(out_path, "w") as fh:
            json.dump(out, fh, indent=1, sort_keys=True)
        print(json.dumps(out, indent=1, sort_keys=True))
        return 0
    finally:
        odb.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
