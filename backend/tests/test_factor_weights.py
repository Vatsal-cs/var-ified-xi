"""Research switches from 2026-12-factor-weights: 2024-25 rescored under
today's rules, direction rules, and the linear blend. All off by default."""
import unittest

import numpy as np
import pandas as pd

import config
from data_engine import backtest, defensive_points, train_model


def _rows(n=900, seed=0):
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({c: rng.normal(size=n) for c in config.FEATURE_COLUMNS})
    df["element_type"] = rng.integers(1, 5, n)
    df["minutes"], df["minutes_avg_3"] = rng.choice([0, 30, 90], n, p=[0.1, 0.1, 0.8]), 80.0
    df["total_points"] = 3 + df["xg_avg_5"] + rng.normal(0, 3, n)
    return df


class DefensivePoints(unittest.TestCase):
    def test_rule_by_position(self):
        et = pd.Series([1, 2, 2, 3, 3, 4])
        acts = pd.DataFrame({"clearances": [20, 6, 6, 6, 6, 12], "blocks": 0, "interceptions": [0, 4, 3, 3, 3, 0],
                             "tackles": 0, "recoveries": [0, 0, 9, 3, 2, 0]})
        n = defensive_points.counts(acts, et)
        # A defender's recoveries don't count; a keeper can't earn it.
        self.assertEqual(n.tolist(), [0, 10, 9, 12, 11, 12])
        self.assertEqual(defensive_points.points(n, et).tolist(), [0, 2, 0, 2, 0, 2])

    def test_rescore_adds_two_and_fills_the_count(self):
        lut = defensive_points.json.loads(defensive_points.gzip.decompress(
            defensive_points._pack_path("2024-25").read_bytes()))
        key = next(k for k, a in lut.items() if sum(a[:4]) >= 10)
        element, day = key.split("|")
        out = pd.DataFrame({"element": [int(element), 999999], "element_type": [2, 2], "minutes": [90, 90],
                            "kickoff_time": pd.to_datetime([day, day]), "total_points": [1, 1],
                            "defensive_contribution": [0.0, 0.0]})
        defensive_points.rescore(out, "2024-25")
        self.assertEqual(out["total_points"].tolist(), [3, 1])
        self.assertGreaterEqual(out["defensive_contribution"][0], 10)

    def test_never_counts_twice(self):
        out = pd.DataFrame({"defensive_contribution": [12.0]})
        with self.assertRaises(ValueError):
            defensive_points.rescore(out, "2025-26")

    def test_a_replayed_season_keeps_its_own_scores(self):
        old = backtest._REPLAYED
        try:
            for replayed, want in (((), ("2024-25",)), (("2025-26",), ("2024-25",)), (("2024-25",), ())):
                backtest._REPLAYED = replayed
                with backtest._rescored_ctx():
                    self.assertEqual(config.RESCORE_DEFENSIVE_SEASONS, want)
        finally:
            backtest._REPLAYED = old
        self.assertEqual(config.RESCORE_DEFENSIVE_SEASONS, ())


class ModelSwitches(unittest.TestCase):
    def test_off_by_default(self):
        self.assertIsNone(config.POINTS_DIRECTIONS)
        self.assertEqual(config.LINEAR_BLEND, 0.0)
        self.assertEqual(train_model._direction_rules(), {})

    def test_directions_are_kept(self):
        df = _rows()
        with backtest._config_values(POINTS_DIRECTIONS=config.KNOWN_DIRECTIONS):
            reg = train_model._points_regressor().fit(train_model._prep_X(df), df["total_points"])
        X = train_model._prep_X(df)
        for col, sign in (("points_avg_3", 1), ("fixture_difficulty", -1)):
            Z = X.copy()
            Z[col] += 1
            self.assertGreaterEqual((sign * (reg.predict(Z) - reg.predict(X))).min(), -1e-4)

    def test_blend_sits_between_trees_and_line(self):
        df = _rows()
        X = train_model._prep_X(df)
        with backtest._config_values(LINEAR_BLEND=0.5):
            b = train_model._fit_bundle(df)
            mixed = train_model._predict_conditional_points(b, X, df["element_type"])
        with backtest._config_values(LINEAR_BLEND=0.0):
            trees = train_model._predict_conditional_points(b, X, df["element_type"])
        with backtest._config_values(LINEAR_BLEND=1.0):
            line = train_model._predict_conditional_points(b, X, df["element_type"])
        inside = (trees > 0) & (line > 0)
        np.testing.assert_allclose(mixed[inside], ((trees + line) / 2)[inside], rtol=1e-4)


class FactorReweight(unittest.TestCase):
    def test_moves_only_by_the_measured_amount(self):
        df = _rows()
        df["season"] = "2025-26"
        bundle = train_model._fit_bundle(df)
        base = backtest._bundle_predict(bundle, df)
        old = dict(backtest._factor_corrections)
        try:
            backtest._factor_corrections.clear()
            backtest._factor_corrections.update({"2025-26": {"recent form": 0.0}, "2024-25": {"recent form": -0.5}})
            np.testing.assert_allclose(backtest._factor_reweight_predict(bundle, df), base)      # no correction
            moved = backtest._factor_reweight_predict(bundle, df.assign(season="2024-25"))
            # Scaling a group back narrows the spread it caused, not the average.
            self.assertLess(moved.std(), base.std())
            self.assertAlmostEqual(moved.mean(), base.mean(), delta=0.1)
            np.testing.assert_allclose(backtest._factor_reweight_predict(bundle, df.assign(season="2019-20")), base)
        finally:
            backtest._factor_corrections.clear()
            backtest._factor_corrections.update(old)


    def test_corrections_file_loads_and_changes_every_tested_season(self):
        df = _rows()
        bundle = train_model._fit_bundle(df)
        base = backtest._bundle_predict(bundle, df)
        backtest._factor_corrections.clear()
        for season in config.TUNING_SEASONS + config.CONFIRMATION_SEASONS:
            moved = backtest._factor_reweight_predict(bundle, df.assign(season=season))
            self.assertGreater((moved - base).abs().mean(), 0.01)
            self.assertTrue(all(-1 <= k <= 0 for k in backtest._factor_corrections[season].values()))


if __name__ == "__main__":
    unittest.main()
