"""
File: train_model.py
Path: var-ified-xi/backend/data_engine/train_model.py

v3: Two-stage "minutes x conditional points" decomposition — the structure
every serious FPL projection model uses, because rotation risk (will he
even play?) is the single biggest source of prediction error in fantasy
football, and a flat points regressor smears it together with quality.

Stage 1 — MINUTES CLASSIFIER (XGBoost multiclass):
    P(DNP), P(cameo 1-59 min), P(full 60+ min) for the upcoming match.

Stage 2 — CONDITIONAL POINTS REGRESSOR (XGBoost):
    E[points | plays 60+], trained ONLY on rows where the player actually
    played 60+ minutes — so it learns pure quality, uncontaminated by
    rotation.

Cameo appearances are valued at the observed per-position average of
1-59-minute outings (mostly the 1 appearance point plus occasional
super-sub goals) — too noisy to deserve its own regressor.

Final expected points:
    xP = P(full) * E[pts | full] + P(cameo) * cameo_avg[position]

Training also fits the OLD flat regressor on the same data and reports
both MAEs side by side on the same current-season holdout, so every run
tells you honestly whether the decomposition is actually beating the
baseline — not just assuming it does.

Validation remains a TIME-based holdout (most recent N current-season
gameweeks); historical seasons augment training only, never validation.
"""

import logging
import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import RidgeCV
from sklearn.metrics import mean_absolute_error, accuracy_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import xgboost as xgb

import config
from config import (
    TARGET_COL,
    MODEL_PATH,
    MIN_ROWS_PER_POSITION,
    VALIDATION_HOLDOUT_GAMEWEEKS,
    REPEAT_FLAG_THRESHOLD,
    REPEAT_FLAG_DAMPEN_FACTOR,
    CAPTAIN_QUANTILE,
)

logger = logging.getLogger(__name__)

# Minutes classes for the stage-1 classifier
DNP, CAMEO, FULL = 0, 1, 2

# Seeds of a bag's members are MODEL_SEED + this * i. A large prime keeps two
# bags built from neighbouring base seeds from sharing any members.
BAG_SEED_STRIDE = 7919


def _prep_X(df: pd.DataFrame) -> pd.DataFrame:
    X = df.reindex(columns=config.FEATURE_COLUMNS, fill_value=0).copy()
    return X.apply(pd.to_numeric, errors="coerce").fillna(0)


def _minutes_class(minutes: pd.Series) -> pd.Series:
    return pd.cut(
        minutes, bins=[-1, 0, 59, 10_000], labels=[DNP, CAMEO, FULL]
    ).astype(int)


def _temporal_split(train_df: pd.DataFrame):
    """Holds out the most recent VALIDATION_HOLDOUT_GAMEWEEKS rounds as
    validation, trains on everything earlier. This is the correct way to
    validate a time series — a random split would let the model "peek" at
    future gameweeks during training.
    """
    rounds = sorted(train_df["round"].unique())
    if len(rounds) < 2:
        # Opening weeks of a season: there is no earlier gameweek to hold out
        # against, so there is no honest validation to run. Train on what
        # exists (plus past seasons) and report no accuracy figure rather
        # than inventing one.
        return train_df, train_df.iloc[0:0]
    if len(rounds) <= VALIDATION_HOLDOUT_GAMEWEEKS:
        cutoff_idx = max(1, len(rounds) - 1)
    else:
        cutoff_idx = len(rounds) - VALIDATION_HOLDOUT_GAMEWEEKS
    cutoff_round = rounds[cutoff_idx]

    return (
        train_df[train_df["round"] < cutoff_round],
        train_df[train_df["round"] >= cutoff_round],
    )


def _shrink(bundle: dict, raw: np.ndarray, element_types) -> np.ndarray:
    """config.CONDITIONAL_SHRINK: pull each projection toward its position's
    average 60+ minute score, raw -> mean + k * (raw - mean). Out of sample
    the regressor's projections are too spread out — the top ones come in
    low, the bottom ones high (research/2026-10-projection-shrink)."""
    cfg = config.CONDITIONAL_SHRINK
    means = bundle.get("full_means")
    if not cfg or not means:
        return raw
    types = np.asarray(element_types).astype(int)
    fallback = float(np.mean(list(means.values())))
    m = np.array([means.get(t, fallback) for t in types])
    by_pos = cfg.get("k_by_pos") or {}
    k = np.array([by_pos.get(t, cfg.get("k", 1.0)) for t in types])
    return m + k * (raw - m)


