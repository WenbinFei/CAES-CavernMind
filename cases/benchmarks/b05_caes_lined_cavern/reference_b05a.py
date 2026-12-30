# -*- coding: utf-8 -*-
"""1D three-layer plane-strain Lame reference for B05a (internal pressure only)."""
from __future__ import print_function

import json

try:
    import numpy as np
except ImportError:
    np = None

A = 3.0
B = 3.05
C = 3.25
R = 30.0
P = 4.0e6
LAYERS = [
    ("steel", A, B, 210.0e9, 0.30),
    ("concrete", B, C, 30.0e9, 0.20),
    ("rock", C, R, 10.0e9, 0.25),
]


def solve_lame():
    n = len(LAYERS)
    m = 2 * n
    M = [[0.0] * m for _ in range(m)]
    rhs = [0.0] * m
    row = 0
    # inner sigma_r = -P
    a0 = LAYERS[0][1]
    M[row][0] = 1.0
    M[row][1] = -1.0 / (a0 * a0)
    rhs[row] = -P
    row += 1
    # outer sigma_r = 0
    bn = LAYERS[-1][2]
    M[row][2 * (n - 1)] = 1.0
    M[row][2 * (n - 1) + 1] = -1.0 / (bn * bn)
    rhs[row] = 0.0
    row += 1
    # interfaces
    for k in range(n - 1):
        r = LAYERS[k][2]
        E1, nu1 = LAYERS[k][3], LAYERS[k][4]
        E2, nu2 = LAYERS[k + 1][3], LAYERS[k + 1][4]
        # sigma_r continuity
        M[row][2 * k] = 1.0
        M[row][2 * k + 1] = -1.0 / (r * r)
        M[row][2 * (k + 1)] = -1.0
        M[row][2 * (k + 1) + 1] = 1.0 / (r * r)
        rhs[row] = 0.0
        row += 1
        # u continuity
        M[row][2 * k] = (1.0 + nu1) / E1 * (1.0 - 2.0 * nu1) * r
        M[row][2 * k + 1] = (1.0 + nu1) / E1 / r
        M[row][2 * (k + 1)] = -(1.0 + nu2) / E2 * (1.0 - 2.0 * nu2) * r
        M[row][2 * (k + 1) + 1] = -(1.0 + nu2) / E2 / r
        rhs[row] = 0.0
        row += 1
    if np is not None:
        x = np.linalg.solve(np.array(M), np.array(rhs))
    else:
        # simple Gaussian elimination
        for i in range(m):
            piv = max(range(i, m), key=lambda q: abs(M[q][i]))
            M[i], M[piv] = M[piv], M[i]
            rhs[i], rhs[piv] = rhs[piv], rhs[i]
            for q in range(i + 1, m):
                f = M[q][i] / M[i][i]
                for w in range(i, m):
                    M[q][w] -= f * M[i][w]
                rhs[q] -= f * rhs[i]
        x = [0.0] * m
        for i in range(m - 1, -1, -1):
            s = rhs[i] - sum(M[i][w] * x[w] for w in range(i + 1, m))
            x[i] = s / M[i][i]
    return [(float(x[2 * i]), float(x[2 * i + 1])) for i in range(n)]


def layer_at(r):
    for i, (name, a, b, E, nu) in enumerate(LAYERS):
        if a - 1e-12 <= r <= b + 1e-12:
            return i
    return len(LAYERS) - 1


def vals(AB, r):
    i = layer_at(r)
    A_, B_ = AB[i]
    E, nu = LAYERS[i][3], LAYERS[i][4]
    sr = A_ - B_ / (r * r)
    st = A_ + B_ / (r * r)
    sz = nu * (sr + st)
    u = (1.0 + nu) / E * ((1.0 - 2.0 * nu) * A_ * r + B_ / r)
    return sr, st, sz, u


def main():
    AB = solve_lame()
    out = {}
    for name, r in [("inner", A), ("steel_mid", 3.0125), ("steel_outer", B),
                    ("concrete_mid", 3.15), ("concrete_outer", C),
                    ("rock_mid", 3.30), ("rock_far", 10.0)]:
        sr, st, sz, u = vals(AB, r)
        out[name + "_r_m"] = r
        out[name + "_hoop_MPa"] = st / 1e6
        out[name + "_radial_MPa"] = sr / 1e6
        out[name + "_s33_MPa"] = sz / 1e6
        out[name + "_u_mm"] = u * 1000.0
    out["steel_thin_ring_upper_MPa"] = P * A / 0.05 / 1e6
    out["interface_3_05_radial_MPa"] = vals(AB, B)[0] / 1e6
    out["interface_3_25_radial_MPa"] = vals(AB, C)[0] / 1e6
    with open("reference_b05a.json", "w") as fh:
        json.dump(out, fh, indent=1, sort_keys=True)
    print(json.dumps(out, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
