"""
ui_controls.py
==============
Builds the Streamlit sidebar from the Params dataclasses so that EVERY assumption
is editable. Returns a fully-populated Params object.
"""
from __future__ import annotations

import streamlit as st

from parameters import (
    Params, Household, Balances, Market, CPF, HDB, Tax, Objective, SimControl,
    default_spend_categories, SpendCategory,
)


def _pct(label, value, key, help=None, step=0.25, minv=-5.0, maxv=30.0):
    return st.number_input(
        label, value=float(value * 100), step=step, min_value=minv, max_value=maxv,
        key=key, help=help, format="%.2f"
    ) / 100.0


def build_params() -> Params:
    st.sidebar.title("Assumptions")
    st.sidebar.caption("Every number here is editable. Nothing is hidden.")

    p = Params()

    with st.sidebar.expander("1. Household & timeline", expanded=True):
        p.household.current_age = st.number_input("Current age (both spouses)", 25, 60, 32)
        p.household.retirement_age = st.slider("Retirement age", 36, 60, 45)
        p.household.end_age = st.slider("Plan until age", 90, 110, 100)
        p.household.husband_age = p.household.current_age
        p.household.wife_age = p.household.current_age

    with st.sidebar.expander("2. Opening balances & savings"):
        p.balances.investments_start = st.number_input(
            "Cash + investments (SGD)", 0, 20_000_000, 1_100_000, step=50_000)
        p.balances.cpf_start = st.number_input(
            "CPF total, both spouses (SGD)", 0, 5_000_000, 500_000, step=25_000)
        p.balances.annual_savings = st.number_input(
            "Annual savings while working (SGD)", 0, 500_000, 90_000, step=5_000)
        p.balances.savings_growth = _pct("Savings growth /yr", 0.02, "sav_g")

    with st.sidebar.expander("3. Investment & market"):
        p.market.stochastic = st.checkbox("Monte Carlo (random returns)", True)
        p.market.expected_return = _pct("Expected return /yr", 0.06, "ret")
        p.market.volatility = _pct("Volatility /yr", 0.12, "vol", minv=0.0)
        p.market.inflation = _pct("General inflation /yr", 0.025, "infl")
        p.market.inflation_vol = _pct("Inflation volatility", 0.01, "iv", minv=0.0)
        p.market.safe_withdrawal_rate = _pct("Reference SWR", 0.035, "swr", minv=0.0)

    with st.sidebar.expander("4. CPF"):
        p.cpf.interest_rate = _pct("CPF blended interest /yr", 0.04, "cpf_i", minv=0.0)
        p.cpf.annual_contribution = st.number_input(
            "Net CPF contribution /yr (SGD)", 0, 200_000, 34_000, step=1_000)
        p.cpf.contribution_growth = _pct("Contribution growth /yr", 0.02, "cpf_cg")
        p.cpf.payout_age = st.slider("CPF LIFE start age", 60, 75, 65)
        p.cpf.monthly_payout_today = st.number_input(
            "CPF LIFE monthly payout, both (today's SGD)", 0, 20_000, 3_000, step=100)
        p.cpf.payout_escalation = _pct("Payout escalation /yr", 0.0, "cpf_esc", minv=0.0)
        p.cpf.inflate_payout_to_start = st.checkbox(
            "Inflate payout to start age", True,
            help="If on, today's payout figure is grown by inflation until the start age.")

    with st.sidebar.expander("5. HDB property"):
        p.hdb.value_start = st.number_input("Current flat value (SGD)", 0, 3_000_000, 650_000, step=25_000)
        p.hdb.appreciation = _pct("Appreciation /yr", 0.02, "hdb_app")
        p.hdb.mortgage_balance_start = st.number_input("Mortgage balance (SGD)", 0, 2_000_000, 400_000, step=10_000)
        p.hdb.mortgage_rate = _pct("Mortgage rate /yr", 0.026, "mrate", minv=0.0)
        p.hdb.mortgage_years_remaining = st.slider("Mortgage years left", 0, 30, 20)
        p.hdb.monthly_rent_today = st.number_input("Monthly rent today (SGD)", 0, 20_000, 3_200, step=100)
        p.hdb.rent_inflation = _pct("Rent inflation /yr", 0.02, "rinf")
        p.hdb.vacancy_rate = _pct("Vacancy rate", 0.06, "vac", minv=0.0)
        p.hdb.maintenance_pct_of_rent = _pct("Maintenance (% of rent)", 0.12, "maint", minv=0.0)
        p.hdb.fixed_annual_costs_today = st.number_input("Fixed annual costs (SGD)", 0, 20_000, 1_800, step=100)
        p.hdb.property_tax_pct_of_rent = _pct("Property tax (% of rent)", 0.10, "ptax", minv=0.0)
        p.hdb.rent_only_after_retirement = st.checkbox("Rent only after retirement", True)
        colA, colB = st.columns(2)
        p.hdb.sell = colA.checkbox("Sell HDB?", False)
        p.hdb.sell_age = colB.slider("Sell age", 60, 100, 70)
        p.hdb.selling_cost_pct = _pct("Selling cost %", 0.02, "sell_c", minv=0.0)

    with st.sidebar.expander("6. Tax"):
        p.tax.effective_rate_on_net_rent = _pct("Effective tax on net rent", 0.07, "trent", minv=0.0)
        p.tax.effective_rate_other_income = _pct("Effective tax on other income", 0.0, "toth", minv=0.0)

    with st.sidebar.expander("7. Die-With-Zero objective"):
        p.objective.max_ruin_probability = _pct("Max acceptable ruin prob", 0.05, "ruin", minv=0.0, maxv=50.0)
        p.objective.target_ending_real_low = st.number_input(
            "Target ending assets LOW (today's SGD)", 0, 3_000_000, 200_000, step=25_000)
        p.objective.target_ending_real_high = st.number_input(
            "Target ending assets HIGH (today's SGD)", 0, 5_000_000, 500_000, step=25_000)
        p.objective.emergency_fund_today = st.number_input(
            "Emergency fund held aside (today's SGD)", 0, 500_000, 60_000, step=10_000)

    with st.sidebar.expander("8. Simulation controls"):
        p.sim.n_paths = st.select_slider("Monte Carlo paths", [500, 1000, 2000, 4000, 8000], 2000)
        p.sim.seed = st.number_input("Random seed", 0, 99999, 42)
        p.sim.return_inflation_corr = st.slider("Return/inflation correlation", -0.9, 0.9, -0.2, 0.1)

    with st.sidebar.expander("9. Spending categories (today's SGD/yr)"):
        st.caption("Edit base amount and inflation per category.")
        cats = default_spend_categories()
        new_cats = []
        for i, c in enumerate(cats):
            st.markdown(f"**{c.name}**")
            col1, col2 = st.columns(2)
            amt = col1.number_input("Amount", 0, 500_000, int(c.annual_today),
                                    step=500, key=f"amt_{i}", label_visibility="collapsed")
            inf = col2.number_input("Infl %", -5.0, 20.0, float(c.inflation * 100),
                                    step=0.25, key=f"inf_{i}", label_visibility="collapsed") / 100.0
            new_cats.append(SpendCategory(
                c.name, amt, inf, c.phase_multipliers, c.retired_only, c.working_only))
        p.spend = new_cats

    return p