def _calibrate(raw: np.ndarray, element_types) -> np.ndarray:
    """config.PTS_IF_60_CALIBRATION: each points-if-60+ mapped to what players
    projected at that level really scored, per position (piecewise linear
    between groups, shifted past the ends)."""
    cal = config.PTS_IF_60_CALIBRATION
    if not cal:
        return raw
    out = np.asarray(raw, dtype=float).copy()
    types = np.asarray(element_types).astype(int)
    for pos, (centers, means) in cal.items():
        m = types == int(pos)
        if not m.any():
            continue
        c, y, x = np.asarray(centers, float), np.asarray(means, float), out[m]
        mapped = np.interp(x, c, y)
        mapped = np.where(x < c[0], y[0] + (x - c[0]), mapped)
        mapped = np.where(x > c[-1], y[-1] + (x - c[-1]), mapped)
        out[m] = mapped
    return out


def _predict_conditional_points(bundle: dict, X: pd.DataFrame, element_types: pd.Series) -> np.ndarray:
    """E[points | played 60+], from either the pooled regressor or the
    position-specific ones when the bundle carries them.
    """
    if bundle.get("parts"):
        return np.clip(_calibrate(_shrink(bundle, _predict_parts(bundle["parts"], X, element_types),
                                          element_types), element_types), 0, None)
    by_pos = bundle.get("points_reg_by_pos")
    if not by_pos:
        raw = _blend_linear(bundle, bundle["points_reg"].predict(X), X, element_types)
        return np.clip(_calibrate(_shrink(bundle, raw, element_types), element_types), 0, None)

    types = np.asarray(element_types)
    out = np.zeros(len(X), dtype=float)
    for etype, reg in by_pos.items():
        mask = types == etype
        if mask.any():
            out[mask] = reg.predict(X.loc[mask])
    # Any position with too few rows to train its own regressor falls back
    # to the pooled one rather than silently scoring zero.
    unmodelled = ~np.isin(types, list(by_pos))
    if unmodelled.any():
        out[unmodelled] = bundle["points_reg"].predict(X.loc[unmodelled])
    return np.clip(_calibrate(_shrink(bundle, out, element_types), element_types), 0, None)


def _floor_full(proba: np.ndarray, floor) -> np.ndarray:
    """P(60+) raised to at least floor where one is set (team news says he
    starts), the difference taken from P(DNP) first, then P(cameo)."""
    if floor is None:
        return proba
    p = proba.copy()
    gap = np.clip(np.nan_to_num(np.asarray(floor, dtype=float)) - p[:, FULL], 0, None)
    from_dnp = np.minimum(gap, p[:, DNP])
    p[:, DNP] -= from_dnp
    p[:, CAMEO] -= gap - from_dnp
    p[:, FULL] += gap
    return p


def _decomposed_xp(bundle: dict, X: pd.DataFrame, element_types: pd.Series,
                   ceiling: bool = False, floor=None) -> np.ndarray:
    """Combine the two stages into a single expected-points array.

    ceiling=True swaps the mean points-if-full regressor for the high-quantile
    one, giving an upside estimate used only for the captain decision. floor
    is a per-row minimum on P(60+) (_floor_full).
    """
    proba = _floor_full(bundle["minutes_clf"].predict_proba(X), floor)  # columns: DNP, CAMEO, FULL
    if ceiling and bundle.get("ceiling_reg") is not None:
        pts_if_full = np.clip(bundle["ceiling_reg"].predict(X), 0, None)
    else:
        pts_if_full = _predict_conditional_points(bundle, X, element_types)
    cameo_pts = element_types.map(bundle["cameo_means"]).fillna(bundle["cameo_global"]).to_numpy()
    return proba[:, FULL] * pts_if_full + proba[:, CAMEO] * cameo_pts


