# -*- coding: utf-8 -*-
"""Build an Abaqus *Amplitude block for staged stress release.

The amplitude stores the *remaining support fraction* (YLSF), not the
released fraction.  release=65 means YLSF=0.35.

Synthetic example:
    python amplitude_release.py --name REL --times 0,1,2,3,4,5 --release 0,0,0,40,40,100 --apply-at 2

Writes:
    *Amplitude, name=REL, time=TOTAL TIME
    0, 0, 1, 0, 2, 1, 3, 0.6, 4, 0.6, 5, 0

No Abaqus import, no solve.
"""
from __future__ import print_function

import argparse
import sys


def parse_list(s):
    return [float(x.strip()) for x in s.split(",") if x.strip() != ""]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--name", default="REL", help="amplitude name (default: REL)")
    p.add_argument("--times", required=True, help="comma-separated total times, e.g. 0,1,2,3")
    p.add_argument("--release", required=True, help="comma-separated cumulative release percentages, e.g. 0,0,0,65")
    p.add_argument("--time", default="TOTAL TIME", help="TOTAL TIME (default) or STEP TIME")
    p.add_argument("--apply-at", type=float, default=None,
                   help="before this total time the amplitude is 0 (load not yet applied); "
                        "use this when the cload is defined in an earlier step")
    p.add_argument("--out", default="", help="output file; empty = stdout")
    p.add_argument("--per-line", type=int, default=8, help="pairs per line (default: 8)")
    a = p.parse_args(argv)

    times = parse_list(a.times)
    rel = parse_list(a.release)
    if len(times) != len(rel):
        print("ERROR: --times and --release must have the same length (%d vs %d)" % (len(times), len(rel)), file=sys.stderr)
        return 2
    if len(times) < 2:
        print("ERROR: need at least two points", file=sys.stderr)
        return 2
    for i in range(1, len(times)):
        if times[i] <= times[i - 1]:
            print("ERROR: times must be strictly increasing at index %d" % i, file=sys.stderr)
            return 2
    for i in range(1, len(rel)):
        if rel[i] < rel[i - 1] - 1e-12:
            print("ERROR: release must be non-decreasing (got %.6g -> %.6g)" % (rel[i - 1], rel[i]), file=sys.stderr)
            return 2
    for r in rel:
        if r < 0.0 or r > 100.0:
            print("ERROR: release must be within 0..100 (got %.6g)" % r, file=sys.stderr)
            return 2

    remain = [1.0 - r / 100.0 for r in rel]
    pairs = []
    for t, y in zip(times, remain):
        if a.apply_at is not None and t < a.apply_at - 1e-12:
            y = 0.0
        pairs.append("%s, %s" % (("%.10g" % t), ("%.10g" % y)))

    lines = ["*Amplitude, name=%s, time=%s" % (a.name, a.time)]
    for i in range(0, len(pairs), a.per_line):
        lines.append(", ".join(pairs[i:i + a.per_line]))
    text = "\n".join(lines) + "\n"

    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        print("wrote: %s" % a.out)
    else:
        sys.stdout.write(text)
    print("points: %d  release: %s  remaining: %s%s" % (
        len(times), rel, ["%.6g" % y for y in remain],
        "  apply_at=%g" % a.apply_at if a.apply_at is not None else ""), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
