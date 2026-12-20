"""Part 1 of PREREGISTRATION.md: are the seven input groups weighted right,
and does any input push projections the wrong way?

    python research/2026-12-factor-weights/analyze.py <folder with factors_*.csv.gz>
"""
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", ".."))

import numpy as np
import pandas as pd

from main import _reason_group

PAST = ["2023-24", "2024-25", "2025-26"]
DRAWS, LEVEL = 4000, 1 - 0.05 / 7
POS = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}


def load(folder):
    out = {}
    for f in glob.glob(os.path.join(folder, "**", "factors_*.csv.gz"), recursive=True):
        season = os.path.basename(f)[8:-7]
        d = pd.read_csv(f)
        d = d[(d["p60"] >= 0.5) & (d["minutes"] >= 60)].copy()
        cols = [c for c in d.columns if c.startswith("c_")]
        groups = pd.Series([_reason_group(c[2:]) for c in cols], index=cols)
        g = d[cols].T.groupby(groups).sum().T
        g["miss"] = d["actual"] - d["pts_if_60"]
        g["round"], g["pos"], g["season"] = d["round"], d["element_type"], season
        out[season] = g
    return out


def moments(d, names):
    """Per gameweek: X'X and X'y with the gameweek's averages removed, so a
    bootstrap over gameweeks is a sum."""
    xx, xy = [], []
    for _, w in d.groupby(["season", "round"]):
        X = w[names].to_numpy() - w[names].to_numpy().mean(axis=0)
        y = w["miss"].to_numpy() - w["miss"].mean()
        xx.append(X.T @ X)
        xy.append(X.T @ y)
    return np.array(xx), np.array(xy)


def fit(d, names, rng, level=LEVEL):
    xx, xy = moments(d, names)
    est = np.linalg.solve(xx.sum(0), xy.sum(0))
    idx = rng.integers(0, len(xx), (DRAWS, len(xx)))
    boot = np.array([np.linalg.lstsq(xx[i].sum(0), xy[i].sum(0), rcond=None)[0] for i in idx])
    lo, hi = np.quantile(boot, [(1 - level) / 2, 1 - (1 - level) / 2], axis=0)
    return est, lo, hi


def main(folder):
    data, rng = load(folder), np.random.default_rng(0)
    names = sorted(c for c in data[PAST[0]].columns if c not in ("miss", "round", "pos", "season"))
    past = pd.concat([data[s] for s in PAST])
    per = {s: fit(data[s], names, rng)[0] for s in PAST + ["live"] if s in data}
    est, lo, hi = fit(past, names, rng)
    size = past[names].sub(past.groupby(["season", "round"])[names].transform("mean")).abs().mean()
    print("Weight check: 0 = right, +0.3 = should count 30% more, -0.3 = 30% less")
    print(f"{'group':<22}{'pooled':>8}{'99.3% interval':>19}" + "".join(f"{s:>10}" for s in per) +
          f"{'size':>7}  wrongly weighted?")
    for i, n in enumerate(names):
        signs = {np.sign(per[s][i]) for s in PAST}
        passed = len(signs) == 1 and (lo[i] > 0 or hi[i] < 0)
        print(f"{n:<22}{est[i]:>+8.2f}{f'[{lo[i]:+.2f}, {hi[i]:+.2f}]':>19}" +
              "".join(f"{per[s][i]:>+10.2f}" for s in per) + f"{size[n]:>7.2f}  {'YES' if passed else 'no'}")
    print("\nBy position (pooled past seasons, descriptive)")
    for p, label in POS.items():
        e, l, h = fit(past[past["pos"] == p], names, rng)
        print(f"  {label:<4}" + "  ".join(f"{n}: {a:+.2f} [{b:+.2f}, {c:+.2f}]" for n, a, b, c in zip(names, e, l, h)))
    print("\nAccuracy of points-if-60+ and the average miss by position")
    raw = {}
    for f in glob.glob(os.path.join(folder, "**", "factors_*.csv.gz"), recursive=True):
        s, d = os.path.basename(f)[8:-7], pd.read_csv(f)
        d = d[(d["p60"] >= 0.5) & (d["minutes"] >= 60)]
        raw[s] = d
        r2 = 1 - ((d.actual - d.pts_if_60) ** 2).sum() / ((d.actual - d.actual.mean()) ** 2).sum()
        miss = (d.actual - d.pts_if_60).groupby(d.element_type).mean()
        print(f"  {s:<8} n {len(d):>5}  R2 {r2:.3f}  " + "  ".join(f"{POS[p]} {v:+.2f}" for p, v in miss.items()))
    print("\nOne input raised by a standard deviation: how often the projection moves the wrong way")
    dirs = pd.concat([pd.read_csv(f).assign(season=os.path.basename(f)[11:-4]) for f in
                      glob.glob(os.path.join(folder, "**", "directions_*.csv"), recursive=True)])
    dirs["wrong"], dirs["move"] = dirs["wrong_share"] * dirs["n"], dirs["mean_move"] * dirs["n"]
    tot = dirs.groupby("input")[["wrong", "move", "n"]].sum()
    agg = tot[["wrong", "move"]].div(tot["n"], axis=0)
    by = dirs.groupby(["input", "season"])[["wrong", "n"]].sum()      # defensive counts don't exist before 2025-26
    agg = agg.join((by["wrong"] / by["n"]).unstack())
    print(agg.sort_values("wrong", ascending=False).round(3).to_string())


if __name__ == "__main__":
    main(sys.argv[1])