def _recency_weights(part: pd.DataFrame) -> "np.ndarray | None":
    """Down-weights rows from older seasons so a match from two years ago
    counts for less than one from this season, without discarding it.

    Historical player_ids are PLAYER_ID_BASE + season_index * 100_000 (see
    historical_data), season_index 0 = oldest. Current-season rows sit below
    PLAYER_ID_BASE and get full weight. Within a season every gameweek is
    weighted equally — deliberately, so this doesn't reintroduce the
    single-gameweek chasing the model was already caught doing once.
    """
    decay = config.RECENCY_SEASON_DECAY
    if decay >= 1.0:
        return None
    pid = part["player_id"].to_numpy()
    BASE = 1_000_000
    season_idx = np.where(pid >= BASE, (pid - BASE) // 100_000, -1)
    max_hist = season_idx.max()
    if max_hist < 0:
        return None
    # current season (season_idx == -1) -> exponent 0 -> weight 1
    # newest historical -> exponent 1, older -> 2, 3 ...
    exponent = np.where(season_idx < 0, 0, max_hist + 1 - season_idx)
    return decay ** exponent


def _points_regressor() -> "xgb.XGBRegressor":
    return xgb.XGBRegressor(
        n_estimators=400,
        max_depth=config.TREE_MAX_DEPTH,
        learning_rate=0.03,
        subsample=0.8,
        colsample_bytree=0.8,
        reg_lambda=1.5,
        objective="reg:squarederror",
        random_state=config.MODEL_SEED,
        n_jobs=-1,
        **_direction_rules(),
    )


def _direction_rules() -> dict:
    """config.POINTS_DIRECTIONS as XGBoost monotone constraints."""
    rules = config.POINTS_DIRECTIONS
    if not rules:
        return {}
    return {"monotone_constraints": {c: d for c, d in rules.items() if c in config.FEATURE_COLUMNS}}


def _fit_linear(full_rows: pd.DataFrame, X_full: pd.DataFrame) -> dict:
    """One ridge per position on the points model's rows and inputs
    (config.LINEAR_BLEND). The penalty is chosen on the training rows by
    leave-one-out error."""
    types = full_rows["element_type"].astype(int).to_numpy()
    y = full_rows[TARGET_COL].astype(float).to_numpy()
    out = {}
    for pos in np.unique(types):
        m = types == pos
        if m.sum() < 60:
            continue        # too few rows this early; trees alone for now
        reg = make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(1, 5, 9)))
        out[int(pos)] = reg.fit(X_full.loc[m].to_numpy(), y[m])
    return out


def _blend_linear(bundle: dict, raw: np.ndarray, X: pd.DataFrame, element_types) -> np.ndarray:
    w, linear = config.LINEAR_BLEND, bundle.get("linear")
    if not w or not linear:
        return raw
    types, out = np.asarray(element_types).astype(int), np.asarray(raw, dtype=float).copy()
    for pos, reg in linear.items():
        m = types == pos
        if m.any():
            out[m] = (1 - w) * out[m] + w * reg.predict(X.loc[m].to_numpy())
    return out


def _ceiling_regressor() -> "xgb.XGBRegressor":
    """Same shape as the mean regressor, but fit to a high quantile of
    points-given-a-start instead of the average. This is the number that
    matters for the captain pick: the armband doubles points, so what you
    want under it is the biggest realistic upside, not the steadiest return.
    """
    return xgb.XGBRegressor(
        n_estimators=400, max_depth=config.TREE_MAX_DEPTH, learning_rate=0.03,
        subsample=0.8, colsample_bytree=0.8, reg_lambda=1.5,
        objective="reg:quantileerror", quantile_alpha=CAPTAIN_QUANTILE,
        random_state=config.MODEL_SEED, n_jobs=-1,
    )


# FPL points per goal and per clean sheet, by element_type (GK, DEF, MID,
# FWD). Whatever these miss (a keeper's goal under a later rule, defensive
# contributions, saves, goals conceded, cards) lands in the "rest" part,
# so the parts always add up to total points exactly.
GOAL_POINTS = {1: 6, 2: 6, 3: 5, 4: 4}
CLEAN_SHEET_POINTS = {1: 4, 2: 4, 3: 1, 4: 0}
ASSIST_POINTS = 3
APPEARANCE_POINTS = 2  # a 60+ minute appearance


