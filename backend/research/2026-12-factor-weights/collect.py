"""Walk-forward replay of the live model that keeps WHY each projection came
out as it did: how far every input moved points-if-60+, next to the result.

    python research/2026-12-factor-weights/collect.py 2025-26 --prior 2024-25
    python research/2026-12-factor-weights/collect.py live --last-gw 15

Past seasons use last season's team ratings, as live does. Writes
factors_<season>.csv.gz (one row per likely starter per match) and
directions_<season>.csv (what happens to projections when one input is
raised and the rest are held still).
"""
import argparse
import logging
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", ".."))

import numpy as np
import pandas as pd
import xgboost as xgb

import config
from data_engine import backtest, feature_engineering, fetch_data, historical_data, train_model
from main import _reason_group

logger = logging.getLogger("factors")
KEEP = ["player_id", "web_name", "team", "element_type", "round", "now_cost", "selected_by_percent",
        "points_avg_1"]
LIKELY = 0.3        # below this start chance a projection never matters


def contributions(model, X):
    """Tree contributions per input (points), averaged over the bag."""
    return np.mean([m["points_reg"].get_booster().predict(xgb.DMatrix(X), pred_contribs=True)
                    for m in train_model._members(model)], axis=0)


def points_if_60(model, X, et):
    return train_model._bag_mean(model, lambda m: train_model._predict_conditional_points(m, X, et))


def direction_check(model, X, et, sd, gw):
    """Raise one input by a standard deviation, hold the rest, and record how
    often and how far the projection moves the wrong way."""
    base, rows = points_if_60(model, X, et), []
    for col, sign in config.KNOWN_DIRECTIONS.items():
        step = 1.0 if col == "was_home" else sd[col]
        if not step or col not in X.columns:
            continue
        Z = X.copy()
        Z[col] = 1.0 if col == "was_home" else Z[col] + step
        move = (points_if_60(model, Z, et) - base) * sign
        use = (X[col] == 0).to_numpy() if col == "was_home" else np.ones(len(X), bool)
        move = move[use]
        rows.append({"round": gw, "input": col, "n": len(move), "mean_move": move.mean(),
                     "wrong_share": (move < -0.02).mean(), "wrong_size": -move[move < -0.02].sum() / max(len(move), 1)})
    return rows


def walk(season_df, prior, rounds):
    out, dirs = [], []
    for gw in rounds:
        started = time.time()
        train = feature_engineering.build_training_set(season_df[season_df["round"] < gw])
        if prior is not None:
            train = pd.concat([train, prior], ignore_index=True)
        model = train_model.train_models(train, save=False)
        fx = backtest.frozen_form_for_doubles(season_df[season_df["round"] == gw]).reset_index(drop=True)
        pred = train_model.predict_points(model, fx)
        p60 = backtest._p60(model, fx)["p"].to_numpy()
        keep = p60 >= LIKELY
        fx, pred, p60 = fx[keep].reset_index(drop=True), pred[keep], p60[keep]
        X = train_model._prep_X(fx)
        rows = fx[[c for c in KEEP if c in fx.columns]].copy()
        rows["pred"], rows["p60"] = pred["predicted_points"].to_numpy(), p60
        rows["pts_if_60"] = points_if_60(model, X, fx["element_type"])
        rows["actual"], rows["minutes"] = fx[config.TARGET_COL].to_numpy(), fx["minutes"].to_numpy()
        c = pd.DataFrame(contributions(model, X)[:, :-1], columns=X.columns)
        out.append(pd.concat([rows, c.add_prefix("c_").round(4), X.add_prefix("x_").round(4)], axis=1))
        dirs += direction_check(model, X, fx["element_type"], X.std(), gw)
        logger.info("GW%-2d %d rows, %.0fs", gw, len(rows), time.time() - started)
    return pd.concat(out, ignore_index=True), pd.DataFrame(dirs)


def live_frames(last_gw):
    """This season's finished gameweeks and the live model's training past."""
    boot = fetch_data.fetch_bootstrap_static()
    hists = fetch_data.fetch_all_player_histories([p["id"] for p in boot["elements"]])
    season = feature_engineering.add_rolling_features(feature_engineering.build_gameweek_history_df(
        boot, hists, fixtures=fetch_data.fetch_fixtures()))
    season = season[season["round"] <= last_gw]
    return season


def live_prior():
    return feature_engineering.build_training_set(
        feature_engineering.add_rolling_features(historical_data.build_historical_training_df()))


def quiet():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    for name in ("data_engine.train_model", "data_engine.feature_engineering",
                 "data_engine.historical_data", "data_engine.fetch_data", "data_engine.optimizer"):
        logging.getLogger(name).setLevel(logging.ERROR)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("season")
    ap.add_argument("--prior", nargs="*", default=[])
    ap.add_argument("--last-gw", type=int, default=15)
    ap.add_argument("--only", type=int, nargs="*", help="these gameweeks only (smoke test)")
    ap.add_argument("--out-dir", default=HERE)
    args = ap.parse_args()
    quiet()
    config.MODEL_SEED = 42
    if args.season == "live":
        season_df, prior = live_frames(args.last_gw), live_prior()
    else:
        config.LAGGED_TEAM_RATINGS = True
        frames = {s: backtest.load_season_frame(s, i) for i, s in enumerate(args.prior + [args.season])}
        season_df = frames[args.season]
        prior = pd.concat([feature_engineering.build_training_set(frames[s]) for s in args.prior],
                          ignore_index=True) if args.prior else None
    rounds = args.only or sorted(int(r) for r in season_df["round"].unique() if r >= 2)
    rows, dirs = walk(season_df, prior, rounds)
    rows.to_csv(os.path.join(args.out_dir, f"factors_{args.season}.csv.gz"), index=False)
    dirs.to_csv(os.path.join(args.out_dir, f"directions_{args.season}.csv"), index=False)
    logger.info("%d rows", len(rows))


if __name__ == "__main__":
    main()
