# -*- coding: utf-8 -*-
"""Convert a nodal-reaction table (CSV) into an Abaqus *Cload block.

This is the bridge between "reaction forces extracted from a geostatic /
excavation ODB" and "nodal forces applied in the production model".

Input CSV (long format, one row per node/DOF):
    node,dof,rf
    ROCK-1.1,1,7184.05
    ROCK-1.1,2,-1200.0

`node` may be a bare label (1) or an instance-qualified label (ROCK-1.1).
If bare, use --node-prefix ROCK-1. to qualify it.

Sign convention: by default the RF value is written unchanged (the source
models do this). Use --flip only after you have verified the direction on a
small two-block or single-cavity test; see
knowledge/methods/stress_release.md section 3.4.

No Abaqus import, no solve, no file outside --out is written.
"""
from __future__ import print_function

import argparse
import csv
import sys


def parse_args(argv):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", help="input CSV with node,dof,rf columns")
    p.add_argument("--out", required=True, help="output text file for the *Cload block")
    p.add_argument("--node-col", default="node", help="node column name (default: node)")
    p.add_argument("--dof-col", default="dof", help="DOF column name (default: dof)")
    p.add_argument("--rf-col", default="rf", help="RF column name (default: rf)")
    p.add_argument("--node-prefix", default="", help="prefix for bare node labels, e.g. ROCK-1.")
    p.add_argument("--amplitude", default="", help="amplitude name; empty = no amplitude")
    p.add_argument("--scale", type=float, default=1.0, help="multiply RF by this (unit conversion)")
    p.add_argument("--flip", action="store_true", help="negate RF (only after verification)")
    p.add_argument("--precision", type=int, default=10, help="significant digits (default: 10)")
    p.add_argument("--allow-duplicates", action="store_true",
                   help="keep duplicate node/dof rows (default: error)")
    return p.parse_args(argv)


def main(argv=None):
    a = parse_args(argv)
    rows = []
    with open(a.csv, "r", encoding="utf-8-sig", newline="") as fh:
        rd = csv.DictReader(fh)
        need = {a.node_col, a.dof_col, a.rf_col}
        missing = need - set(rd.fieldnames or [])
        if missing:
            print("ERROR: missing columns %s; found %s" % (sorted(missing), rd.fieldnames), file=sys.stderr)
            return 2
        for i, r in enumerate(rd, 2):
            node = (r[a.node_col] or "").strip().strip('"')
            if not node:
                continue
            if a.node_prefix and "." not in node:
                node = a.node_prefix + node
            try:
                dof = int(float(r[a.dof_col]))
                rf = float(r[a.rf_col])
            except (TypeError, ValueError):
                print("ERROR: bad row %d: %r" % (i, r), file=sys.stderr)
                return 2
            rows.append((node, dof, rf))

    if not rows:
        print("ERROR: no data rows", file=sys.stderr)
        return 2

    seen = {}
    for node, dof, rf in rows:
        key = (node, dof)
        if key in seen and not a.allow_duplicates:
            print("ERROR: duplicate node/dof %s,%d (rows would be added by Abaqus)" % key, file=sys.stderr)
            return 2
        seen[key] = seen.get(key, 0) + 1

    sign = -1.0 if a.flip else 1.0
    vals = []
    sums = {}
    for node, dof, rf in rows:
        v = sign * a.scale * rf
        vals.append((node, dof, v))
        sums[dof] = sums.get(dof, 0.0) + v

    fmt = "%." + str(a.precision) + "g"
    lines = []
    if a.amplitude:
        lines.append("*Cload, amplitude=%s" % a.amplitude)
    else:
        lines.append("*Cload")
    for node, dof, v in vals:
        lines.append("%s, %d, %s" % (node, dof, fmt % v))

    with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")

    print("rows: %d  nodes: %d  dofs: %s" % (len(rows), len(seen), sorted(set(d for _, d, _ in rows))))
    print("sum by dof: %s" % {k: round(v, 6) for k, v in sorted(sums.items())})
    print("|F| min/max: %s / %s" % (fmt % min(v for _, _, v in vals), fmt % max(v for _, _, v in vals)))
    print("wrote: %s" % a.out)
    if a.flip:
        print("NOTE: --flip was used; verify the direction on a small test.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