def _part_regressor(objective: str) -> "xgb.XGBRegressor":
    return xgb.XGBRegressor(
        n_estimators=400, max_depth=config.TREE_MAX_DEPTH, learning_rate=0.03,
        subsample=0.8, colsample_bytree=0.8, reg_lambda=1.5,
        objective=objective, random_state=config.MODEL_SEED, n_jobs=-1,
    )


def _fit_parts(full_rows: pd.DataFrame, X_full: pd.DataFrame, w=None) -> dict:
    """One model per scoring part, on 60+ minute rows (POINTS_BY_PART)."""
    et = full_rows["element_type"].astype(int)
    goals = full_rows.get("goals_scored", pd.Series(0, index=full_rows.index)).astype(float)
    assists = full_rows.get("assists", pd.Series(0, index=full_rows.index)).astype(float)
    cs = full_rows["clean_sheets"].astype(float).clip(0, 1)
    bonus = full_rows["bonus"].astype(float)
    rest = (full_rows[TARGET_COL].astype(float) - APPEARANCE_POINTS
            - goals * et.map(GOAL_POINTS) - ASSIST_POINTS * assists
            - cs * et.map(CLEAN_SHEET_POINTS) - bonus)
    parts = {}
    for name, y, objective in (("goals", goals, "count:poisson"),
                               ("assists", assists, "count:poisson"),
                               ("clean_sheet", cs, "binary:logistic"),
                               ("bonus", bonus, "count:poisson"),
                               ("rest", rest, "reg:squarederror")):
        reg = _part_regressor(objective)
        reg.fit(X_full, y.fillna(0), sample_weight=w, verbose=False)
        parts[name] = reg
    return parts


def _predict_parts(parts: dict, X: pd.DataFrame, element_types: pd.Series) -> np.ndarray:
    et = pd.Series(np.asarray(element_types), index=X.index).astype(int)
    return (APPEARANCE_POINTS
            + parts["goals"].predict(X) * et.map(GOAL_POINTS).to_numpy()
            + ASSIST_POINTS * parts["assists"].predict(X)
            + parts["clean_sheet"].predict(X) * et.map(CLEAN_SHEET_POINTS).to_numpy()
            + parts["bonus"].predict(X)
            + parts["rest"].predict(X))


