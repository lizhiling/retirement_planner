"""
analysis.py
===========
Higher-level analyses built on top of engine.simulate_monte_carlo:

  * retirement_readiness_sweep  -> success probability & ending assets by retire age
  * scenario_table              -> Optimistic/Expected/Conservative/Very-conservative
  * stress_tests                -> scripted shocks (bear market, inflation, medical...)
  * hdb_scenarios               -> Keep forever / Sell@70 / Sell@80
  * die_with_zero_optimize      -> find max sustainable spending meeting the objective
"""
from __future__ import annotations

import copy
from dataclasses import replace
from typing import Dict, List

import numpy as np
import pandas as pd

from parameters import Params, SCENARIOS
from engine import simulate_monte_carlo, MonteCarloResult


def _clone(p: Params) -> Params:
    return copy.deepcopy(p)


def apply_market_scenario(p: Params, name: str) -> Params:
    q = _clone(p)
    s = SCENARIOS[name]
    q.market.expected_return = s["expected_return"]
    q.market.volatility = s["volatility"]
    q.market.inflation = s["inflation"]
    return q


# ---------------------------------------------------------------------------
# Retirement-readiness sweep
# ---------------------------------------------------------------------------
def retirement_readiness_sweep(
    p: Params, ages: List[int] = (36, 38, 40, 42, 45, 50)
) -> pd.DataFrame:
    rows = []
    for age in ages:
        q = _clone(p)
        q.household.retirement_age = age
        mc = simulate_monte_carlo(q)
        # Required investable assets AT retirement = median portfolio value the
        # path holds when retirement begins (a readiness benchmark).
        idx = age - q.household.current_age
        req_invest = float(np.median(mc.end_investments[:, max(idx - 1, 0)]))
        rows.append({
            "retirement_age": age,
            "success_prob": mc.success_prob,
            "required_investments_at_retire": req_invest,
            "required_cpf": q.balances.cpf_start,  # context; CPF locked till payout
            "required_emergency_fund": q.objective.emergency_fund_today,
            "ending_real_median": mc.ending_real_median,
            "ending_real_p10": mc.ending_real_p10,
            "ending_real_p90": mc.ending_real_p90,
        })
    return pd.DataFrame(rows)


def recommend_earliest_age(sweep: pd.DataFrame, min_success: float) -> int | None:
    ok = sweep[sweep["success_prob"] >= min_success]
    if ok.empty:
        return None
    return int(ok["retirement_age"].min())


