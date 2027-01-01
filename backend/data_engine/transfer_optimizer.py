"""
File: transfer_optimizer.py
Path: var-ified-xi/backend/data_engine/transfer_optimizer.py

Multi-gameweek transfer planner: a Mixed-Integer Linear Program that starts
from the squad you actually own and decides, for each of the next few
gameweeks at once, who to sell, who to buy, who to start, and who to captain.

This is the difference between a tool that says "here is a lovely £100m squad"
and one you can act on. Real FPL gives you one free transfer per gameweek
(bankable to five) and charges four points for each extra, so the question is
never "what is the best squad" — it's "what is the best *sequence of changes*
to the squad I have, given what those changes cost".

Planning several gameweeks at once is what makes the answer trustworthy. A
one-week solver will happily sell a player to chase a single good fixture; a
multi-week one sees that you'd have to sell him straight back, and declines.
It also lets the solver deliberately bank a transfer this week to afford two
next week — a move no greedy weekly optimizer can ever find.

Everything is modelled in tenths of a million, matching FPL's own prices.
"""

import logging

import pandas as pd
import pulp

import config
from config import (
    SQUAD_SIZE,
    SQUAD_POSITION_LIMITS,
    STARTING_XI_LIMITS,
    MAX_PLAYERS_PER_CLUB,
    MAX_FREE_TRANSFERS,
    TRANSFER_HIT_COST,
    HORIZON_DECAY,
    SOLVER_TIME_LIMIT,
    CANDIDATE_POOL_PER_POSITION,
    HIT_MARGIN,
)

logger = logging.getLogger(__name__)

# What a squad's own points count for in a week a chip is played. Just under a
# full share for a boosted bench, and just over nothing for a squad sitting out
# a Free Hit, so the solver still has a reason to pick the best XI and armband.
BOOSTED_BENCH = 0.99
FREE_HIT_SHARE = 0.01


def build_candidate_pool(players_df: pd.DataFrame, must_include: list) -> pd.DataFrame:
    """Trims the player pool to a tractable size for the MILP.

    Six gameweeks times six hundred players times five binary decisions is a
    problem CBC will chew on for a very long time to tell us something we
    already know: that the 400th-best midfielder is not going in the squad.
    Keeping the best few per position plus everyone you already own loses
    nothing real — a player outside this set was never going to be bought.
    """
    keep = []
    for etype, n in CANDIDATE_POOL_PER_POSITION.items():
        pool = players_df[players_df["element_type"] == etype]
        keep.append(pool.nlargest(n, "horizon_points"))

    owned = players_df[players_df["player_id"].isin(must_include)]
    candidates = pd.concat(keep + [owned]).drop_duplicates("player_id")

    missing = set(must_include) - set(candidates["player_id"])
    if missing:
        # A player you own who has no prediction row at all (left the league,
        # say). They can still be sold, so they must exist in the model.
        logger.warning("%d owned player(s) have no prediction and will be "
                       "valued at zero points: %s", len(missing), sorted(missing))

    logger.info("Candidate pool: %d players (from %d)", len(candidates), len(players_df))
    return candidates


