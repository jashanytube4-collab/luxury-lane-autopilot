"""Sample-size gate for experiment reading (brain task sci-E30).

An A/B result is only a result when BOTH variants have enough impressions.
Below MIN_IMPRESSIONS per variant the answer is INCONCLUSIVE - keep running
or extend, never keep/undo on noise.  Above it, a two-proportion z-test on
CTR (clicks/impressions) decides WIN/LOSS/FLAT at 95 %.

CLI: python -m tools.exp_gate <impr_A> <clicks_A> <impr_B> <clicks_B> [min_impr]
"""
from __future__ import annotations

import math
import sys

MIN_IMPRESSIONS = 2000
Z_95 = 1.96


def verdict(impr_a: int, clicks_a: int, impr_b: int, clicks_b: int,
            min_impr: int = MIN_IMPRESSIONS) -> dict:
    """A = control, B = variant. Returns {verdict, ctr_a, ctr_b, lift, z, note}."""
    out = {"verdict": "INCONCLUSIVE", "ctr_a": 0.0, "ctr_b": 0.0,
           "lift": 0.0, "z": 0.0, "note": ""}
    if impr_a <= 0 or impr_b <= 0:
        out["note"] = "no impressions on at least one variant"
        return out
    ca, cb = clicks_a / impr_a, clicks_b / impr_b
    out["ctr_a"], out["ctr_b"] = round(ca, 5), round(cb, 5)
    out["lift"] = round((cb - ca) / ca, 4) if ca > 0 else 0.0
    if min(impr_a, impr_b) < min_impr:
        out["note"] = (f"need >= {min_impr} impressions per variant, have "
                       f"{impr_a}/{impr_b}: keep running, do not keep/undo yet")
        return out
    pool = (clicks_a + clicks_b) / (impr_a + impr_b)
    se = math.sqrt(pool * (1 - pool) * (1 / impr_a + 1 / impr_b))
    z = (cb - ca) / se if se > 0 else 0.0
    out["z"] = round(z, 3)
    if z >= Z_95:
        out["verdict"], out["note"] = "WIN", "variant CTR higher at 95 %: keep, push further"
    elif z <= -Z_95:
        out["verdict"], out["note"] = "LOSS", "variant CTR lower at 95 %: undo"
    else:
        out["verdict"], out["note"] = "FLAT", "no significant difference: keep cheaper/simpler, move on"
    return out


def main(argv: list[str]) -> int:
    if len(argv) < 4:
        print(__doc__)
        return 2
    ia, ca, ib, cb = (int(x) for x in argv[:4])
    mi = int(argv[4]) if len(argv) > 4 else MIN_IMPRESSIONS
    r = verdict(ia, ca, ib, cb, mi)
    print(f"{r['verdict']}: CTR {r['ctr_a']:.2%} -> {r['ctr_b']:.2%} (lift {r['lift']:+.1%}, z={r['z']}) {r['note']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