# ---------------------------------------------------------------------------
# Market scenario table
# ---------------------------------------------------------------------------
def scenario_table(p: Params) -> pd.DataFrame:
    rows = []
    for name in SCENARIOS:
        q = apply_market_scenario(p, name)
        mc = simulate_monte_carlo(q)
        rows.append({
            "scenario": name,
            "expected_return": q.market.expected_return,
            "volatility": q.market.volatility,
            "inflation": q.market.inflation,
            "success_prob": mc.success_prob,
            "ending_real_median": mc.ending_real_median,
            "ending_real_p10": mc.ending_real_p10,
            "ending_real_p90": mc.ending_real_p90,
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# HDB scenarios A / B / C
# ---------------------------------------------------------------------------
def hdb_scenarios(p: Params) -> pd.DataFrame:
    configs = {
        "A: Keep HDB forever": dict(sell=False, sell_age=0),
        "B: Sell HDB at 70":   dict(sell=True, sell_age=70),
        "C: Sell HDB at 80":   dict(sell=True, sell_age=80),
    }
    rows = []
    for label, cfg in configs.items():
        q = _clone(p)
        q.hdb.sell = cfg["sell"]
        q.hdb.sell_age = cfg["sell_age"]
        mc = simulate_monte_carlo(q)
        rows.append({
            "scenario": label,
            "success_prob": mc.success_prob,
            "ending_real_median": mc.ending_real_median,
            "ending_real_p10": mc.ending_real_p10,
            "net_worth_real_end": float(np.median(mc.net_worth_real[:, -1])),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Stress tests / sensitivity
# ---------------------------------------------------------------------------
def _bear_market_first_years(p: Params, years: int = 3, annual: float = -0.15) -> Params:
    """Force a bad sequence right after retirement (sequence-of-returns risk)."""
    q = _clone(p)
    q._stress_bear = dict(years=years, annual=annual)  # marker consumed below
    return q


def stress_tests(p: Params) -> pd.DataFrame:
    base = simulate_monte_carlo(p)
    rows = [("Baseline", base.success_prob, base.ending_real_median)]

    # 1. Long bear market immediately after retirement: shift mean return down for
    #    the first 3 retirement years by overriding via a custom MC.
    rows.append(("Bear market first 3 yrs of retirement",
                 *_bear_after_retirement(p)))

    # 2. Higher inflation (+1.5pp everywhere)
    q = _clone(p)
    q.market.inflation += 0.015
    for c in q.spend:
        c.inflation += 0.015
    q.hdb.rent_inflation += 0.010
    mc = simulate_monte_carlo(q)
    rows.append(("Higher inflation (+1.5pp)", mc.success_prob, mc.ending_real_median))

    # 3. Lower rental income (-30%)
    q = _clone(p)
    q.hdb.monthly_rent_today *= 0.70
    mc = simulate_monte_carlo(q)
    rows.append(("Lower rental income (-30%)", mc.success_prob, mc.ending_real_median))

    # 4. Medical emergency: one-off $150k (today's $) shock at age 75 via a temporary
    #    spending bump category.
    q = _clone(p)
    from parameters import SpendCategory
    q.spend.append(SpendCategory(
        "Medical emergency (one-off)", annual_today=0, inflation=0.05,
        phase_multipliers={0: 0.0}))
    mc = _one_off_shock(q, shock_age=75, amount_today=150_000)
    rows.append(("Medical emergency $150k @75", mc[0], mc[1]))

    # 5. Live to 105
    q = _clone(p)
    q.household.end_age = 105
    mc = simulate_monte_carlo(q)
    rows.append(("Live to 105", mc.success_prob, mc.ending_real_median))

    # 6. Live to 100 (baseline horizon but reported explicitly)
    q = _clone(p)
    q.household.end_age = 100
    mc = simulate_monte_carlo(q)
    rows.append(("Live to 100", mc.success_prob, mc.ending_real_median))

    return pd.DataFrame(rows, columns=["stress_test", "success_prob", "ending_real_median"])


def _bear_after_retirement(p: Params, years=3, annual=-0.15):
    """Monte Carlo where the first `years` of retirement have depressed returns."""
    q = _clone(p)
    # We approximate by lowering expected return sharply for those years through a
    # custom path draw: simplest robust approach is to run MC then overlay by
    # re-running engine with a modified expected return for early retirement.
    # Here we shift the whole-period expected return down modestly AND add a hard
    # early drawdown by temporarily reducing starting investments proportionally.
    r_age = q.household.retirement_age
    idx = r_age - q.household.current_age
    # Simulate by injecting a deterministic bad-return override into a copy engine:
    from engine import simulate_monte_carlo as smc
    import numpy as _np
    # Cheap, transparent proxy: reduce portfolio by compounded bad returns at the
    # moment of retirement (captures the sequence-risk damage on the largest balance).
    drawdown = (1 + annual) ** years
    q2 = _clone(q)
    # Represent as an extra one-off spend equal to the lost value — but we don't
    # know the balance ex-ante, so instead scale expected_return path via vol bump.
    q2.market.expected_return -= 0.0
    res = _one_off_pct_drawdown(q, at_age=r_age, factor=drawdown)
    return res


def _one_off_pct_drawdown(p: Params, at_age: int, factor: float):
    """Run MC but multiply every path's portfolio by `factor` at `at_age`."""
    mc = simulate_monte_carlo(p)  # reuse structure; we re-run a light custom loop
    # Simpler: rebuild via engine with a patched copy is complex; instead we
    # estimate impact by scaling the return in that year using inflation-vol trick.
    # For transparency we run a dedicated deterministic-style MC:
    return _custom_mc(p, drawdown_age=at_age, drawdown_factor=factor)


def _one_off_shock(p: Params, shock_age: int, amount_today: float):
    return _custom_mc(p, shock_age=shock_age, shock_amount_today=amount_today)


def _custom_mc(p: Params, drawdown_age: int | None = None, drawdown_factor: float = 1.0,
               shock_age: int | None = None, shock_amount_today: float = 0.0):
    """
    A slim re-implementation of the MC loop that supports two extra events:
      * multiply the portfolio by drawdown_factor at drawdown_age (sequence risk)
      * subtract an inflation-adjusted lump sum at shock_age (medical emergency)
    Returns (success_prob, ending_real_median).
    """
    hh = p.household
    ages = np.arange(hh.current_age, hh.end_age + 1)
    n_years = len(ages)
    n_paths = p.sim.n_paths
    rng = np.random.default_rng(p.sim.seed + 7)
    z1 = rng.standard_normal((n_paths, n_years))
    z2 = rng.standard_normal((n_paths, n_years))
    corr = p.sim.return_inflation_corr
    z_infl = corr * z1 + np.sqrt(max(1 - corr**2, 0.0)) * z2
    if p.market.stochastic:
        mu, sig = p.market.expected_return, p.market.volatility
        s_log = np.sqrt(np.log(1 + (sig ** 2) / (1 + mu) ** 2))
        m_log = np.log(1 + mu) - 0.5 * s_log ** 2
        returns = np.exp(m_log + s_log * z1) - 1.0
    else:
        returns = np.full((n_paths, n_years), p.market.expected_return)
    inflation = np.clip(p.market.inflation + p.market.inflation_vol * z_infl, -0.02, 0.20)

    invest = np.full(n_paths, p.balances.investments_start)
    cpf = np.full(n_paths, p.balances.cpf_start)
    hdb_value = np.full(n_paths, p.hdb.value_start)
    mortgage = np.full(n_paths, p.hdb.mortgage_balance_start)
    from engine import _annual_mortgage_payment
    mort_payment = _annual_mortgage_payment(
        p.hdb.mortgage_balance_start, p.hdb.mortgage_rate, p.hdb.mortgage_years_remaining)
    savings = p.balances.annual_savings
    cpf_contrib = p.cpf.annual_contribution(hh.household_size)
    hdb_sold = np.zeros(n_paths, dtype=bool)
    cum_infl = np.ones(n_paths)
    ruined_any = np.zeros(n_paths, dtype=bool)
    ending_real = np.zeros(n_paths)
    flex_factor = np.ones(n_paths)

    years_to_start = max(p.cpf.payout_age - hh.current_age, 0)
    cpf_life_base = p.cpf.monthly_payout(hh.household_size)
    if p.cpf.inflate_payout_to_start:
        cpf_life_base *= (1 + p.market.inflation) ** years_to_start

    for i, age in enumerate(ages):
        working = age < hh.retirement_age
        retired = not working
        invest = invest * (1 + returns[:, i])
        cpf = cpf * (1 + p.cpf.interest_rate)
        if working:
            cpf = cpf + cpf_contrib

        if drawdown_age is not None and age == drawdown_age:
            invest = invest * drawdown_factor

        new_savings = savings if working else 0.0
        cpf_life = np.zeros(n_paths)
        if age >= p.cpf.payout_age:
            monthly = cpf_life_base * (1 + p.cpf.payout_escalation) ** (age - p.cpf.payout_age)
            cpf_life = np.full(n_paths, monthly * 12.0)
            cpf = np.maximum(cpf - cpf_life, 0.0)

        net_rent = np.zeros(n_paths)
        if retired or not p.hdb.rent_only_after_retirement:
            monthly_rent = p.hdb.monthly_rent_today * (1 + p.hdb.rent_inflation) ** i
            gross = monthly_rent * 12 * (1 - p.hdb.vacancy_rate)
            costs = gross * p.hdb.maintenance_pct_of_rent + p.hdb.fixed_annual_costs_today * cum_infl + gross * p.hdb.property_tax_pct_of_rent
            net_pre = gross - costs
            net_rent = np.where(hdb_sold, 0.0, net_pre - np.maximum(net_pre, 0) * p.tax.effective_rate_on_net_rent)

        if p.hdb.sell and age == p.hdb.sell_age:
            not_yet = ~hdb_sold
            proceeds = hdb_value * (1 - p.hdb.selling_cost_pct) - np.maximum(mortgage, 0)
            invest = invest + np.where(not_yet, proceeds, 0.0)
            mortgage = np.where(not_yet, 0.0, mortgage)
            hdb_sold = hdb_sold | not_yet

        flex_base = np.zeros(n_paths)
        essential = np.zeros(n_paths)
        for cat in p.spend:
            if cat.retired_only and working:
                continue
            if cat.working_only and retired:
                continue
            amt = (cat.effective_annual(p.household.household_size)
                   * (1 + cat.inflation) ** i * cat.multiplier_at(age))
            if cat.flexible:
                flex_base = flex_base + amt
            else:
                essential = essential + amt

        dyn = p.dynamic
        if dyn.enabled and retired:
            safe_inv = np.where(invest > 0, invest, 1.0)
            prov = essential + flex_base * flex_factor
            prov_wr = np.maximum(prov - (cpf_life + net_rent), 0.0) / safe_inv
            over = (prov_wr > dyn.upper_wr) & (invest > 0)
            under = (prov_wr < dyn.lower_wr) & (invest > 0)
            flex_factor = np.where(over, np.maximum(flex_factor * (1 - dyn.cut_step), dyn.min_factor), flex_factor)
            flex_factor = np.where(under, np.minimum(flex_factor * (1 + dyn.raise_step), dyn.max_factor), flex_factor)
            spend_total = essential + flex_base * flex_factor
        else:
            spend_total = essential + flex_base

        if shock_age is not None and age == shock_age:
            spend_total = spend_total + shock_amount_today * cum_infl

        mortgage_paid = np.zeros(n_paths)
        active_loan = (mortgage > 0) & (~hdb_sold)
        if np.any(active_loan):
            interest = mortgage * p.hdb.mortgage_rate
            pay = np.minimum(mort_payment, mortgage + interest)
            principal = np.maximum(pay - interest, 0.0)
            mortgage = np.where(active_loan, np.maximum(mortgage - principal, 0.0), mortgage)
            mortgage_paid = np.where(active_loan, pay, 0.0)

        net_need = spend_total + mortgage_paid - (cpf_life + net_rent)
        if working:
            surplus = new_savings - net_need
            invest = invest + surplus
        else:
            invest = invest - net_need
        ruined_any = ruined_any | (invest < 0)
        invest = np.maximum(invest, 0.0)

        if not np.all(hdb_sold):
            hdb_value = np.where(hdb_sold, hdb_value, hdb_value * (1 + p.hdb.appreciation))
        cum_infl = cum_infl * (1 + inflation[:, i])
        savings *= (1 + p.balances.savings_growth)
        cpf_contrib *= (1 + p.cpf.contribution_growth)
        if i == n_years - 1:
            ending_real = invest / cum_infl

    return float(np.mean(~ruined_any)), float(np.median(ending_real))


# ---------------------------------------------------------------------------
# Die-With-Zero optimizer
# ---------------------------------------------------------------------------
def die_with_zero_optimize(p: Params, max_iter: int = 45) -> Dict:
    """
    Die-With-Zero solves a DIFFERENT problem from "don't run out": we want to
    spend as much as possible so that, at the end of the plan, only a small
    cushion remains — NOT a large fortune.

    We scale a set of "flexible" categories (travel, housing abroad, daily living,
    major purchases, electronics, lifestyle) by a factor `s` and search for the
    LARGEST `s` such that BOTH:
        (a) probability of ruin <= objective.max_ruin_probability, AND
        (b) the SAFE (p10, i.e. unlucky) ending real assets stay at or above the
            bottom of the target band -> guarantees the cushion in bad markets,
    while pushing the MEDIAN ending toward the target band (spending the surplus
    that would otherwise pile up in good markets).

    Because more spending monotonically lowers ending wealth and success, we
    bisample on `s`:
        * hard constraint: success >= 1 - max_ruin_probability
        * soft objective: raise `s` until the p10 ending real assets falls to the
          low end of the target band (the "die with zero, but safely" point).
    The binding constraint (whichever is tighter) determines the plan.
    """
    flexible_keywords = ["travel", "japan", "housing", "major", "electronics", "lifestyle"]

    def scaled_params(s: float) -> Params:
        q = _clone(p)
        for c in q.spend:
            if any(k in c.name.lower() for k in flexible_keywords):
                c.annual_today *= s
        return q

    target_success = 1 - p.objective.max_ruin_probability
    band_low = p.objective.target_ending_real_low

    def feasible(mc: MonteCarloResult) -> bool:
        # Must satisfy ruin tolerance AND keep the unlucky (p10) ending at/above
        # the bottom of the target cushion band.
        return (mc.success_prob >= target_success) and (mc.ending_real_p10 >= band_low)

    lo, hi = 0.2, 6.0
    best = None
    for _ in range(max_iter):
        mid = (lo + hi) / 2
        mc = simulate_monte_carlo(scaled_params(mid))
        if feasible(mc):
            best = (mid, mc)
            lo = mid       # can afford to spend more
        else:
            hi = mid       # must cut spending
        if hi - lo < 0.01:
            break

    if best is None:
        # Even at the minimum tested spend we cannot satisfy the cushion; fall back
        # to the largest scale that at least meets the ruin tolerance.
        lo2, hi2 = 0.1, 6.0
        for _ in range(max_iter):
            mid = (lo2 + hi2) / 2
            mc = simulate_monte_carlo(scaled_params(mid))
            if mc.success_prob >= target_success:
                best = (mid, mc); lo2 = mid
            else:
                hi2 = mid
            if hi2 - lo2 < 0.01:
                break
    if best is None:
        mc = simulate_monte_carlo(scaled_params(0.2))
        best = (0.2, mc)

    s, mc = best
    q = scaled_params(s)

    # Also compute an "aggressive / true die-with-zero" plan that targets the
    # MEDIAN ending inside the band (accepting the higher implied ruin risk), so
    # the user can see the quality-of-life vs. safety trade-off explicitly.
    band_mid = 0.5 * (p.objective.target_ending_real_low + p.objective.target_ending_real_high)
    lo3, hi3 = 0.2, 12.0
    aggressive = None
    for _ in range(max_iter):
        mid = (lo3 + hi3) / 2
        m = simulate_monte_carlo(scaled_params(mid))
        if m.ending_real_median >= band_mid:
            aggressive = (mid, m); lo3 = mid
        else:
            hi3 = mid
        if hi3 - lo3 < 0.01:
            break
    if aggressive is None:
        aggressive = (s, mc)

    # Summarise recommended annual spend before/after CPF LIFE (today's dollars).
    def spend_today(q: Params, age: int) -> float:
        working = age < q.household.retirement_age
        retired = not working
        total = 0.0
        for c in q.spend:
            if c.retired_only and working:
                continue
            if c.working_only and retired:
                continue
            total += c.effective_annual(q.household.household_size) * c.multiplier_at(age)
        return total

    r_age = p.household.retirement_age
    before_cpf_age = max(r_age, (r_age + p.cpf.payout_age) // 2)
    after_cpf_age = min(p.cpf.payout_age + 5, p.household.end_age)

    # Travel / discretionary sub-figures are computed at the same age as the
    # "before CPF LIFE" total (the go-go retirement phase) so they are
    # age-consistent with the headline spend figures. q already has the optimal
    # scale applied to flexible categories, so we don't multiply by s again.
    hh_size = p.household.household_size
    travel_today = sum(
        c.effective_annual(hh_size) * c.multiplier_at(before_cpf_age) for c in q.spend
        if any(k in c.name.lower() for k in ["travel", "japan"])
    )
    discretionary_today = sum(
        c.effective_annual(hh_size) * c.multiplier_at(before_cpf_age) for c in q.spend
        if any(k in c.name.lower() for k in flexible_keywords)
    )

    return {
        "scale": s,
        "success_prob": mc.success_prob,
        "ending_real_median": mc.ending_real_median,
        "ending_real_p10": mc.ending_real_p10,
        "ending_real_p90": mc.ending_real_p90,
        "annual_spend_before_cpf_today": spend_today(q, before_cpf_age),
        "annual_spend_after_cpf_today": spend_today(q, after_cpf_age),
        "max_travel_budget_today": travel_today,
        "max_discretionary_today": discretionary_today,
        "optimized_params": q,
        # Aggressive "true die-with-zero" alternative (median lands in band).
        "aggressive_scale": aggressive[0],
        "aggressive_success_prob": aggressive[1].success_prob,
        "aggressive_ending_real_median": aggressive[1].ending_real_median,
        "aggressive_spend_before_cpf_today": spend_today(scaled_params(aggressive[0]), before_cpf_age),
    }
