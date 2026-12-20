"""Each season's weight corrections for backtest.py's factor_reweight,
measured only on the OTHER past seasons -> corrections.json.

    python research/2026-12-factor-weights/corrections.py <folder with factors_*.csv.gz>
"""
import json
import os
import sys

import numpy as np
import pandas as pd

import analyze

PASSED = ["defending", "minutes and rotation", "recent form", "season form", "team and fixture"]

data, out = analyze.load(sys.argv[1]), {}
names = sorted(c for c in data["2025-26"].columns if c not in ("miss", "round", "pos", "season"))
for season in ["2022-23", "2023-24", "2024-25", "2025-26"]:
    xx, xy = analyze.moments(pd.concat([data[s] for s in analyze.PAST if s != season]), names)
    b = dict(zip(names, np.linalg.solve(xx.sum(0), xy.sum(0))))
    # Never past zero: a group can be ignored, not turned upside down.
    out[season] = {n: round(max(float(b[n]), -1.0), 3) for n in PASSED}
    print(season, out[season])
json.dump(out, open(os.path.join(analyze.HERE, "corrections.json"), "w"), indent=1)
