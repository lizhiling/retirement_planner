"""
app.py  --  Singapore "Die With Zero" Retirement Planner
========================================================
Interactive Streamlit dashboard. Run with:

    ./.venv/bin/streamlit run app.py

Every assumption lives in the sidebar (see ui_controls.py). The main pane is
organised into the sections requested in the brief:
  1. Executive summary
  2. Key assumptions
  3. Year-by-year table
  4. Charts
  5. Sensitivity / scenarios
  6. Recommendations
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from parameters import Params
from engine import simulate_deterministic, simulate_monte_carlo
from analysis import (
    retirement_readiness_sweep, recommend_earliest_age, scenario_table,
    hdb_scenarios, stress_tests, die_with_zero_optimize,
)
from ui_controls import build_params
import charts

st.set_page_config(page_title="SG Die-With-Zero Planner", layout="wide", page_icon="")


def sgd(x, real=False):
    suffix = " (today's $)" if real else ""
    return f"S${x:,.0f}{suffix}"


@st.cache_data(show_spinner=False)
def _mc(params_dict, _p):
    return simulate_monte_carlo(_p)


p = build_params()

st.title("Singapore Retirement Cash-Flow Model — *Die With Zero*")
st.caption(
    "Goal: maximise lifetime spending & experiences while keeping the probability "
    "of running out of money below the chosen tolerance. Not maximising inheritance."
)

# Run core simulations once.
with st.spinner("Running Monte Carlo simulation..."):
    mc = simulate_monte_carlo(p)
    ledger = mc.representative_path

r_age = p.household.retirement_age
tabs = st.tabs([
    " Executive summary", " Assumptions", " Year-by-year", " Charts",
    " Sensitivity & scenarios", " Retirement readiness", " Die-With-Zero",
])

# ---------------------------------------------------------------- Executive
with tabs[0]:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Retirement age (tested)", r_age)
    c2.metric("Probability of success", f"{mc.success_prob*100:.1f}%",
              help="Share of Monte Carlo paths where the investment portfolio never hits zero before the plan horizon.")
    c3.metric("Median ending assets", sgd(mc.ending_real_median, True))
    c4.metric("Unlucky (p10) ending", sgd(mc.ending_real_p10, True))

    ok = mc.success_prob >= (1 - p.objective.max_ruin_probability)
    if ok:
        st.success(f"At retirement age {r_age}, this plan meets your ruin tolerance "
                   f"(success {mc.success_prob*100:.1f}% ≥ {(1-p.objective.max_ruin_probability)*100:.0f}%).")
    else:
        st.error(f"At retirement age {r_age}, this plan FAILS your ruin tolerance "
                 f"(success {mc.success_prob*100:.1f}% < {(1-p.objective.max_ruin_probability)*100:.0f}%). "
                 "Delay retirement, cut spending, or check the Die-With-Zero tab for a sustainable plan.")

    st.markdown("#### What this model does")
    st.markdown(
        """
- **Separates** liquid investments, CPF (locked until CPF LIFE), and the HDB flat.
- **Simulates every year** from your current age to the plan horizon with a full
  cash-flow ledger: returns, savings, withdrawals, CPF interest & payouts, rental
  income, taxes, and category-level spending that each grow at their own inflation.
- Runs a **Monte Carlo** with log-normal returns so **sequence-of-returns risk**
  (a bad market early in retirement) is captured — the single biggest threat to an
  early retiree.
