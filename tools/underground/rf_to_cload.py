# -*- coding: utf-8 -*-
"""Convert a nodal-reaction table (CSV) into an Abaqus *Cload block.

This is the bridge between "reaction forces extracted from a geostatic /
excavation ODB" and "nodal forces applied in the production model".

Input CSV: checked odb_rf_export long format or legacy node/dof/rf rows:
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
import math
import re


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
    return p.parse_args(argv)


META = ('odb', 'step', 'frame', 'region', 'dofs', 'node_count')


def read_rows(a):
    rows, seen, coords = [], set(), {}
    source = None
    with open(a.csv, encoding='utf-8-sig', newline='') as fh:
        rd = csv.DictReader(fh)
        need = {a.node_col, a.dof_col, a.rf_col}
        fields = rd.fieldnames or []
        if len(need) != 3 or not need.issubset(fields) or len(set(fields)) != len(fields):
            raise ValueError('expected distinct node,dof,rf columns; legacy wide CSV requires reviewed conversion')
        standard = bool(set(META).intersection(fields))
        if standard and not set(META + ('x', 'y', 'z')).issubset(fields):
            raise ValueError('incomplete RF source or coordinate columns')
        if standard and (a.node_prefix or (a.node_col, a.dof_col, a.rf_col) != ('node', 'dof', 'rf')):
            raise ValueError('standard RF table already has qualified nodes and fixed columns')
        for i, r in enumerate(rd, 2):
            if None in r or None in r.values():
                raise ValueError('bad column count: row %d' % i)
            node = r[a.node_col].strip()
            if a.node_prefix and '.' not in node:
                node = a.node_prefix + node
            if not re.fullmatch(r'(?:[^.,*\s]+\.)?[1-9]\d*', node):
                raise ValueError('invalid node label: row %d' % i)
            token = r[a.dof_col].strip()
            if token not in ('1', '2', '3'):
                raise ValueError('expected translational DOF 1, 2 or 3: row %d' % i)
            dof, rf = int(token), float(r[a.rf_col])
            key = node.upper(), dof
            if key in seen or not math.isfinite(rf):
                raise ValueError('duplicate node/DOF or non-finite RF: row %d' % i)
            seen.add(key)
            if standard:
                meta = tuple(r[k].strip() for k in META)
                if not all(meta) or (source is not None and meta != source) or '.' not in node:
                    raise ValueError('missing or mixed RF source: row %d' % i)
                source = meta
                xyz = tuple(float(r[k]) for k in ('x', 'y', 'z') if k != 'z' or r[k].strip())
                if not all(map(math.isfinite, xyz)) or coords.setdefault(key[0], xyz) != xyz:
                    raise ValueError('inconsistent node coordinates: row %d' % i)
            rows.append((node, dof, rf))
    if not rows:
        raise ValueError('no data rows')
    if source:
        odb, step, frame, region, raw_dofs, count = source
        dofs = [int(k) for k in raw_dofs.split(',')]
        if (not frame.isdecimal() or len(coords) != int(count) or len(dofs) != len(set(dofs)) or
                seen != {(node, d) for node in coords for d in dofs}):
            raise ValueError('RF node or DOF coverage does not match declaration')
        print('source: %s / %s / frame %s / %s' % (odb, step, frame, region))
    else:
        print('Legacy table: verify source, instance, coordinates and coverage separately.')
    return rows


def main(argv=None):
    a = parse_args(argv)
    try:
        if not math.isfinite(a.scale) or a.scale <= 0 or not 1 <= a.precision <= 17:
            raise ValueError('positive finite scale and precision 1..17 required; use --flip for sign')
        if any(c in a.amplitude for c in ',\r\n*'):
            raise ValueError('invalid amplitude name')
        rows = read_rows(a)
        scale = -a.scale if a.flip else a.scale
        fmt = '%%.%dg' % a.precision
        vals = [(node, dof, fmt % (scale * rf)) for node, dof, rf in rows]
        if not all(math.isfinite(float(v)) for _, _, v in vals):
            raise ValueError('scaled RF out of range')
        dofs = sorted({d for _, d, _ in vals})
        sums = {d: math.fsum(float(v) for _, k, v in vals if k == d) for d in dofs}
        with open(a.out, 'x', encoding='utf-8', newline='\n') as fh:
            fh.write('*Cload' + (', amplitude=' + a.amplitude if a.amplitude else '') + '\n')
            for row in vals:
                fh.write('%s, %d, %s\n' % row)
        print('rows: %d  nodes: %d  dofs: %s' % (len(rows), len({n.upper() for n, _, _ in rows}), dofs))
        print('sum by dof (written): %s' % sums)
        print('wrote: %s' % a.out)
        return 0
    except (OSError, ValueError, OverflowError, csv.Error) as exc:
        print('ERROR: %s' % exc, file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
