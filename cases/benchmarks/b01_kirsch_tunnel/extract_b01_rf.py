# -*- coding: utf-8 -*-
"""Extract the HOLD-step reactions at the B01 hole surface (Abaqus Python 2.7).

The corner nodes lie on the symmetry planes: at node 1 (springline) only the
hole-normal RF1 is a hole reaction; RF2 is the symmetry reaction.  At node
NTH+1 (crown) only RF2 is the hole reaction.  Interior nodes get both
components.  This avoids applying the symmetry reaction twice when the hole
fix is removed but the symmetry BC remains.

Run: abq python extract_b01_rf.py b01_hold.odb HOLD b01_hold_rf.csv
"""
from __future__ import print_function

import csv
import sys

from odbAccess import openOdb

NTH = 64


def main(argv):
    odb_path = argv[1] if len(argv) > 1 else "b01_hold.odb"
    step_name = argv[2] if len(argv) > 2 else "HOLD"
    out_path = argv[3] if len(argv) > 3 else "b01_hold_rf.csv"

    odb = openOdb(odb_path, readOnly=True)
    try:
        step = odb.steps[step_name]
        frame = step.frames[-1]
        rf = frame.fieldOutputs["RF"]
        try:
            region = odb.rootAssembly.nodeSets["EXC"]
        except KeyError:
            region = None
            for inst_name in odb.rootAssembly.instances.keys():
                inst = odb.rootAssembly.instances[inst_name]
                if "EXC" in inst.nodeSets.keys():
                    region = inst.nodeSets["EXC"]
                    break
            if region is None:
                print("ERROR: EXC set not found; sets = %s" % list(odb.rootAssembly.nodeSets.keys()))
                return 2
        rf = rf.getSubset(region=region)
        rows = []
        for v in rf.values:
            n = int(v.nodeLabel)
            d = list(v.data)
            if n == 1:
                dofs = [1]
            elif n == NTH + 1:
                dofs = [2]
            else:
                dofs = [1, 2]
            for dof in dofs:
                if dof - 1 < len(d):
                    rows.append((n, dof, d[dof - 1]))
        with open(out_path, "wb") as fh:
            w = csv.writer(fh)
            w.writerow(["node", "dof", "rf"])
            for r in rows:
                w.writerow(r)
        sums = {1: 0.0, 2: 0.0}
        for n, dof, val in rows:
            sums[dof] = sums.get(dof, 0.0) + val
        print("values=%d sum RF1=%.10g RF2=%.10g" % (len(rows), sums.get(1, 0.0), sums.get(2, 0.0)))
        for n in (1, 2, NTH, NTH + 1):
            vals = [(d, v) for nn, d, v in rows if nn == n]
            print("node %d: %s" % (n, vals))
        print("wrote", out_path)
        return 0
    finally:
        odb.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
