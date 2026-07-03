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
from i18n import t, tcat
import charts

st.set_page_config(page_title="SG Die-With-Zero Planner", layout="wide", page_icon="")


def sgd(x, real=False):
    """Compact SGD formatter: 1,234 -> S$1.2K, 2,500,000 -> S$2.5M."""
    suffix = (" (" + t("today's $") + ")") if real else ""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return f"{x}{suffix}"
    sign = "-" if v < 0 else ""
    a = abs(v)
    if a >= 1_000_000:
        body = f"{a/1_000_000:.2f}M"
    elif a >= 1_000:
        body = f"{a/1_000:.1f}K"
    else:
        body = f"{a:.0f}"
    return f"{sign}S${body}{suffix}"


@st.cache_data(show_spinner=False)
def _mc(params_dict, _p):
    return simulate_monte_carlo(_p)


p = build_params()

st.title(t("Singapore Retirement Cash-Flow Model — *Die With Zero*"))
st.caption(t(
    "Goal: maximise lifetime spending & experiences while keeping the probability "
    "of running out of money below the chosen tolerance. Not maximising inheritance."
))

# Run core simulations once.
with st.spinner(t("Running Monte Carlo simulation...")):
    mc = simulate_monte_carlo(p)
    ledger = mc.representative_path

r_age = p.household.retirement_age
tabs = st.tabs([
    t(" Executive summary"), t(" Assumptions"), t(" Year-by-year"), t(" Charts"),
    t(" Sensitivity & scenarios"), t(" Retirement readiness"), t(" Die-With-Zero"),
])