- The **Die-With-Zero** tab finds the *most you can safely spend* rather than the
  most you can hoard.
        """
    )
    st.info(
        "**Key finding to keep in mind:** because you may retire in your 40s and plan "
        "to age 100, your money must last ~55+ years. Over such a long horizon a "
        "5%-ruin-safe plan will, in *typical/lucky* markets, still leave a large "
        "cushion — hitting exactly zero is impossible without accepting more risk. "
        "The Die-With-Zero tab shows both a safety-first plan and an aggressive plan."
    )

# ---------------------------------------------------------------- Assumptions
with tabs[1]:
    st.subheader("Key assumptions (all editable in the sidebar)")
    a1, a2 = st.columns(2)
    with a1:
        st.markdown("**Market & CPF**")
        st.table(pd.DataFrame({
            "Assumption": ["Expected return", "Volatility", "Inflation", "Inflation vol",
                           "CPF interest", "CPF LIFE start", "CPF LIFE monthly (today)",
                           "Monte Carlo paths"],
            "Value": [f"{p.market.expected_return*100:.2f}%", f"{p.market.volatility*100:.2f}%",
                      f"{p.market.inflation*100:.2f}%", f"{p.market.inflation_vol*100:.2f}%",
                      f"{p.cpf.interest_rate*100:.2f}%", p.cpf.payout_age,
                      sgd(p.cpf.monthly_payout_today), p.sim.n_paths],
        }))
    with a2:
        st.markdown("**HDB & objective**")
        st.table(pd.DataFrame({
            "Assumption": ["Flat value", "Appreciation", "Mortgage", "Mortgage rate",
                           "Monthly rent (today)", "Vacancy", "Sell HDB?",
                           "Max ruin prob", "Target ending band"],
            "Value": [sgd(p.hdb.value_start), f"{p.hdb.appreciation*100:.1f}%",
                      sgd(p.hdb.mortgage_balance_start), f"{p.hdb.mortgage_rate*100:.2f}%",
                      sgd(p.hdb.monthly_rent_today), f"{p.hdb.vacancy_rate*100:.0f}%",
                      f"Yes @ {p.hdb.sell_age}" if p.hdb.sell else "No",
                      f"{p.objective.max_ruin_probability*100:.0f}%",
                      f"{sgd(p.objective.target_ending_real_low)}–{sgd(p.objective.target_ending_real_high)}"],
        }))
    st.markdown("**Spending categories (today's SGD/yr, each grows at its own inflation)**")
    st.dataframe(pd.DataFrame([{
        "Category": c.name, "Annual (today)": c.annual_today,
        "Inflation": f"{c.inflation*100:.1f}%",
        "Applies": ("Retired only" if c.retired_only else
                    "Working only" if c.working_only else "All years"),
    } for c in p.spend]), use_container_width=True, hide_index=True)

# ---------------------------------------------------------------- Year table
with tabs[2]:
    st.subheader("Year-by-year ledger (representative median-assumption path)")
    real = st.toggle("Show spending & assets in today's dollars", value=False)
    show = ledger.copy()
    cols = ["age", "phase", "beg_investments", "investment_return", "new_savings",
            "withdrawal", "cpf_end", "cpf_life_income", "net_rent", "total_taxes",
            "spending_total", "end_investments", "net_worth", "withdrawal_rate"]
    disp = show[cols].copy()
    disp["withdrawal_rate"] = (disp["withdrawal_rate"] * 100).round(2)
    money_cols = [c for c in cols if c not in ("age", "phase", "withdrawal_rate")]
    fmt = {c: "{:,.0f}" for c in money_cols}
    fmt["withdrawal_rate"] = "{:.2f}%"
    st.dataframe(disp.style.format(fmt), use_container_width=True, height=560, hide_index=True)
    st.download_button("Download full ledger (CSV)", ledger.to_csv(index=False),
                       "retirement_ledger.csv", "text/csv")

# ---------------------------------------------------------------- Charts
with tabs[3]:
    st.subheader("Monte Carlo fan charts & representative path")
    cc1, cc2 = st.columns(2)
    with cc1:
        st.plotly_chart(charts.fan_chart(mc.ages, mc.end_investments_real,
                        "Investment balance (today's $)", "SGD"), use_container_width=True)
        st.plotly_chart(charts.fan_chart(mc.ages, mc.net_worth_real,
                        "Net worth (today's $)", "SGD"), use_container_width=True)
    with cc2:
        st.plotly_chart(charts.line_chart(ledger, "age", ["cpf_end"],
                        "CPF balance (nominal)", "SGD", colors=["#9467bd"]), use_container_width=True)
        st.plotly_chart(charts.withdrawal_rate_chart(ledger, p.market.safe_withdrawal_rate),
                        use_container_width=True)
    st.plotly_chart(charts.stacked_spending(ledger, [c.name for c in p.spend]),
                    use_container_width=True)
    st.plotly_chart(charts.income_chart(ledger), use_container_width=True)

# ---------------------------------------------------------------- Sensitivity
with tabs[4]:
    st.subheader("Market scenarios")
    with st.spinner("Running scenarios..."):
        sc = scenario_table(p)
    scd = sc.copy()
    for c in ["expected_return", "volatility", "inflation", "success_prob"]:
        scd[c] = (scd[c] * 100).round(1)
    for c in ["ending_real_median", "ending_real_p10", "ending_real_p90"]:
        scd[c] = scd[c].round(0)
    st.dataframe(scd, use_container_width=True, hide_index=True)

    st.subheader("Stress tests & sensitivity")
    with st.spinner("Running stress tests..."):
        stress = stress_tests(p)
    sd = stress.copy()
    sd["success_prob"] = (sd["success_prob"] * 100).round(1)
    sd["ending_real_median"] = sd["ending_real_median"].round(0)
    st.dataframe(sd, use_container_width=True, hide_index=True)

    st.subheader("HDB strategy: keep vs. sell")
    with st.spinner("Comparing HDB scenarios..."):
        hdb = hdb_scenarios(p)
    hd = hdb.copy()
    hd["success_prob"] = (hd["success_prob"] * 100).round(1)
    for c in ["ending_real_median", "ending_real_p10", "net_worth_real_end"]:
        hd[c] = hd[c].round(0)
    st.dataframe(hd, use_container_width=True, hide_index=True)
    st.caption("Selling the HDB converts an appreciating, income-producing asset into "
               "liquid capital. It raises spendable liquidity but usually lowers total "
               "net worth (you lose rent + future appreciation) and, for this couple who "
               "live abroad cheaply, is rarely needed for sustainability.")

# ---------------------------------------------------------------- Readiness
with tabs[5]:
    st.subheader("Retirement readiness by age")
    with st.spinner("Sweeping retirement ages 36–50..."):
        sweep = retirement_readiness_sweep(p)
    st.plotly_chart(charts.success_bar(sweep), use_container_width=True)
    swd = sweep.copy()
    swd["success_prob"] = (swd["success_prob"] * 100).round(1)
    for c in ["required_investments_at_retire", "ending_real_median",
              "ending_real_p10", "ending_real_p90", "required_cpf", "required_emergency_fund"]:
        swd[c] = swd[c].round(0)
    st.dataframe(swd, use_container_width=True, hide_index=True)

    earliest = recommend_earliest_age(sweep, 1 - p.objective.max_ruin_probability)
    if earliest:
        st.success(f"**Earliest financially sustainable retirement age at current spending: {earliest}** "
                   f"(first age meeting your {(1-p.objective.max_ruin_probability)*100:.0f}% success target).")
    else:
        st.warning("No tested retirement age (36–50) meets your success target at the current "
                   "spending level. Reduce spending (see Die-With-Zero tab) or increase savings/returns. "
                   "Note: 'required investments' shows the median portfolio you'd hold entering each age.")

# ---------------------------------------------------------------- Die With Zero
with tabs[6]:
    st.subheader("Die-With-Zero optimisation")
    st.caption("Finds how much you can spend on flexible categories (travel, housing "
               "abroad, daily living, discretionary) while respecting your ruin tolerance "
               "and end-of-life cushion.")
    with st.spinner("Optimising spending..."):
        opt = die_with_zero_optimize(p)

    o1, o2, o3 = st.columns(3)
    o1.metric("Recommended flexible-spend scale", f"{opt['scale']*100:.0f}%",
              help="Multiplier applied to your flexible spending categories vs. the sidebar baseline.")
    o2.metric("Success at recommended plan", f"{opt['success_prob']*100:.1f}%")
    o3.metric("Median ending (safe plan)", sgd(opt["ending_real_median"], True))

    st.markdown("#### Recommended annual spending (today's SGD)")
    st.table(pd.DataFrame({
        "Metric": ["Annual spend BEFORE CPF LIFE", "Annual spend AFTER CPF LIFE",
                   "Max travel budget", "Max discretionary spend",
                   "Unlucky (p10) ending assets", "Lucky (p90) ending assets"],
        "Amount": [sgd(opt["annual_spend_before_cpf_today"]),
                   sgd(opt["annual_spend_after_cpf_today"]),
                   sgd(opt["max_travel_budget_today"]),
                   sgd(opt["max_discretionary_today"]),
                   sgd(opt["ending_real_p10"]), sgd(opt["ending_real_p90"])],
    }))

    st.markdown("#### Safety-first vs. aggressive (true Die-With-Zero) trade-off")
    st.table(pd.DataFrame({
        "Plan": ["Safety-first (p10 cushion protected)", "Aggressive (median → target band)"],
        "Flexible-spend scale": [f"{opt['scale']*100:.0f}%", f"{opt['aggressive_scale']*100:.0f}%"],
        "Spend before CPF LIFE (today's $)": [sgd(opt["annual_spend_before_cpf_today"]),
                                              sgd(opt["aggressive_spend_before_cpf_today"])],
        "Success prob": [f"{opt['success_prob']*100:.0f}%", f"{opt['aggressive_success_prob']*100:.0f}%"],
        "Median ending (today's $)": [sgd(opt["ending_real_median"]),
                                      sgd(opt["aggressive_ending_real_median"])],
    }))

    st.markdown("#### Best withdrawal strategy by age")
    st.markdown(
        f"""
