"""2026-27 replayed week by week, live training data, with and without the
2024-25 rescoring: the one season today's rules AND the live mix of past
seasons both apply to.

    python research/2026-12-factor-weights/live_replay.py <seed> --last-gw 15
"""
import argparse
import json
import os

import collect      # sets the import path

import config
from data_engine import backtest, feature_engineering, train_model

ap = argparse.ArgumentParser()
ap.add_argument("seed", type=int)
ap.add_argument("--last-gw", type=int, default=15)
ap.add_argument("--start-gw", type=int, default=2)
ap.add_argument("--out-dir", default=collect.HERE)
args = ap.parse_args()
collect.quiet()
config.MODEL_BAG_SIZE, config.MODEL_SEED = 1, args.seed
season = collect.live_frames(args.last_gw)
runs = []
for name, seasons in (("live_now", ()), ("dc_rescored", ("2024-25",))):
    config.RESCORE_DEFENSIVE_SEASONS = seasons
    s = backtest.simulate_season(season, backtest.VARIANTS["production"], prior_seasons_df=collect.live_prior(),
                                 start_gw=args.start_gw)
    runs.append(backtest.run_record(name, "2026-27", args.seed, s))
    print(name, args.seed, s["total_points"], "MAE %.3f rank %.3f" % (s["mae"], s["spearman"]), flush=True)
backtest.write_results(os.path.join(args.out_dir, f"live_s{args.seed}.json"), "backtest", runs, vars(args))