# ---------------------------------------------------------------- Executive
with tabs[0]:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(t("Retirement age (tested)"), r_age)
    c2.metric(t("Probability of success"), f"{mc.success_prob*100:.1f}%",
              help=t("Share of Monte Carlo paths where the investment portfolio never hits zero before the plan horizon."))
    c3.metric(t("Median ending assets"), sgd(mc.ending_real_median, True))
    c4.metric(t("Unlucky (p10) ending"), sgd(mc.ending_real_p10, True))

    ok = mc.success_prob >= (1 - p.objective.max_ruin_probability)
    target_pct = (1 - p.objective.max_ruin_probability) * 100
    _v_ok = t("verdict_ok")
    if _v_ok == "verdict_ok":
        _v_ok = ("At retirement age {r_age}, this plan meets your ruin tolerance "
                 "(success {succ:.1f}% ≥ {target:.0f}%).")
    _v_fail = t("verdict_fail")
    if _v_fail == "verdict_fail":
        _v_fail = ("At retirement age {r_age}, this plan FAILS your ruin tolerance "
                   "(success {succ:.1f}% < {target:.0f}%). Delay retirement, cut spending, "
                   "or check the Die-With-Zero tab for a sustainable plan.")
    if ok:
        st.success(_v_ok.format(r_age=r_age, succ=mc.success_prob*100, target=target_pct))
    else:
        st.error(_v_fail.format(r_age=r_age, succ=mc.success_prob*100, target=target_pct))

    st.markdown("#### " + t("What this model does"))
    st.markdown(t("exec_what_model_does") if t("exec_what_model_does") != "exec_what_model_does" else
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
    st.info(t("exec_key_finding") if t("exec_key_finding") != "exec_key_finding" else (
        "**Key finding to keep in mind:** because you may retire in your 40s and plan "
        "to age 100, your money must last ~55+ years. Over such a long horizon a "
        "5%-ruin-safe plan will, in *typical/lucky* markets, still leave a large "
        "cushion — hitting exactly zero is impossible without accepting more risk. "
        "The Die-With-Zero tab shows both a safety-first plan and an aggressive plan."
    ))

# ---------------------------------------------------------------- Assumptions
with tabs[1]:
    st.subheader(t("Key assumptions (all editable in the sidebar)"))
    a1, a2 = st.columns(2)
    with a1:
        st.markdown("**" + t("Market & CPF") + "**")
        st.table(pd.DataFrame({
            t("Assumption"): [t("Expected return"), t("Volatility"), t("Inflation"), t("Inflation vol"),
                           t("CPF interest"), t("CPF LIFE start"), t("CPF LIFE monthly (today)"),
                           t("Monte Carlo paths")],
            t("Value"): [f"{p.market.expected_return*100:.2f}%", f"{p.market.volatility*100:.2f}%",
                      f"{p.market.inflation*100:.2f}%", f"{p.market.inflation_vol*100:.2f}%",
                      f"{p.cpf.interest_rate*100:.2f}%", str(p.cpf.payout_age),
                      sgd(p.cpf.monthly_payout(p.household.household_size)), f"{p.sim.n_paths:,}"],
        }))
    with a2:
        st.markdown("**" + t("HDB & objective") + "**")
        sell_val = t("Yes @ {age}").format(age=p.hdb.sell_age) if p.hdb.sell else t("No")
        st.table(pd.DataFrame({
            t("Assumption"): [t("Flat value"), t("Appreciation"), t("Mortgage"), t("Mortgage rate"),
                           t("Monthly rent (today)"), t("Vacancy"), t("Sell HDB?"),
                           t("Max ruin prob"), t("Target ending band")],
            t("Value"): [sgd(p.hdb.value_start), f"{p.hdb.appreciation*100:.1f}%",
                      sgd(p.hdb.mortgage_balance_start), f"{p.hdb.mortgage_rate*100:.2f}%",
                      sgd(p.hdb.monthly_rent_today), f"{p.hdb.vacancy_rate*100:.0f}%",
                      sell_val,
                      f"{p.objective.max_ruin_probability*100:.0f}%",
                      f"{sgd(p.objective.target_ending_real_low)}–{sgd(p.objective.target_ending_real_high)}"],
        }))
    st.markdown("**" + t("Spending categories (today's SGD/yr, each grows at its own inflation)") + "**")
    hh_size = p.household.household_size
    st.dataframe(pd.DataFrame([{
        t("Category"): tcat(c.name), t("Annual (today)"): c.effective_annual(hh_size),
        t("Inflation"): f"{c.inflation*100:.1f}%",
        t("Scaling"): (t("/person") if c.per_person else t("shared")),
        t("Applies"): (t("Retired only") if c.retired_only else
                    t("Working only") if c.working_only else t("All years")),
    } for c in p.spend]), use_container_width=True, hide_index=True)

    # Phase-aware spending totals (today's SGD), reflecting household size.
    working_total = sum(c.effective_annual(hh_size) for c in p.spend if not c.retired_only)
    retired_total = sum(c.effective_annual(hh_size) for c in p.spend if not c.working_only)
    all_years_total = sum(
        c.effective_annual(hh_size) for c in p.spend if not c.retired_only and not c.working_only)
    tc1, tc2, tc3 = st.columns(3)
    tc1.metric(t("Total spend while WORKING"), sgd(working_total, True),
              help=t("Sum of all-years + working-only categories (today's SGD/yr)."))
    tc2.metric(t("Total spend when RETIRED"), sgd(retired_total, True),
              help=t("Sum of all-years + retired-only categories, at the go-go base (today's SGD/yr)."))
    tc3.metric(t("Shared (all-years) spend"), sgd(all_years_total, True),
              help=t("Categories that apply in every year (today's SGD/yr)."))
    st.caption(t("Totals are base amounts in today's dollars before inflation and before "
               "life-phase (go-go/slow-go/no-go) multipliers. Actual yearly spend is shown "
               "in the Year-by-year and Charts tabs."))

# ---------------------------------------------------------------- Year table
with tabs[2]:
    st.subheader(t("Year-by-year ledger (representative median-assumption path)"))
    real = st.toggle(t("Show spending & assets in today's dollars"), value=False)
    show = ledger.copy()
    cols = ["age", "phase", "beg_investments", "investment_return", "new_savings",
            "withdrawal", "cpf_end", "cpf_life_income", "net_rent", "total_taxes",
            "spending_total", "end_investments", "net_worth", "withdrawal_rate"]
    disp = show[cols].copy()
    money_cols = [c for c in cols if c not in ("age", "phase", "withdrawal_rate")]
    if real:
        # Convert every nominal money column to today's purchasing power by
        # dividing by that year's cumulative-inflation deflator.
        for c in money_cols:
            disp[c] = disp[c] / show["deflator"]
    disp["withdrawal_rate"] = (disp["withdrawal_rate"] * 100).round(2)
    fmt = {c: "{:,.0f}" for c in money_cols}
    fmt["withdrawal_rate"] = "{:.2f}%"
    unit = t("today's SGD") if real else t("nominal SGD")
    st.caption(t("Money columns shown in **{unit}**.").format(unit=unit))
    st.dataframe(disp.style.format(fmt), use_container_width=True, height=560, hide_index=True)
    st.download_button(t("Download full ledger (CSV)"), ledger.to_csv(index=False),
                       "retirement_ledger.csv", "text/csv")

# ---------------------------------------------------------------- Charts
with tabs[3]:
    st.subheader(t("Monte Carlo fan charts & representative path"))
    cc1, cc2 = st.columns(2)
    with cc1:
        st.plotly_chart(charts.fan_chart(mc.ages, mc.end_investments_real,
                        t("Investment balance (today's $)"), "SGD"), use_container_width=True)
        st.plotly_chart(charts.fan_chart(mc.ages, mc.net_worth_real,
                        t("Net worth (today's $)"), "SGD"), use_container_width=True)
    with cc2:
        st.plotly_chart(charts.line_chart(ledger, "age", ["cpf_end"],
                        t("CPF balance (nominal)"), "SGD", colors=["#9467bd"]), use_container_width=True)
        st.plotly_chart(charts.withdrawal_rate_chart(ledger, p.market.safe_withdrawal_rate,
                        title=t("Portfolio withdrawal rate"),
                        xaxis=t("Age"), yaxis=t("% of portfolio"),
                        swr_label=t("Reference SWR")),
                        use_container_width=True)
    st.plotly_chart(charts.stacked_spending(ledger, [c.name for c in p.spend],
                    labels=[tcat(c.name) for c in p.spend],
                    title=t("Annual spending by category (nominal SGD)"),
                    xaxis=t("Age"), yaxis=t("SGD / yr")),
                    use_container_width=True)
    st.plotly_chart(charts.income_chart(ledger,
                    title=t("Annual income sources & withdrawals (nominal)"),
                    xaxis=t("Age"), yaxis=t("SGD / yr"),
                    names=[t("Employment savings"), t("CPF LIFE"), t("Net rental"),
                           t("HDB sale"), t("Portfolio withdrawal")]),
                    use_container_width=True)

    if p.dynamic.enabled:
        st.markdown("#### " + t("Dynamic spending (guardrails)"))
        flex_names = [tcat(c.name) for c in p.spend if c.flexible]
        essential_names = [tcat(c.name) for c in p.spend if not c.flexible]
        st.markdown(t("dynamic_explain").format(
            up=f"{p.dynamic.upper_wr*100:.1f}",
            lo=f"{p.dynamic.lower_wr*100:.1f}",
            cut=f"{p.dynamic.cut_step*100:.0f}",
            floor=f"{p.dynamic.min_factor*100:.0f}",
            flex=", ".join(flex_names),
            essential=", ".join(essential_names))
            if t("dynamic_explain") != "dynamic_explain" else
            f"""
When markets fall and your withdrawal rate climbs above **{p.dynamic.upper_wr*100:.1f}%**,
the model **cuts flexible spending by {p.dynamic.cut_step*100:.0f}%** (and keeps cutting
year after year while stressed, down to a floor of **{p.dynamic.min_factor*100:.0f}%** of
plan). When markets recover and the withdrawal rate drops below **{p.dynamic.lower_wr*100:.1f}%**,
flexible spending is restored back toward 100% of plan (never above).

- **Reduced in bad years (flexible):** {", ".join(flex_names)}
- **Never cut (essential):** {", ".join(essential_names)}

The chart below shows the flexible-budget level on the representative path (100% = full plan).
            """)
        st.plotly_chart(charts.guardrail_chart(ledger,
                        title=t("Dynamic spending: flexible-budget level over time"),
                        xaxis=t("Age"), yaxis=t("Flexible spend vs. plan (%)"),
                        line_name=t("Flexible spend level")),
                        use_container_width=True)

# ---------------------------------------------------------------- Sensitivity
with tabs[4]:
    st.subheader(t("Market scenarios"))
    with st.spinner(t("Running scenarios...")):
        sc = scenario_table(p)
    scd = sc.copy()
    for c in ["expected_return", "volatility", "inflation", "success_prob"]:
        scd[c] = (scd[c] * 100).round(1)
    for c in ["ending_real_median", "ending_real_p10", "ending_real_p90"]:
        scd[c] = scd[c].round(0)
    st.dataframe(scd, use_container_width=True, hide_index=True)

    st.subheader(t("Stress tests & sensitivity"))
    with st.spinner(t("Running stress tests...")):
        stress = stress_tests(p)
    sd = stress.copy()
    sd["success_prob"] = (sd["success_prob"] * 100).round(1)
    sd["ending_real_median"] = sd["ending_real_median"].round(0)
    st.dataframe(sd, use_container_width=True, hide_index=True)

    st.subheader(t("HDB strategy: keep vs. sell"))
    with st.spinner(t("Comparing HDB scenarios...")):
        hdb = hdb_scenarios(p)
    hd = hdb.copy()
    hd["success_prob"] = (hd["success_prob"] * 100).round(1)
    for c in ["ending_real_median", "ending_real_p10", "net_worth_real_end"]:
        hd[c] = hd[c].round(0)
    st.dataframe(hd, use_container_width=True, hide_index=True)
    st.caption(t("Selling the HDB converts an appreciating, income-producing asset into "
               "liquid capital. It raises spendable liquidity but usually lowers total "
               "net worth (you lose rent + future appreciation) and, for this couple who "
               "live abroad cheaply, is rarely needed for sustainability."))

# ---------------------------------------------------------------- Readiness
with tabs[5]:
    st.subheader(t("Retirement readiness by age"))
    with st.spinner(t("Sweeping retirement ages 36–50...")):
        sweep = retirement_readiness_sweep(p)
    st.plotly_chart(charts.success_bar(sweep,
                    title=t("Probability of success by retirement age"),
                    xaxis=t("Retirement age"), yaxis=t("Success probability (%)")),
                    use_container_width=True)
    swd = sweep.copy()
    swd["success_prob"] = (swd["success_prob"] * 100).round(1)
    for c in ["required_investments_at_retire", "ending_real_median",
              "ending_real_p10", "ending_real_p90", "required_cpf", "required_emergency_fund"]:
        swd[c] = swd[c].round(0)
    st.dataframe(swd, use_container_width=True, hide_index=True)

    earliest = recommend_earliest_age(sweep, 1 - p.objective.max_ruin_probability)
    target_pct = (1 - p.objective.max_ruin_probability) * 100
    if earliest:
        _e_ok = t("earliest_ok")
        if _e_ok == "earliest_ok":
            _e_ok = ("**Earliest financially sustainable retirement age at current spending: "
                     "{age}** (first age meeting your {target:.0f}% success target).")
        st.success(_e_ok.format(age=earliest, target=target_pct))
    else:
        _e_none = t("earliest_none")
        if _e_none == "earliest_none":
            _e_none = ("No tested retirement age (36–50) meets your success target at the current "
                       "spending level. Reduce spending (see Die-With-Zero tab) or increase "
                       "savings/returns. Note: 'required investments' shows the median portfolio "
                       "you'd hold entering each age.")
        st.warning(_e_none)

# ---------------------------------------------------------------- Die With Zero
with tabs[6]:
    st.subheader(t("Die-With-Zero optimisation"))
    st.caption(t("Finds how much you can spend on flexible categories (travel, housing "
               "abroad, daily living, discretionary) while respecting your ruin tolerance "
               "and end-of-life cushion."))
    with st.spinner(t("Optimising spending...")):
        opt = die_with_zero_optimize(p)

    o1, o2, o3 = st.columns(3)
    o1.metric(t("Recommended flexible-spend scale"), f"{opt['scale']*100:.0f}%",
              help=t("Multiplier applied to your flexible spending categories vs. the sidebar baseline."))
    o2.metric(t("Success at recommended plan"), f"{opt['success_prob']*100:.1f}%")
    o3.metric(t("Median ending (safe plan)"), sgd(opt["ending_real_median"], True))

    st.markdown("#### " + t("Recommended annual spending (today's SGD)"))
    st.table(pd.DataFrame({
        t("Metric"): [t("Annual spend BEFORE CPF LIFE"), t("Annual spend AFTER CPF LIFE"),
                   t("Max travel budget"), t("Max discretionary spend"),
                   t("Unlucky (p10) ending assets"), t("Lucky (p90) ending assets")],
        t("Value"): [sgd(opt["annual_spend_before_cpf_today"]),
                   sgd(opt["annual_spend_after_cpf_today"]),
                   sgd(opt["max_travel_budget_today"]),
                   sgd(opt["max_discretionary_today"]),
                   sgd(opt["ending_real_p10"]), sgd(opt["ending_real_p90"])],
    }))

    st.markdown("#### " + t("Safety-first vs. aggressive (true Die-With-Zero) trade-off"))
    st.table(pd.DataFrame({
        t("Plan"): [t("Safety-first (p10 cushion protected)"), t("Aggressive (median → target band)")],
        t("Flexible-spend scale"): [f"{opt['scale']*100:.0f}%", f"{opt['aggressive_scale']*100:.0f}%"],
        t("Spend before CPF LIFE (today's $)"): [sgd(opt["annual_spend_before_cpf_today"]),
                                              sgd(opt["aggressive_spend_before_cpf_today"])],
        t("Success prob"): [f"{opt['success_prob']*100:.0f}%", f"{opt['aggressive_success_prob']*100:.0f}%"],
        t("Median ending (today's $)"): [sgd(opt["ending_real_median"]),
                                      sgd(opt["aggressive_ending_real_median"])],
    }))

    st.markdown("#### " + t("Best withdrawal strategy by age"))
    _strategy = t("dwz_strategy_md")
    if _strategy == "dwz_strategy_md":
        _strategy = """
- **Working years (to {r_age}):** live off employment income; keep saving; do **not**
  touch investments. CPF accrues automatically and is locked.
- **Early retirement ({r_age}–{payout_age}):** this is the highest-withdrawal
  phase — no CPF LIFE yet. Fund living + heavy travel from the **portfolio + net rental**.
  Front-load experiences here (the "go-go" years) but keep the first-few-years
  withdrawal disciplined to survive sequence-of-returns risk.
- **CPF LIFE onward ({payout_age}+):** a lifelong income floor kicks in
  (≈ {monthly}/mo today) plus rental — together they cover a
  large share of the (now lower, "slow-go") spending, so portfolio withdrawals drop.
- **Late life (80+):** travel naturally tapers; healthcare rises. Draw down remaining
  assets deliberately toward the target cushion rather than preserving them.
        """
    st.markdown(_strategy.format(
        r_age=r_age, payout_age=p.cpf.payout_age,
        monthly=sgd(p.cpf.monthly_payout(p.household.household_size))))
    st.info(t("dwz_guardrail") if t("dwz_guardrail") != "dwz_guardrail" else (
            "Recommendation strategy: use a **guardrail** approach — spend at the "
            "recommended level, but if the portfolio falls materially behind the median "
            "path in the first ~10 retirement years, trim flexible/travel spend by "
            "10–15% for a couple of years. This dynamic rule is worth more than any "
            "single fixed withdrawal rate."))

st.sidebar.markdown("---")
st.sidebar.caption(t("Model is illustrative, not financial advice. Validate CPF LIFE, "
                   "IRAS rental tax and HDB rules against official sources."))