def _fit_bundle(part: pd.DataFrame, per_position: bool = False,
                quality_filter: bool = False, recency_weight: bool = False) -> dict:
    """Fits the two-stage bundle (minutes classifier + conditional points
    regressor + cameo lookup) on one partition of rows.

    per_position: fit a separate stage-2 regressor for each of GK/DEF/MID/FWD.
    The positions earn points through genuinely different mechanisms — a
    goalkeeper's return is saves and clean sheets, a forward's is goals — so
    one pooled regressor has to spend its depth budget learning to separate
    them before it can model any of them well.

    quality_filter: restrict the stage-2 regressor (but NOT the stage-1
    minutes classifier) to players with recent minutes. The two stages want
    opposite training populations. Rotation risk can only be learned from a
    sample that contains players who don't play — filter them out and the
    classifier concludes almost everyone starts, which is what makes the
    whole model over-predict. Conditional quality is the reverse: it is
    cleanest when learned from established starters.
    """
    X = _prep_X(part)
    w_all = _recency_weights(part) if recency_weight else None

    # ---- Stage 1: minutes classifier ----
    y_minutes = _minutes_class(part["minutes"])
    minutes_clf = xgb.XGBClassifier(
        n_estimators=300,
        max_depth=config.TREE_MAX_DEPTH,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        objective="multi:softprob",
        num_class=3,
        eval_metric="mlogloss",
        random_state=config.MODEL_SEED,
        n_jobs=-1,
    )
    minutes_clf.fit(X, y_minutes, sample_weight=w_all, verbose=False)

    # ---- Stage 2: points regressor, trained ONLY on 60+ minute rows ----
    quality_part = part
    if quality_filter and "minutes_avg_3" in part.columns:
        filtered = part[part["minutes_avg_3"] > 0]
        # In the opening week or two of a season the rolling-form filter can
        # leave nothing behind (every average still rests on zero games).
        # Fall back to the unfiltered set rather than fitting on an empty
        # frame, which crashes the quantile regressor.
        if len(filtered) >= 200:
            quality_part = filtered

    full_rows = quality_part[quality_part["minutes"] >= 60]
    X_full = _prep_X(full_rows)
    y_full = full_rows[TARGET_COL].astype(float)

    w_full = _recency_weights(full_rows) if recency_weight else None
    points_reg = _points_regressor()
    points_reg.fit(X_full, y_full, sample_weight=w_full, verbose=False)
    parts = _fit_parts(full_rows, X_full, w_full) if config.POINTS_BY_PART else None
    linear = _fit_linear(full_rows, X_full) if config.LINEAR_BLEND else None

    # The ceiling (quantile) model is fussier about tiny/degenerate inputs;
    # only fit it when there's real data, otherwise the captain pick falls
    # back to the mean projection.
    ceiling_reg = None
    if len(full_rows) >= 300:
        ceiling_reg = _ceiling_regressor()
        ceiling_reg.fit(X_full, y_full, sample_weight=w_full, verbose=False)

    points_reg_by_pos = {}
    if per_position:
        for etype, group in full_rows.groupby("element_type"):
            if len(group) < MIN_ROWS_PER_POSITION:
                logger.debug("Position %s has only %d rows — using the pooled "
                             "regressor for it instead.", etype, len(group))
                continue
            reg = _points_regressor()
            reg.fit(_prep_X(group), group[TARGET_COL].astype(float), verbose=False)
            points_reg_by_pos[int(etype)] = reg

    # ---- Cameo value: per-position average points for 1-59 minute outings ----
    cameo_rows = quality_part[(quality_part["minutes"] > 0) & (quality_part["minutes"] < 60)]
    cameo_means = (
        cameo_rows.groupby("element_type")[TARGET_COL].mean().to_dict()
        if not cameo_rows.empty else {}
    )
    cameo_global = float(cameo_rows[TARGET_COL].mean()) if not cameo_rows.empty else 1.0

    # Each position's average score in a 60+ minute match, for pulling
    # projections toward it (config.CONDITIONAL_SHRINK).
    full_means = full_rows.groupby("element_type")[TARGET_COL].mean().to_dict()

    return {
        "minutes_clf": minutes_clf,
        "points_reg": points_reg,
        "full_means": {int(k): float(v) for k, v in full_means.items()},
        "ceiling_reg": ceiling_reg,
        "points_reg_by_pos": points_reg_by_pos,
        "parts": parts,
        "linear": linear,
        "cameo_means": cameo_means,
        "cameo_global": cameo_global,
    }


