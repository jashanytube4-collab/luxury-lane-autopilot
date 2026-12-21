"""Monte Carlo of the roadmap: how likely is USD 30K/month by Dec 2028, and which lever matters most. ASSUMPTIONS are explicit and editable;
this is a model of odds, not a promise. python -m tools.roadmap_sim [runs]"""
import random
import statistics
import sys

# class -> (probability, mature monthly USD) for a NEW channel after ~10 months (agent odds: ~1 in 4 reach 1-2K in 6-12 months)
CLASSES = [("fail", 0.30, 50), ("small", 0.35, 300), ("good", 0.25, 1500), ("hit", 0.09, 5000), ("mega", 0.01, 15000)]
LIVE = [6, 6, 8, 8, 10, 10, 12, 12, 12, 13, 14, 14, 15, 15, 16, 16, 17, 18, 18, 19, 19, 20, 20, 20, 20]  # roadmap channels live, Dec26..Dec28


def draw(hit_boost=1.0, rng=random):
    p = [c[1] * (hit_boost if c[0] in ("good", "hit", "mega") else 1) for c in CLASSES]
    s = sum(p)
    r, a = rng.random() * s, 0
    for (n, _, v), pi in zip(CLASSES, p):
        a += pi
        if r <= a:
            return v * rng.lognormvariate(0, 0.35)
    return CLASSES[0][2]


def run(n=3000, hit_boost=1.0, kill_fast=True, extra_channels=0, luxury_growth=1.0, seed=1):
    rng = random.Random(seed)
    end = []
    for _ in range(n):
        ch = []  # [birth_month, mature_value]
        for m, live in enumerate(LIVE):
            target = live + extra_channels if m >= 6 else live
            while len(ch) < target:
                ch.append([m, draw(hit_boost, rng)])
            if kill_fast and m >= 4:   # 60-day check: channels under USD 150 mature value, 4+ months old, are replaced by a new try
                for c in ch:
                    if m - c[0] >= 4 and c[1] < 150 and rng.random() < 0.8:
                        c[0], c[1] = m, draw(hit_boost, rng)
        m = len(LIVE) - 1
        tot = sum(v * min(1.0, (m - b) / 10.0) for b, v in ch) + 360 * luxury_growth * (1 + 0.04 * m)
        end.append(tot)
    end.sort()
    return {"p30": sum(x >= 30000 for x in end) / n, "p20": sum(x >= 20000 for x in end) / n, "p10": sum(x >= 10000 for x in end) / n,
            "median": int(statistics.median(end)), "p10pct": int(end[n // 10]), "p90pct": int(end[9 * n // 10])}


def hits_math(p=0.18, k=(5, 10, 15, 20)):
    return {n: round(1 - (1 - p) ** n, 2) for n in k}


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
    base = run(n, 1.0, False)
    print("BASE (no kill-fast, no boost):", base)
    print("+kill-fast:", run(n, 1.0, True))
    print("+kill-fast +30% better odds from forecast/A-B/proof:", run(n, 1.3, True))
    print("+all + 5 extra channels (25):", run(n, 1.3, True, 5))
    print("P(at least one 10K-view hit) with p=0.18 per video:", hits_math())