def plan_transfers(
    players_df: pd.DataFrame,
    team_state,
    xp_by_gw: dict,
    gameweeks: list,
    free_hit_gw: int = None,
    max_total_hits: int = None,
    free_transfer_margin: float = None,
    hit_margin: float = None,
    captain_xp_by_gw: dict = None,
    differential_weight: float = 0.0,
    rules=None,
    bench_weight: float = None,
    wildcard: bool = False,
    locked_first_week: bool = False,
    horizon_decay: float = None,
    chips: dict = None,
) -> dict:
    """Solves the multi-gameweek transfer problem.

    players_df: one row per player, needs player_id, element_type, team,
                now_cost, predicted_points, horizon_points.
    team_state: entry_data.TeamState — your current squad, bank and transfers.
    xp_by_gw:   {player_id: {gameweek: expected points}}.
    gameweeks:  the gameweeks to plan across, in order.
    max_total_hits: hard cap on point-hits across the whole horizon.
                Pass 0 for a plan that only ever spends free transfers;
                leave None to let the solver take a hit whenever it
                clears its cost by HIT_MARGIN.
    free_transfer_margin: expected points a FREE transfer must gain before it
                is worth making. Defaults to config.FREE_TRANSFER_MARGIN.
                Read through the module rather than bound at import so the
                simulation harness can sweep it.
    captain_xp_by_gw: same shape as xp_by_gw, used ONLY to value the armband.
                Pass upside figures here to captain on the ceiling rather than
                the mean. Note this couples the two decisions: a player worth
                captaining also becomes slightly more worth owning, which is
                arguably correct but means the squad shifts too, not just the
                armband. Omit for the mean projection.
    rules:      rules.SeasonRules for replaying a past season — its bank cap,
                and any top-up or unlimited week inside the horizon, which a
                real manager knew about in advance and could plan around.
                None means today's rules. Week 0's free transfers always come
                from team_state, already adjusted by the caller.
    bench_weight: share of a bench player's projection counted in the
                objective. Defaults to config.BENCH_WEIGHT, read at call time.
    wildcard:   play a Wildcard in week 0 — every transfer that week is free,
                and (rules since 2024/25) the saved free transfers are kept:
                the next week starts with what week 0 had, with no new one
                for the Wildcard week itself.
    locked_first_week: no transfers in week 0 — the squad is already set
                for it (a Wildcard made in the FPL app, which the public API
                hides until the deadline). Week 0 still picks the XI.
    horizon_decay: weight of each later gameweek relative to the one before.
                Defaults to config.HORIZON_DECAY. Research knob.
    chips:      {gameweek: "bboost" | "3xc" | "freehit"} — chips already placed
                (planner.plan_around_chips). A Bench Boost week counts the bench
                in full, a Triple Captain week the captain once more. In a Free
                Hit week this squad doesn't play: it makes no transfers, its
                points count for next to nothing, and the saved free transfers
                carry over as they were.

    Returns the full plan: transfers per gameweek, the resulting squad, and
    the starting XI and captain for the immediate gameweek.
    """
    owned = list(team_state.squad)
    df = build_candidate_pool(players_df, owned).copy()
    df["player_id"] = df["player_id"].astype(int)

    ids = df["player_id"].tolist()
    for pid in owned:
        if pid not in ids:
            ids.append(pid)

    pos = df.set_index("player_id")["element_type"].to_dict()
    club = df.set_index("player_id")["team"].to_dict()
    buy_price = df.set_index("player_id")["now_cost"].to_dict()

    # Players you own but have no data for: they occupy a squad slot and can
    # be sold, but contribute nothing. Defaults keep the model well-formed.
    for pid in ids:
        pos.setdefault(pid, 3)
        club.setdefault(pid, 0)
        buy_price.setdefault(pid, team_state.sell_prices.get(pid, 0))

    # Tilt toward players the field doesn't own. This does NOT raise expected
    # points and isn't meant to: deviating from the highest-xP squad costs
    # points by definition. What it buys is rank variance — a differential
    # haul gains you places, a template haul only keeps you level. Worth
    # something when you're behind and need to catch someone, worth nothing
    # when you're ahead. 0.0 disables it.
    ownership = {}
    if differential_weight:
        ownership = df.set_index("player_id")["ownership"].to_dict() \
            if "ownership" in df.columns else {}

    def tilt(pid):
        if not differential_weight:
            return 1.0
        return 1.0 + differential_weight * (1.0 - float(ownership.get(pid, 0.0)))

    def xp(pid, gw):
        return float(xp_by_gw.get(pid, {}).get(gw, 0.0))

    # What the solver optimises. Kept separate from xp() so the plan still
    # REPORTS honest expected points — a tilted projection shown to the user
    # would be a number that doesn't mean anything.
    def obj_xp(pid, gw):
        return xp(pid, gw) * tilt(pid)

    # The armband doubles one player, so the second copy of his score can be
    # valued differently from the first: what you want from a captain is the
    # biggest realistic haul, not the safest average. Defaults to the mean,
    # which makes captain_xp a no-op unless a caller supplies upside figures.
    def captain_xp(pid, gw):
        if captain_xp_by_gw is None:
            return xp(pid, gw)
        return float(captain_xp_by_gw.get(pid, {}).get(gw, 0.0))

    # You sell at your own selling price; you buy at the market price.
    sell_price = {pid: team_state.sell_prices.get(pid, buy_price.get(pid, 0)) for pid in ids}

    prob = pulp.LpProblem("FPL_Transfer_Plan", pulp.LpMaximize)

    squad, start, cap, vice, buy, sell = {}, {}, {}, {}, {}, {}
    for t in gameweeks:
        for i in ids:
            squad[i, t] = pulp.LpVariable(f"squad_{i}_{t}", cat="Binary")
            start[i, t] = pulp.LpVariable(f"start_{i}_{t}", cat="Binary")
            cap[i, t] = pulp.LpVariable(f"cap_{i}_{t}", cat="Binary")
            vice[i, t] = pulp.LpVariable(f"vice_{i}_{t}", cat="Binary")
            buy[i, t] = pulp.LpVariable(f"buy_{i}_{t}", cat="Binary")
            sell[i, t] = pulp.LpVariable(f"sell_{i}_{t}", cat="Binary")

    # Transfer bookkeeping, per gameweek.
    transfers = {t: pulp.LpVariable(f"transfers_{t}", lowBound=0, cat="Integer") for t in gameweeks}
    hits = {t: pulp.LpVariable(f"hits_{t}", lowBound=0, cat="Integer") for t in gameweeks}
    # A real team always starts a gameweek with at least one free transfer,
    # but the hit check plans from a synthetic "after this week's free moves"
    # state, which can genuinely have none left. Forcing week 0 to >= 1 gave
    # that check a free transfer that doesn't exist, so a one-move hit read as
    # no hit at all and a two-move hit as -4 instead of -8.
    chips = chips or {}
    bank_cap = rules.max_free_transfers if rules else MAX_FREE_TRANSFERS
    topups = rules.topups if rules else {}
    unlimited = rules.unlimited_gws if rules else ()

    def free_ceiling(idx, t):
        if idx == 0:
            return SQUAD_SIZE if wildcard else max(bank_cap, team_state.free_transfers)
        if t in unlimited:
            return SQUAD_SIZE
        return max(bank_cap, topups.get(t, 0))

    free = {t: pulp.LpVariable(f"free_{t}", lowBound=0 if idx == 0 else 1,
                               upBound=free_ceiling(idx, t), cat="Integer")
            for idx, t in enumerate(gameweeks)}
    bank = {t: pulp.LpVariable(f"bank_{t}", lowBound=0, cat="Continuous") for t in gameweeks}

    previous_squad = {i: (1 if i in owned else 0) for i in ids}
    previous_bank = team_state.bank

    for idx, t in enumerate(gameweeks):
        # --- Squad continuity: this week's squad is last week's, plus buys,
        #     minus sells. This single constraint is what ties the gameweeks
        #     together into a plan instead of independent solves. ---
        for i in ids:
            if idx == 0:
                prob += squad[i, t] == previous_squad[i] + buy[i, t] - sell[i, t]
            else:
                prev = gameweeks[idx - 1]
                prob += squad[i, t] == squad[i, prev] + buy[i, t] - sell[i, t]
            # You cannot buy someone you already have, or sell someone you don't.
            prob += buy[i, t] + sell[i, t] <= 1

        prob += pulp.lpSum(squad[i, t] for i in ids) == SQUAD_SIZE

        for etype, quota in SQUAD_POSITION_LIMITS.items():
            prob += pulp.lpSum(squad[i, t] for i in ids if pos[i] == etype) == quota

        # A real-life transfer can leave you with four from one club. FPL lets
        # you keep them until your next transfer, so a first week that can't
        # make one isn't held to the limit: there'd be no legal plan at all.
        stuck = idx == 0 and (locked_first_week or chips.get(t) == "freehit")
        for c in set(club.values()):
            held = sum(club[i] == c for i in owned) if stuck else 0
            prob += (pulp.lpSum(squad[i, t] for i in ids if club[i] == c)
                     <= max(MAX_PLAYERS_PER_CLUB, held))

        # --- Starting XI, captain, vice ---
        for i in ids:
            prob += start[i, t] <= squad[i, t]
            prob += cap[i, t] <= start[i, t]
            prob += vice[i, t] <= start[i, t]
            prob += cap[i, t] + vice[i, t] <= 1

        prob += pulp.lpSum(start[i, t] for i in ids) == 11
        prob += pulp.lpSum(cap[i, t] for i in ids) == 1
        prob += pulp.lpSum(vice[i, t] for i in ids) == 1

        for etype, (lo, hi) in STARTING_XI_LIMITS.items():
            prob += pulp.lpSum(start[i, t] for i in ids if pos[i] == etype) >= lo
            prob += pulp.lpSum(start[i, t] for i in ids if pos[i] == etype) <= hi

        # --- Money ---
        proceeds = pulp.lpSum(sell_price[i] * sell[i, t] for i in ids)
        spend = pulp.lpSum(buy_price[i] * buy[i, t] for i in ids)
        prob += bank[t] == (previous_bank if idx == 0 else bank[gameweeks[idx - 1]]) + proceeds - spend

        # --- Transfers, free transfers and hits ---
        prob += transfers[t] == pulp.lpSum(buy[i, t] for i in ids)
        prob += hits[t] >= transfers[t] - free[t]
        if chips.get(t) == "freehit":
            prob += transfers[t] == 0

        if idx == 0:
            prob += free[t] == (SQUAD_SIZE if wildcard else team_state.free_transfers)
            if locked_first_week:
                prob += transfers[t] == 0
        elif idx == 1 and wildcard:
            # The Wildcard week's transfers don't touch the bank, and the
            # week adds none: the next starts with what this one had.
            prob += free[t] <= min(team_state.free_transfers, bank_cap)
        elif t in unlimited:
            prob += free[t] == SQUAD_SIZE
        elif t in topups:
            # Topped up to the cap whatever was banked (every top-up so far
            # has been to the cap), so the bank's history doesn't matter.
            pass
        elif gameweeks[idx - 1] in unlimited:
            # An unlimited week banks nothing; the next starts from one.
            prob += free[t] <= 1
        elif chips.get(gameweeks[idx - 1]) == "freehit":
            # Like the Wildcard's week: nothing spent, none added.
            prob += free[t] <= free[gameweeks[idx - 1]]
        else:
            prev = gameweeks[idx - 1]
            used = transfers[prev] - hits[prev]
            # free[t] <= free[prev] - used + 1, capped at MAX by the variable's
            # own upper bound. The solver has every incentive to take the
            # largest value allowed, since free transfers only ever relax it.
            prob += free[t] <= free[prev] - used + 1

    if max_total_hits is not None:
        prob += pulp.lpSum(hits[t] for t in gameweeks) <= max_total_hits

    # --- Objective ---
    # Points from the XI, doubled for the captain, plus a little credit for
    # bench strength (they score when a starter doesn't play). Later gameweeks
    # are discounted: a projection five weeks out is a weaker claim than one
    # for Saturday, and you'll get to revise it before then anyway.
    if free_transfer_margin is None:
        free_transfer_margin = config.FREE_TRANSFER_MARGIN
    if bench_weight is None:
        bench_weight = config.BENCH_WEIGHT
    if hit_margin is None:
        hit_margin = config.HIT_MARGIN

    decay = HORIZON_DECAY if horizon_decay is None else horizon_decay
    objective = []
    for idx, t in enumerate(gameweeks):
        weight = decay ** idx
        chip = chips.get(t)
        played = weight * (FREE_HIT_SHARE if chip == "freehit" else 1.0)
        armbands = 2 if chip == "3xc" else 1
        bench = BOOSTED_BENCH if chip == "bboost" else bench_weight
        for i in ids:
            points = obj_xp(i, t)
            objective.append(played * points * start[i, t])
            objective.append(played * armbands * captain_xp(i, t) * tilt(i) * cap[i, t])
            objective.append(played * bench * points * (squad[i, t] - start[i, t]))
        objective.append(-weight * (TRANSFER_HIT_COST + hit_margin) * hits[t])
        # Transfers not paid for with points still aren't free: banking one is
        # worth something, and a sub-noise projected gain is worth nothing.
        if free_transfer_margin:
            objective.append(-weight * free_transfer_margin * (transfers[t] - hits[t]))

    prob += pulp.lpSum(objective)

    solver = pulp.PULP_CBC_CMD(msg=False, timeLimit=SOLVER_TIME_LIMIT)
    status = prob.solve(solver)
    status_name = pulp.LpStatus[status]

    if status_name not in ("Optimal", "Not Solved"):
        raise RuntimeError(f"Transfer planner failed: {status_name}")
    if status_name != "Optimal":
        logger.warning(
            "Solver hit the %ds time limit and returned its best plan so far "
            "rather than a proven optimum.", SOLVER_TIME_LIMIT,
        )

    return _extract_plan(gameweeks, ids, squad, start, cap, vice, buy, sell,
                         transfers, hits, free, bank, xp, df, team_state, chips)