def train_models(
    train_df: pd.DataFrame,
    historical_df: pd.DataFrame = None,
    save: bool = True,
    refit_full: bool = True,
    per_position: bool = False,
    quality_filter: bool = True,
    recency_weight: bool = False,
) -> dict:
    """Trains the two-stage model bundle (plus a flat baseline for honest
    comparison) and returns it as a dict.

    historical_df: additional rows from PAST completed seasons — concatenated
    into the TRAINING partition only, never validation.

    refit_full: after measuring accuracy on the holdout, refit the returned
    bundle on ALL rows including the holdout. Validation exists to *measure*
    the model, but the model we actually ship should learn from every
    gameweek available — especially the most recent ones, which carry the
    freshest form signal. Backtested over 2024-25 and 2025-26: +127 simulated
    points (3626 -> 3753) with better MAE and rank correlation in both
    seasons, so this is on by default. Pass False to reproduce the old
    behaviour (backtest.py's "no_refit" variant does exactly that).

    Note on training coverage: train_df upstream filters out rows where a
    player's rolling 3-game minutes average is exactly zero (chronic
    non-players and debut rows). The classifier therefore learns the
    low-minutes boundary from low-but-nonzero form rows, where DNP is
    already the dominant class — gradient trees extrapolate sensibly for
    the true-zero region at prediction time.
    """
    train_part, val_part = _temporal_split(train_df)

    if historical_df is not None and not historical_df.empty:
        logger.info(
            "Augmenting training set with %d historical rows from past seasons "
            "(validation set unaffected — still current-season only)",
            len(historical_df),
        )
        train_part = pd.concat([train_part, historical_df], ignore_index=True)

    X_train = _prep_X(train_part)
    X_val = _prep_X(val_part)
    y_val_points = val_part[TARGET_COL].astype(float)

    bundle = _fit_bundle(train_part, per_position=per_position,
                         quality_filter=quality_filter, recency_weight=recency_weight)

    # ---- Flat baseline (the old single-regressor approach), for honest
    #      side-by-side comparison on the SAME holdout every run ----
    flat_reg = xgb.XGBRegressor(
        n_estimators=400, max_depth=config.TREE_MAX_DEPTH, learning_rate=0.03,
        subsample=0.8, colsample_bytree=0.8, reg_lambda=1.5,
        objective="reg:squarederror", random_state=config.MODEL_SEED, n_jobs=-1,
    )
    flat_reg.fit(X_train, train_part[TARGET_COL].astype(float), verbose=False)

    # ---- Validation ----
    if not val_part.empty:
        flat_mae = mean_absolute_error(y_val_points, np.clip(flat_reg.predict(X_val), 0, None))
        decomposed_val = _decomposed_xp(bundle, X_val, val_part["element_type"])
        decomposed_mae = mean_absolute_error(y_val_points, decomposed_val)
        clf_acc = accuracy_score(
            _minutes_class(val_part["minutes"]), bundle["minutes_clf"].predict(X_val)
        )
        logger.info(
            "Validation (time-based holdout, last %d gameweeks, current season only):",
            VALIDATION_HOLDOUT_GAMEWEEKS,
        )
        logger.info("  Flat baseline MAE:        %.3f points", flat_mae)
        logger.info("  Decomposed (2-stage) MAE: %.3f points", decomposed_mae)
        logger.info("  Minutes classifier accuracy: %.1f%%", clf_acc * 100)
        if decomposed_mae > flat_mae:
            logger.warning(
                "Decomposed model is currently WORSE than the flat baseline on "
                "this holdout — worth investigating before trusting its picks."
            )

    # Accuracy has now been measured on unseen gameweeks; refit on everything
    # so the shipped model has actually seen the most recent form.
    if refit_full and not val_part.empty:
        logger.info("Refitting final bundle on all %d rows (holdout included)...",
                    len(train_part) + len(val_part))
        bundle = _fit_bundle(
            pd.concat([train_part, val_part], ignore_index=True),
            per_position=per_position,
            quality_filter=quality_filter,
            recency_weight=recency_weight,
        )

    # Seed averaging. One model's picks partly depend on its random seed:
    # changing only the seed moves a two-season backtest by up to ~175
    # points. Extra members are the same model fit on the same rows with
    # other seeds; predict_points averages them. Size 1 is a single model,
    # exactly as before.
    size = max(1, int(config.MODEL_BAG_SIZE))
    if size > 1:
        rows = (pd.concat([train_part, val_part], ignore_index=True)
                if refit_full and not val_part.empty else train_part)
        base = config.MODEL_SEED
        members, seeds = [bundle], [base]
        try:
            for i in range(1, size):
                config.MODEL_SEED = base + BAG_SEED_STRIDE * i
                seeds.append(config.MODEL_SEED)
                members.append(_fit_bundle(rows, per_position=per_position,
                                           quality_filter=quality_filter,
                                           recency_weight=recency_weight))
        finally:
            config.MODEL_SEED = base
        bundle = {"members": members, "seeds": seeds}

    if save:
        joblib.dump(bundle, MODEL_PATH)
        logger.info("Model bundle saved to %s", MODEL_PATH)

    return bundle


def _members(bundle: dict) -> list:
    """The models in a bundle: one, or a seed-averaged bag of them."""
    return bundle["members"] if "members" in bundle else [bundle]


def _bag_mean(bundle: dict, fn) -> np.ndarray:
    """fn applied to every member, averaged. A single model passes through
    unchanged (the mean of one array is that array)."""
    return np.mean([fn(m) for m in _members(bundle)], axis=0)


def play_probability(bundle: dict, X: pd.DataFrame) -> np.ndarray:
    """P(DNP), P(cameo), P(60+) per row, averaged over a bag's members."""
    return _bag_mean(bundle, lambda m: m["minutes_clf"].predict_proba(X))


