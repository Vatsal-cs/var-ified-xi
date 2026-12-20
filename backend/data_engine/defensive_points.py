"""
File: defensive_points.py
Path: var-ified-xi/backend/data_engine/defensive_points.py

Past seasons rescored under today's defensive-contribution rule.

FPL added the rule in 2025-26: 2 points, once a match, for 10+ clearances,
blocks, interceptions and tackles (defenders), or 12+ of those plus ball
recoveries (midfielders and forwards). It is worth about +0.5 a match to a
defender and +0.4 to a midfielder. The archive's earlier seasons are scored
under the rules of their day, so the model learns part of what it knows from
a game that no longer exists: lower totals for the same performance, and no
defensive-contribution counts at all.

olbauday/FPL-Core-Insights publishes the raw actions for 2024-25, keyed on
official FPL ids. Checked on 2025-26, where FPL's own count exists: the
formula awards the same points in 99.8% of outfield appearances (precision
99.3%, recall 99.0%). 2023-24 isn't published anywhere free, so it stays as
it was.

The counts are committed as a small pack (data/defensive/<season>.json.gz)
so training never depends on a download. Rebuild one with:

    python -m data_engine.defensive_points 2024-25
"""

import gzip
import io
import json
import logging
import sys

import numpy as np
import pandas as pd
import requests

import config

logger = logging.getLogger(__name__)

PACK_DIR = config.DATA_DIR / "defensive"
BASE_URL = "https://raw.githubusercontent.com/olbauday/FPL-Core-Insights/main/data"

POINTS = 2
THRESHOLD = {2: 10, 3: 12, 4: 12}       # by element_type; goalkeepers can't earn it
CBIT = ["clearances", "blocks", "interceptions", "tackles"]


def counts(stats: pd.DataFrame, element_type: pd.Series) -> pd.Series:
    """FPL's defensive_contribution count from raw actions: CBIT for
    defenders, CBIT plus recoveries for midfielders and forwards, 0 for
    goalkeepers."""
    s = stats.reindex(columns=CBIT + ["recoveries"]).apply(pd.to_numeric, errors="coerce").fillna(0)
    et = pd.Series(np.asarray(element_type), index=stats.index)
    total = s[CBIT].sum(axis=1) + s["recoveries"].where(et.isin([3, 4]), 0)
    return total.where(et.isin(list(THRESHOLD)), 0).astype(float)


def points(count: pd.Series, element_type: pd.Series) -> pd.Series:
    """2 where the count reaches the position's threshold, else 0."""
    need = pd.Series(np.asarray(element_type), index=count.index).map(THRESHOLD)
    return ((count >= need) & need.notna()).astype(float) * POINTS


def _pack_path(season: str):
    return PACK_DIR / f"{season}.json.gz"


def rescore(out: pd.DataFrame, season: str) -> None:
    """Fills defensive_contribution and adds its points to total_points for
    one season's rows (historical_data.fetch_season's schema), in place.
    A missing pack raises: a run that silently skipped this would be a
    different model."""
    if out["defensive_contribution"].sum() > 0:
        raise ValueError(f"{season} already has FPL's own defensive contributions")
    lut = json.loads(gzip.decompress(_pack_path(season).read_bytes()))
    keys = out["element"].astype(int).astype(str) + "|" + out["kickoff_time"].dt.strftime("%Y-%m-%d")
    raw = pd.DataFrame([lut.get(k, [0] * 5) for k in keys], columns=CBIT + ["recoveries"], index=out.index)
    out["defensive_contribution"] = counts(raw, out["element_type"])
    extra = points(out["defensive_contribution"], out["element_type"])
    out["total_points"] = out["total_points"] + extra
    logger.info("Defensive points %s: +2 on %d of %d appearances", season,
                int((extra > 0).sum()), int((out["minutes"] > 0).sum()))


def build_pack(season: str) -> int:
    """Downloads a season's match stats and commits only what the rule needs."""
    start, end = season.split("-")
    base = f"{BASE_URL}/{start}-{start[:2]}{end}"

    def read(path):
        r = requests.get(f"{base}/{path}", headers=config.REQUEST_HEADERS, timeout=60)
        r.raise_for_status()
        return pd.read_csv(io.StringIO(r.text))

    stats = read("playermatchstats/playermatchstats.csv").drop_duplicates(["player_id", "match_id"])
    matches = read("matches/matches.csv")[["match_id", "kickoff_time"]].drop_duplicates("match_id")
    df = stats.merge(matches, on="match_id", how="inner")
    acts = df[CBIT + ["recoveries"]].apply(pd.to_numeric, errors="coerce").fillna(0).astype(int)
    lut = {f"{int(p)}|{str(k)[:10]}": a for p, k, a in
           zip(df["player_id"], df["kickoff_time"], acts.to_numpy().tolist()) if any(a)}
    PACK_DIR.mkdir(parents=True, exist_ok=True)
    _pack_path(season).write_bytes(gzip.compress(json.dumps(lut, separators=(",", ":"), sort_keys=True).encode(), mtime=0))
    return len(lut)


if __name__ == "__main__":
    for s in sys.argv[1:]:
        print(s, build_pack(s), "player-matches")