- **Working years (to {r_age}):** live off employment income; keep saving; do **not**
  touch investments. CPF accrues automatically and is locked.
- **Early retirement ({r_age}–{p.cpf.payout_age}):** this is the highest-withdrawal
  phase — no CPF LIFE yet. Fund living + heavy travel from the **portfolio + net rental**.
  Front-load experiences here (the "go-go" years) but keep the first-few-years
  withdrawal disciplined to survive sequence-of-returns risk.
- **CPF LIFE onward ({p.cpf.payout_age}+):** a lifelong income floor kicks in
  (≈ {sgd(p.cpf.monthly_payout_today)}/mo today) plus rental — together they cover a
  large share of the (now lower, "slow-go") spending, so portfolio withdrawals drop.
- **Late life (80+):** travel naturally tapers; healthcare rises. Draw down remaining
  assets deliberately toward the target cushion rather than preserving them.
        """
    )
    st.info("Recommendation strategy: use a **guardrail** approach — spend at the "
            "recommended level, but if the portfolio falls materially behind the median "
            "path in the first ~10 retirement years, trim flexible/travel spend by "
            "10–15% for a couple of years. This dynamic rule is worth more than any "
            "single fixed withdrawal rate.")

st.sidebar.markdown("---")
st.sidebar.caption("Model is illustrative, not financial advice. Validate CPF LIFE, "
                   "IRAS rental tax and HDB rules against official sources.")