def load_models():
    if MODEL_PATH.exists():
        loaded = joblib.load(MODEL_PATH)
        if isinstance(loaded, dict) and ("minutes_clf" in loaded or "members" in loaded):
            return loaded
        logger.warning("Saved model at %s is an old single-model format — retrain required.", MODEL_PATH)
    return None


def predict_points(bundle: dict, prediction_df: pd.DataFrame, flag_counts: dict = None) -> pd.DataFrame:
    """Adds predicted_points plus play-probability columns (p_dnp, p_cameo,
    p_full) to the prediction DataFrame.

    Availability handling: FPL's own chance_of_playing percentage now scales
    the PLAY PROBABILITY (the correct place for it in a decomposed model)
    rather than crudely multiplying final points. Hard status flags
    (injured/suspended/unavailable) still floor the prediction. Repeat
    fitness-flag history (injury_log) can apply a multiplier on top, but it's
    off: config.REPEAT_FLAG_DAMPEN_FACTOR.
    A start_floor column (team_news.apply, from an "expected to start" call)
    is a minimum on P(60+) for its rows.
    """
    X = _prep_X(prediction_df)
    out = prediction_df.copy()
    floor = out["start_floor"].to_numpy() if "start_floor" in out.columns else None

    proba = _bag_mean(bundle, lambda m: _floor_full(m["minutes_clf"].predict_proba(X), floor))
    out["p_dnp"] = proba[:, DNP].round(3)
    out["p_cameo"] = proba[:, CAMEO].round(3)
    out["p_full"] = proba[:, FULL].round(3)

    # chance_of_playing scales play probability (and therefore xP linearly)
    chance = None
    if "chance_of_playing" in out.columns:
        chance = out["chance_of_playing"].fillna(100).astype(float).to_numpy() / 100.0

    # Blank-gameweek and hard-status masks, computed once and reused for both
    # the mean projection and the captain-ceiling projection so they stay
    # consistent with each other.
    zero_mask = pd.Series(False, index=out.index)
    if "has_fixture" in out.columns and "fixtures_published" in out.columns:
        zero_mask = (~out["has_fixture"]) & out["fixtures_published"]
    elif "has_fixture" in out.columns:
        zero_mask = ~out["has_fixture"]

    status_mask = (
        out["status"].isin(["i", "s", "u", "n"]) if "status" in out.columns
        else pd.Series(False, index=out.index)
    )

    repeat_mask = pd.Series(False, index=out.index)
    if flag_counts:
        repeat_mask = out["player_id"].map(
            lambda pid: flag_counts.get(pid, 0) >= REPEAT_FLAG_THRESHOLD
        )

    def _apply(raw: np.ndarray) -> np.ndarray:
        v = np.clip(raw, 0, None)
        if chance is not None:
            v = v * chance
        v = pd.Series(v, index=out.index)
        v.loc[zero_mask] = 0.0
        v.loc[status_mask] *= 0.1
        v.loc[repeat_mask] *= REPEAT_FLAG_DAMPEN_FACTOR
        return v.round(2).to_numpy()

    # A bag's members are averaged on the raw projection, before the
    # availability and blank-week adjustments, so those apply exactly once.
    out["predicted_points"] = _apply(
        _bag_mean(bundle, lambda m: _decomposed_xp(m, X, out["element_type"], floor=floor)))

    # What distributions.py builds a full points distribution from: the
    # points-if-60+ regressor on its own, and the availability multiplier
    # _apply puts on the play probabilities (1 for a fit player, 0 for a
    # blank, the chance of playing for a doubt).
    out["pts_if_60"] = np.round(_bag_mean(
        bundle, lambda m: _predict_conditional_points(m, X, out["element_type"])), 3)
    out["avail_factor"] = _apply(np.ones(len(out)))

    # Upside estimate — same pipeline, high-quantile regressor. Used only to
    # choose the captain (points doubled ⇒ you want the biggest realistic
    # score, not the safest). Falls back to the mean if the bundle predates
    # the ceiling model.
    if all(m.get("ceiling_reg") is not None for m in _members(bundle)):
        out["ceiling_points"] = _apply(_bag_mean(
            bundle, lambda m: _decomposed_xp(m, X, out["element_type"], ceiling=True, floor=floor)))
    else:
        out["ceiling_points"] = out["predicted_points"]

    return out