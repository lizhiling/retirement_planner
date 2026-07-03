"""
engine.py
=========
The retirement cash-flow engine.

Two entry points:
  * simulate_deterministic(params)      -> pandas.DataFrame year-by-year ledger
  * simulate_monte_carlo(params)        -> MonteCarloResult (paths + summary)

Modelling conventions
---------------------
* One combined household timeline indexed by `age` from current_age..end_age.
* Flows are NOMINAL. Each spending category grows by its OWN inflation.
* Order of operations within a year:
      1. Record beginning balances.
      2. Portfolio earns the year's return.
      3. CPF earns interest; add contributions if still working.
      4. Compute income: employment savings (if working), net rental (if retired),
         CPF LIFE payout (if age >= payout_age), HDB sale proceeds (if sale year).
      5. Compute total spending (sum of active categories, phase-adjusted).
      6. Net cash need = spending + taxes - non-portfolio income.
      7. Fund net need: employment savings ADD to the portfolio while working;
         in retirement we withdraw the shortfall from the portfolio.
      8. Record ending balances, withdrawal rate, net worth.
* "Ruin" = investment portfolio hits zero before end_age while a funding need
  remains. CPF LIFE and rental continue regardless (they are not portfolio).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from parameters import Params


# ---------------------------------------------------------------------------
# Helper: mortgage annual payment (level amortisation)
# ---------------------------------------------------------------------------
def _annual_mortgage_payment(balance: float, rate: float, years: int) -> float:
    if balance <= 0 or years <= 0:
        return 0.0
    if rate <= 0:
        return balance / years
    return balance * rate / (1.0 - (1.0 + rate) ** (-years))


# ---------------------------------------------------------------------------
# Deterministic single-path ledger (also used to render the year-by-year table)
# ---------------------------------------------------------------------------
def simulate_deterministic(
    p: Params,
    return_series: Optional[np.ndarray] = None,
    inflation_series: Optional[np.ndarray] = None,
) -> pd.DataFrame:
    """
    Run one path. If return_series / inflation_series are provided (length =
    horizon), they override the constant expected values (used by Monte Carlo to
    render a representative path). Otherwise constant expected values are used.
    """
    hh = p.household
    ages = list(range(hh.current_age, hh.end_age + 1))
    n = len(ages)

    if return_series is None:
        return_series = np.full(n, p.market.expected_return)
    if inflation_series is None:
        inflation_series = np.full(n, p.market.inflation)

    # State
    invest = p.balances.investments_start
    cpf = p.balances.cpf_start
    hdb_value = p.hdb.value_start
    mortgage = p.hdb.mortgage_balance_start
    mort_payment = _annual_mortgage_payment(
        mortgage, p.hdb.mortgage_rate, p.hdb.mortgage_years_remaining
    )
    savings = p.balances.annual_savings
    cpf_contrib = p.cpf.annual_contribution(hh.household_size)
    hdb_sold = False
    flex_factor = 1.0  # cumulative multiplier on flexible spending (guardrails)

    # Cumulative general-inflation deflator (to convert nominal -> today's $).
    cum_infl = 1.0

    rows: List[Dict] = []
    for i, age in enumerate(ages):
        working = age < hh.retirement_age
        retired = not working
        yr_return = return_series[i]
        yr_infl = inflation_series[i]

        beg_invest = invest
        beg_cpf = cpf
        beg_networth = invest + cpf + max(hdb_value - mortgage, 0.0)

        # --- 2. Portfolio return ---
        invest_growth = invest * yr_return
        invest += invest_growth

        # --- 3. CPF interest + contributions ---
        cpf_interest = cpf * p.cpf.interest_rate
        cpf += cpf_interest
        cpf_contribution_this_year = 0.0
        if working:
            cpf_contribution_this_year = cpf_contrib
            cpf += cpf_contribution_this_year

        # --- 4. Income ---
        # 4a. Employment-funded savings (added to portfolio while working).
        new_savings = savings if working else 0.0

        # 4b. CPF LIFE payout (from payout_age). Modelled as annuity paid to cash;
        #     we also draw the balance down to fund it (annuity depletion view).
        cpf_life_income = 0.0
        if age >= p.cpf.payout_age:
            base_monthly = p.cpf.monthly_payout(hh.household_size)
            if p.cpf.inflate_payout_to_start:
                years_to_start = max(p.cpf.payout_age - hh.current_age, 0)
                base_monthly *= (1 + p.market.inflation) ** years_to_start
            years_since_start = age - p.cpf.payout_age
            monthly = base_monthly * (1 + p.cpf.payout_escalation) ** years_since_start
            cpf_life_income = monthly * 12.0
            cpf = max(cpf - cpf_life_income, 0.0)  # deplete RA (floored at 0)

        # 4c. HDB rental (net of vacancy, maintenance, fixed costs) — retired only.
        gross_rent = 0.0
        rental_costs = 0.0
        net_rent_pretax = 0.0
        rent_tax = 0.0
        rent_active = (not hdb_sold) and (
            retired or not p.hdb.rent_only_after_retirement
        )
        if rent_active:
            monthly_rent = p.hdb.monthly_rent_today * (1 + p.hdb.rent_inflation) ** i
            gross_rent = monthly_rent * 12.0 * (1 - p.hdb.vacancy_rate)
            maintenance = gross_rent * p.hdb.maintenance_pct_of_rent
            fixed = p.hdb.fixed_annual_costs_today * cum_infl
            prop_tax = gross_rent * p.hdb.property_tax_pct_of_rent
            rental_costs = maintenance + fixed + prop_tax
            net_rent_pretax = gross_rent - rental_costs
            rent_tax = max(net_rent_pretax, 0.0) * p.tax.effective_rate_on_net_rent
        net_rent = net_rent_pretax - rent_tax

        # 4d. HDB sale proceeds (one-off, added to portfolio).
        hdb_sale_proceeds = 0.0
        if p.hdb.sell and (not hdb_sold) and age == p.hdb.sell_age:
            gross_sale = hdb_value
            selling_costs = gross_sale * p.hdb.selling_cost_pct
            hdb_sale_proceeds = gross_sale - selling_costs - max(mortgage, 0.0)
            invest += hdb_sale_proceeds
            mortgage = 0.0
            hdb_sold = True

        # --- 5. Spending (sum of active categories, with dynamic guardrails) ---
        # Split into flexible (adjustable) and essential (never cut) components.
        flex_base = 0.0
        essential = 0.0
        base_breakdown: Dict[str, float] = {}
        for cat in p.spend:
            if cat.retired_only and working:
                continue
            if cat.working_only and retired:
                continue
            amt = (cat.effective_annual(hh.household_size)
                   * (1 + cat.inflation) ** i * cat.multiplier_at(age))
            base_breakdown[cat.name] = amt
            if cat.flexible:
                flex_base += amt
            else:
                essential += amt

        # Dynamic guardrail: adjust flex_factor based on the withdrawal rate that
        # WOULD result at the current factor. Only applies in retirement.
        dyn = p.dynamic
        if dyn.enabled and retired and beg_invest > 0:
            provisional_spend = essential + flex_base * flex_factor
            prov_need = provisional_spend + (mortgage * 0)  # mortgage handled below
            # Approx withdrawal rate ignoring within-year income offset nuance.
            prov_wr = max(provisional_spend - (cpf_life_income + net_rent), 0.0) / beg_invest
            if prov_wr > dyn.upper_wr:
                flex_factor = max(flex_factor * (1 - dyn.cut_step), dyn.min_factor)
            elif prov_wr < dyn.lower_wr:
                flex_factor = min(flex_factor * (1 + dyn.raise_step), dyn.max_factor)

        applied_factor = flex_factor if (dyn.enabled and retired) else 1.0
        spend_total = essential + flex_base * applied_factor
        spend_breakdown = {
            k: (v * applied_factor if any(c.name == k and c.flexible for c in p.spend) else v)
            for k, v in base_breakdown.items()
        }

        # Mortgage payment while loan outstanding (and not yet sold).
        mortgage_paid = 0.0
        if mortgage > 0 and not hdb_sold:
            mortgage_paid = min(mort_payment, mortgage + mortgage * p.hdb.mortgage_rate)
            interest = mortgage * p.hdb.mortgage_rate
            principal = max(mortgage_paid - interest, 0.0)
            mortgage = max(mortgage - principal, 0.0)

        # --- 6. Net cash need for the year ---
        # Cash income that offsets spending (not counting employment savings, which
        # we treat as a portfolio contribution rather than spend offset).
        cash_income = cpf_life_income + net_rent
        total_outflow = spend_total + mortgage_paid
        net_need = total_outflow - cash_income  # positive => must be funded

        # --- 7. Fund the need ---
        withdrawal = 0.0
        contribution = 0.0
        if working:
            # While working: employment savings first cover any need, remainder
            # is invested. If need exceeds savings, withdraw the difference.
            surplus = new_savings - net_need
            if surplus >= 0:
                contribution = surplus
                invest += contribution
            else:
                withdrawal = -surplus
                invest -= withdrawal
        else:
            # Retired: withdraw the net need from the portfolio.
            if net_need > 0:
                withdrawal = net_need
                invest -= withdrawal
            else:
                contribution = -net_need  # rental/CPF exceed spending: reinvest
                invest += contribution

        ruined = invest < 0
        if ruined:
            invest = 0.0

        # --- HDB value appreciation for next year ---
        if not hdb_sold:
            hdb_value *= (1 + p.hdb.appreciation)

        # Withdrawal rate on beginning-of-year portfolio.
        wr = (withdrawal / beg_invest) if beg_invest > 0 else 0.0

        end_networth = invest + cpf + (0 if hdb_sold else max(hdb_value - mortgage, 0.0))

        rows.append({
            "age": age,
            "phase": "Working" if working else "Retired",
            "beg_investments": beg_invest,
            "investment_return": invest_growth,
            "new_savings": new_savings,
            "contribution": contribution,
            "withdrawal": withdrawal,
            "flex_factor": applied_factor,
            "flex_base": flex_base,
            "flex_cut": flex_base * (1 - applied_factor),
            "cpf_beg": beg_cpf,
            "cpf_interest": cpf_interest,
            "cpf_contribution": cpf_contribution_this_year,
            "cpf_life_income": cpf_life_income,
            "cpf_end": cpf,
            "gross_rent": gross_rent,
            "rental_costs": rental_costs,
            "rent_tax": rent_tax,
            "net_rent": net_rent,
            "hdb_value": 0.0 if hdb_sold else hdb_value / (1 + p.hdb.appreciation),
            "mortgage_balance": mortgage,
            "mortgage_paid": mortgage_paid,
            "hdb_sale_proceeds": hdb_sale_proceeds,
            "spending_total": spend_total,
            "total_taxes": rent_tax,
            "net_cash_need": net_need,
            "end_investments": invest,
            "net_worth": end_networth,
            "withdrawal_rate": wr,
            "deflator": cum_infl,
            "end_investments_real": invest / cum_infl,
            "net_worth_real": end_networth / cum_infl,
            "spending_real": spend_total / cum_infl,
            "ruined": ruined,
            **{f"spend::{k}": v for k, v in spend_breakdown.items()},
        })

        # advance career savings & cpf contribution & inflation deflator
        savings *= (1 + p.balances.savings_growth)
        cpf_contrib *= (1 + p.cpf.contribution_growth)
        cum_infl *= (1 + yr_infl)

    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Monte Carlo
# ---------------------------------------------------------------------------
@dataclass
class MonteCarloResult:
    ages: np.ndarray
    end_investments: np.ndarray      # (n_paths, n_years) nominal
    end_investments_real: np.ndarray # (n_paths, n_years) today's dollars
    net_worth_real: np.ndarray
    withdrawal: np.ndarray
    ruined_any: np.ndarray           # (n_paths,) bool: ran out at any point
    success_prob: float
    ending_real_median: float
    ending_real_p10: float
    ending_real_p90: float
    representative_path: pd.DataFrame  # a median-ish full ledger for display


def _correlated_normals(n_paths, n_years, corr, rng):
    z1 = rng.standard_normal((n_paths, n_years))
    z2 = rng.standard_normal((n_paths, n_years))
    z_corr = corr * z1 + np.sqrt(max(1 - corr ** 2, 0.0)) * z2
    return z1, z_corr


def simulate_monte_carlo(p: Params) -> MonteCarloResult:
    hh = p.household
    ages = np.arange(hh.current_age, hh.end_age + 1)
    n_years = len(ages)
    n_paths = p.sim.n_paths
    rng = np.random.default_rng(p.sim.seed)

    # Draw correlated return & inflation shocks.
    z_ret, z_infl = _correlated_normals(
        n_paths, n_years, p.sim.return_inflation_corr, rng
    )
    if p.market.stochastic:
        # Log-normal (geometric) returns: guarantees return > -100% and matches
        # the target ARITHMETIC mean p.market.expected_return with volatility
        # p.market.volatility. m,s are the mean/std of the underlying log-returns.
        mu, sig = p.market.expected_return, p.market.volatility
        s_log = np.sqrt(np.log(1 + (sig ** 2) / (1 + mu) ** 2))
        m_log = np.log(1 + mu) - 0.5 * s_log ** 2
        returns = np.exp(m_log + s_log * z_ret) - 1.0
        inflation = p.market.inflation + p.market.inflation_vol * z_infl
    else:
        returns = np.full((n_paths, n_years), p.market.expected_return)
        inflation = np.full((n_paths, n_years), p.market.inflation)
    inflation = np.clip(inflation, -0.02, 0.20)

    end_inv = np.zeros((n_paths, n_years))
    end_inv_real = np.zeros((n_paths, n_years))
    nw_real = np.zeros((n_paths, n_years))
    withdrawals = np.zeros((n_paths, n_years))
    ruined_any = np.zeros(n_paths, dtype=bool)

    # Precompute deterministic-per-year multipliers that don't depend on the path.
    # We run the full ledger vectorised across paths for speed.
    invest = np.full(n_paths, p.balances.investments_start)
    cpf = np.full(n_paths, p.balances.cpf_start)
    hdb_value = np.full(n_paths, p.hdb.value_start)
    mortgage = np.full(n_paths, p.hdb.mortgage_balance_start)
    mort_payment = _annual_mortgage_payment(
        p.hdb.mortgage_balance_start, p.hdb.mortgage_rate,
        p.hdb.mortgage_years_remaining,
    )
    savings = p.balances.annual_savings
    cpf_contrib = p.cpf.annual_contribution(hh.household_size)
    hdb_sold = np.zeros(n_paths, dtype=bool)
    cum_infl = np.ones(n_paths)
    flex_factor = np.ones(n_paths)  # per-path guardrail multiplier on flexible spend

    years_to_start = max(p.cpf.payout_age - hh.current_age, 0)
    cpf_life_base_monthly = p.cpf.monthly_payout(hh.household_size)
    if p.cpf.inflate_payout_to_start:
        cpf_life_base_monthly *= (1 + p.market.inflation) ** years_to_start

    for i, age in enumerate(ages):
        working = age < hh.retirement_age
        retired = not working
        r = returns[:, i]
        infl = inflation[:, i]

        invest = invest * (1 + r)
        cpf = cpf * (1 + p.cpf.interest_rate)
        if working:
            cpf = cpf + cpf_contrib

        new_savings = savings if working else 0.0

        cpf_life_income = np.zeros(n_paths)
        if age >= p.cpf.payout_age:
            years_since = age - p.cpf.payout_age
            monthly = cpf_life_base_monthly * (1 + p.cpf.payout_escalation) ** years_since
            cpf_life_income = np.full(n_paths, monthly * 12.0)
            cpf = np.maximum(cpf - cpf_life_income, 0.0)

        # Rental
        net_rent = np.zeros(n_paths)
        rent_active_scalar = retired or not p.hdb.rent_only_after_retirement
        if rent_active_scalar:
            monthly_rent = p.hdb.monthly_rent_today * (1 + p.hdb.rent_inflation) ** i
            gross = monthly_rent * 12.0 * (1 - p.hdb.vacancy_rate)
            maintenance = gross * p.hdb.maintenance_pct_of_rent
            fixed = p.hdb.fixed_annual_costs_today * cum_infl
            prop_tax = gross * p.hdb.property_tax_pct_of_rent
            net_pretax = gross - (maintenance + fixed + prop_tax)
            tax = np.maximum(net_pretax, 0.0) * p.tax.effective_rate_on_net_rent
            net_rent = np.where(hdb_sold, 0.0, net_pretax - tax)

        # HDB sale
        if p.hdb.sell and age == p.hdb.sell_age:
            not_yet = ~hdb_sold
            gross_sale = hdb_value
            proceeds = gross_sale * (1 - p.hdb.selling_cost_pct) - np.maximum(mortgage, 0)
            invest = invest + np.where(not_yet, proceeds, 0.0)
            mortgage = np.where(not_yet, 0.0, mortgage)
            hdb_sold = hdb_sold | not_yet

        # Spending (split flexible vs essential for dynamic guardrails)
        flex_base = np.zeros(n_paths)
        essential = np.zeros(n_paths)
        for cat in p.spend:
            if cat.retired_only and working:
                continue
            if cat.working_only and retired:
                continue
            amt = (cat.effective_annual(hh.household_size)
                   * (1 + cat.inflation) ** i * cat.multiplier_at(age))
            if cat.flexible:
                flex_base = flex_base + amt
            else:
                essential = essential + amt

        dyn = p.dynamic
        if dyn.enabled and retired:
            safe_inv = np.where(invest > 0, invest, 1.0)
            provisional_spend = essential + flex_base * flex_factor
            prov_wr = np.maximum(provisional_spend - (cpf_life_income + net_rent), 0.0) / safe_inv
            over = (prov_wr > dyn.upper_wr) & (invest > 0)
            under = (prov_wr < dyn.lower_wr) & (invest > 0)
            flex_factor = np.where(over, np.maximum(flex_factor * (1 - dyn.cut_step), dyn.min_factor), flex_factor)
            flex_factor = np.where(under, np.minimum(flex_factor * (1 + dyn.raise_step), dyn.max_factor), flex_factor)
            spend_total = essential + flex_base * flex_factor
        else:
            spend_total = essential + flex_base

        # Mortgage
        mortgage_paid = np.zeros(n_paths)
        active_loan = (mortgage > 0) & (~hdb_sold)
        if np.any(active_loan):
            interest = mortgage * p.hdb.mortgage_rate
            pay = np.minimum(mort_payment, mortgage + interest)
            principal = np.maximum(pay - interest, 0.0)
            mortgage = np.where(active_loan, np.maximum(mortgage - principal, 0.0), mortgage)
            mortgage_paid = np.where(active_loan, pay, 0.0)

        cash_income = cpf_life_income + net_rent
        total_outflow = spend_total + mortgage_paid
        net_need = total_outflow - cash_income

        wd = np.zeros(n_paths)
        if working:
            surplus = new_savings - net_need
            invest = invest + np.where(surplus >= 0, surplus, surplus)  # add surplus or subtract shortfall
            wd = np.where(surplus < 0, -surplus, 0.0)
        else:
            wd = np.maximum(net_need, 0.0)
            invest = invest - net_need  # negative need => reinvest surplus

        newly_ruined = invest < 0
        ruined_any = ruined_any | newly_ruined
        invest = np.maximum(invest, 0.0)

        if not np.all(hdb_sold):
            hdb_value = np.where(hdb_sold, hdb_value, hdb_value * (1 + p.hdb.appreciation))

        cum_infl = cum_infl * (1 + infl)
        networth = invest + cpf + np.where(hdb_sold, 0.0, np.maximum(hdb_value - mortgage, 0.0))

        end_inv[:, i] = invest
        end_inv_real[:, i] = invest / cum_infl
        nw_real[:, i] = networth / cum_infl
        withdrawals[:, i] = wd

        savings *= (1 + p.balances.savings_growth)
        cpf_contrib *= (1 + p.cpf.contribution_growth)

    success_prob = float(np.mean(~ruined_any))
    ending_real = end_inv_real[:, -1]
    result = MonteCarloResult(
        ages=ages,
        end_investments=end_inv,
        end_investments_real=end_inv_real,
        net_worth_real=nw_real,
        withdrawal=withdrawals,
        ruined_any=ruined_any,
        success_prob=success_prob,
        ending_real_median=float(np.median(ending_real)),
        ending_real_p10=float(np.percentile(ending_real, 10)),
        ending_real_p90=float(np.percentile(ending_real, 90)),
        representative_path=simulate_deterministic(p),
    )
    return result