def _chosen(var_dict, ids, t):
    return [i for i in ids if var_dict[i, t].value() and var_dict[i, t].value() > 0.5]


def _extract_plan(gameweeks, ids, squad, start, cap, vice, buy, sell,
                  transfers, hits, free, bank, xp, df, team_state, chips) -> dict:
    """Turns the solved variables back into a readable plan."""
    names = df.set_index("player_id")["web_name"].to_dict()
    costs = df.set_index("player_id")["now_cost"].to_dict()

    weeks = []
    for t in gameweeks:
        bought = _chosen(buy, ids, t)
        sold = _chosen(sell, ids, t)
        starters = _chosen(start, ids, t)
        captains = _chosen(cap, ids, t)
        vices = _chosen(vice, ids, t)
        squad_ids = _chosen(squad, ids, t)

        n_hits = int(round(hits[t].value() or 0))
        captain_points = xp(captains[0], t) if captains else 0
        hit_cost = n_hits * TRANSFER_HIT_COST
        points = sum(xp(i, t) for i in starters) + captain_points - hit_cost
        # What the week is worth to this plan, chip included: plans with
        # different transfers are compared on it (planner.horizon_score). A
        # Free Hit week scores the same whatever squad sits it out.
        chip = chips.get(t)
        score = {"bboost": points + sum(xp(i, t) for i in squad_ids if i not in starters),
                 "3xc": points + captain_points,
                 "freehit": -hit_cost}.get(chip, points)
        weeks.append({
            "gameweek": t,
            "chip": chip,
            "score": round(score, 2),
            "transfers_in": [
                {"player_id": i, "name": names.get(i, str(i)),
                 "cost_m": round(costs.get(i, 0) / 10, 1),
                 "predicted_points": round(xp(i, t), 2)}
                for i in bought
            ],
            "transfers_out": [
                {"player_id": i, "name": names.get(i, str(i)),
                 "sell_price_m": round(team_state.sell_prices.get(i, 0) / 10, 1),
                 "predicted_points": round(xp(i, t), 2)}
                for i in sold
            ],
            "transfer_count": int(round(transfers[t].value() or 0)),
            "free_transfers": int(round(free[t].value() or 0)),
            "hits": n_hits,
            "hit_cost": hit_cost,
            "bank_m": round((bank[t].value() or 0) / 10, 1),
            "squad_ids": squad_ids,
            "starting_ids": starters,
            "captain_id": captains[0] if captains else None,
            "vice_captain_id": vices[0] if vices else None,
            # Without the chip, which the dashboard shows on its own line.
            "predicted_points": round(points, 2),
        })

    return {"weeks": weeks, "immediate": weeks[0] if weeks else None}
