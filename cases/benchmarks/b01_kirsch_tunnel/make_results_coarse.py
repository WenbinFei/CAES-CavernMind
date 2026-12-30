# -*- coding: utf-8 -*-
"""Compare B01 fine (NTH=64) and coarse (NTH=32) meshes using principal stresses.

Run: abq python make_results_coarse.py
Writes b01_coarse_results.json (all numeric).
"""
from __future__ import print_function

import json
import math
import sys

from odbAccess import openOdb

A = 3.0
E = 10.0e9
NU = 0.25
SIG0 = 1.0e6
G = E / (2.0 * (1.0 + NU))


def kirsch(r):
    return (-SIG0 * (1.0 + (A / r) ** 2), -SIG0 * (1.0 - (A / r) ** 2))


def extract(path, nth, node45):
    odb = openOdb(path, readOnly=True)
    try:
        inst = odb.rootAssembly.instances.values()[0]
        frame = odb.steps["RELEASE"].frames[-1]
        u45 = None
        for v in frame.fieldOutputs["U"].values:
            if int(v.nodeLabel) == node45:
                d = list(v.data)
                u45 = math.sqrt(d[0] ** 2 + d[1] ** 2)
        hoops = []
        radials = []
        r_ip = None
        for v in frame.fieldOutputs["S"].values:
            e = int(v.elementLabel)
            if e not in (1, nth):
                continue
            el = inst.getElementFromLabel(e)
            conn = list(el.connectivity)
            xs = [inst.getNodeFromLabel(n).coordinates[0] for n in conn]
            ys = [inst.getNodeFromLabel(n).coordinates[1] for n in conn]
            cx = sum(xs) / len(xs)
            cy = sum(ys) / len(ys)
            r_ip = math.sqrt(cx * cx + cy * cy)
            s11, s22, s33, s12 = list(v.data)[:4]
            mean = 0.5 * (s11 + s22)
            rad = math.sqrt((0.5 * (s11 - s22)) ** 2 + s12 ** 2)
            smax = mean + rad
            smin = mean - rad
            hoops.append(smin)   # more compressive = hoop
            radials.append(smax)  # less compressive = radial
        if u45 is None or not hoops or r_ip is None:
            raise RuntimeError("extraction failed for %s" % path)
        return {
            "u45_m": u45,
            "hoop_Pa": sum(hoops) / len(hoops),
            "radial_Pa": sum(radials) / len(radials),
            "r_ip_m": r_ip,
        }
    finally:
        odb.close()


def main():
    fine = extract("b01_release.odb", 64, 33)
    coarse = extract("b01_coarse.odb", 32, 17)
    fh_t, fr_t = kirsch(fine["r_ip_m"])
    ch_t, cr_t = kirsch(coarse["r_ip_m"])
    u_t = -SIG0 * A / (2.0 * G)

    res = {
        "fine_nodes": 3965,
        "fine_elements": 3840,
        "coarse_nodes": 1023,
        "coarse_elements": 960,
        "fine_ip_radius_m": fine["r_ip_m"],
        "coarse_ip_radius_m": coarse["r_ip_m"],
        "fine_hoop_MPa": fine["hoop_Pa"] / 1e6,
        "coarse_hoop_MPa": coarse["hoop_Pa"] / 1e6,
        "kirsch_fine_hoop_MPa": fh_t / 1e6,
        "kirsch_coarse_hoop_MPa": ch_t / 1e6,
        "fine_hoop_deviation_percent": (fine["hoop_Pa"] - fh_t) / abs(fh_t) * 100.0,
        "coarse_hoop_deviation_percent": (coarse["hoop_Pa"] - ch_t) / abs(ch_t) * 100.0,
        "fine_radial_MPa": fine["radial_Pa"] / 1e6,
        "coarse_radial_MPa": coarse["radial_Pa"] / 1e6,
        "kirsch_fine_radial_MPa": fr_t / 1e6,
        "kirsch_coarse_radial_MPa": cr_t / 1e6,
        "fine_radial_deviation_percent": (fine["radial_Pa"] - fr_t) / abs(fr_t) * 100.0,
        "coarse_radial_deviation_percent": (coarse["radial_Pa"] - cr_t) / abs(cr_t) * 100.0,
        "fine_displacement_mm": -fine["u45_m"] * 1000.0,
        "coarse_displacement_mm": -coarse["u45_m"] * 1000.0,
        "kirsch_displacement_mm": u_t * 1000.0,
        "fine_displacement_deviation_percent": (fine["u45_m"] - abs(u_t)) / abs(u_t) * 100.0,
        "coarse_displacement_deviation_percent": (coarse["u45_m"] - abs(u_t)) / abs(u_t) * 100.0,
        "hoop_change_percent": (coarse["hoop_Pa"] - fine["hoop_Pa"]) / abs(fine["hoop_Pa"]) * 100.0,
        "radial_change_percent": (coarse["radial_Pa"] - fine["radial_Pa"]) / abs(fine["radial_Pa"]) * 100.0,
        "displacement_change_percent": (coarse["u45_m"] - fine["u45_m"]) / abs(fine["u45_m"]) * 100.0,
    }
    with open("b01_coarse_results.json", "w") as fh:
        json.dump(res, fh, indent=1, sort_keys=True)
    print(json.dumps(res, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
