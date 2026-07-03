"""
ui_controls.py
==============
Builds the Streamlit sidebar from the Params dataclasses so that EVERY assumption
is editable. Returns a fully-populated Params object.

The sidebar is organised into two groups so you can lock down the shared modelling
assumptions once and then iterate on the person-specific numbers:

  PERSONAL parameters  -> household, ages, balances, salary/CPF savings, HDB, spending
  SYSTEM parameters    -> market/returns/inflation, CPF policy rates, tax, guardrail
                          rules, Die-With-Zero objective, simulation controls
"""
from __future__ import annotations

import re

import streamlit as st

from parameters import (
    Params,
    default_spend_categories, SpendCategory, estimate_cpf_life_monthly,
    RETIREMENT_SUMS_2026, cpf_contribution_from_salary, project_cpf_ra_at_55,
    INSURANCE_TIERS,
)
from i18n import t, tcat, LANGUAGES, set_lang, get_lang


def _pct(label, value, key, help=None, step=0.25, minv=-5.0, maxv=30.0):
    return st.number_input(
        t(label), value=float(value * 100), step=step, min_value=minv, max_value=maxv,
        key=key, help=t(help) if help else None, format="%.2f"
    ) / 100.0


def build_params() -> Params:
    # Language selector must run FIRST so every subsequent label is translated.
    names = list(LANGUAGES.keys())
    codes = list(LANGUAGES.values())
    cur = get_lang()
    idx = codes.index(cur) if cur in codes else 0
    choice = st.sidebar.radio(t("Language"), names, index=idx, horizontal=True)
    set_lang(LANGUAGES[choice])

    st.sidebar.title(t("Assumptions"))
    st.sidebar.caption(t("Every number here is editable. Nothing is hidden."))

    if st.sidebar.button(t("↺ Reset all inputs to defaults"), use_container_width=True,
                         help=t("Clears every saved input and restores the model defaults. "
                                "Use this if numbers look stale after an update.")):
        # Preserve the language selection; wipe every other stored widget value so
        # each control falls back to its dataclass-backed default on rerun.
        keep = {k: v for k, v in st.session_state.items() if k == "lang"}
        st.session_state.clear()
        st.session_state.update(keep)
        st.rerun()

    p = Params()

    # =====================================================================
    # SYSTEM PARAMETERS  (set once; shared modelling / policy assumptions)
    # =====================================================================
    st.sidebar.header(t("⚙️ System parameters"))
    st.sidebar.caption(t("Shared market, policy and simulation assumptions. Set these "
                         "once — they don't depend on the specific person."))

    with st.sidebar.expander(t("Investment & market")):
        p.market.stochastic = st.checkbox(t("Monte Carlo (random returns)"), p.market.stochastic)
        p.market.expected_return = _pct("Expected return /yr", p.market.expected_return, "ret")
        p.market.volatility = _pct("Volatility /yr", p.market.volatility, "vol", minv=0.0)
        p.market.inflation = _pct("General inflation /yr", p.market.inflation, "infl")
        p.market.inflation_vol = _pct("Inflation volatility", p.market.inflation_vol, "iv", minv=0.0)
        p.market.safe_withdrawal_rate = _pct("Reference SWR", p.market.safe_withdrawal_rate, "swr", minv=0.0)

    with st.sidebar.expander(t("CPF policy rates")):
        p.cpf.interest_rate = _pct("CPF blended interest /yr", p.cpf.interest_rate, "cpf_i", minv=0.0)
        p.cpf.contribution_growth = _pct("Contribution growth /yr", p.cpf.contribution_growth, "cpf_cg")
        p.cpf.payout_age = st.slider(t("CPF LIFE start age"), 60, 75, p.cpf.payout_age)
        p.cpf.payout_escalation = _pct("Payout escalation /yr", p.cpf.payout_escalation, "cpf_esc", minv=0.0)
        p.cpf.inflate_payout_to_start = st.checkbox(
            t("Inflate payout to start age"), p.cpf.inflate_payout_to_start,
            help=t("If on, today's payout figure is grown by inflation until the start age."))

    with st.sidebar.expander(t("Tax")):
        p.tax.effective_rate_on_net_rent = _pct("Effective tax on net rent", p.tax.effective_rate_on_net_rent, "trent", minv=0.0)
        p.tax.effective_rate_other_income = _pct("Effective tax on other income", p.tax.effective_rate_other_income, "toth", minv=0.0)

    with st.sidebar.expander(t("Dynamic spending (guardrails)")):
        p.dynamic.enabled = st.checkbox(
            t("Enable dynamic spending guardrails"), p.dynamic.enabled,
            help=t("Models a realistic retiree who trims flexible spending in bad "
                   "markets and restores it when markets recover — instead of rigidly "
                   "spending the same amount every year."))
        flex_names = [tcat(c.name) for c in p.spend if c.flexible]
        st.caption(t("Adjusted in bad markets (flexible): ") + ", ".join(flex_names))
        essential_names = [tcat(c.name) for c in p.spend if not c.flexible]
        st.caption(t("Never cut (essential): ") + ", ".join(essential_names))
        p.dynamic.upper_wr = _pct("Cut spending when withdrawal rate exceeds",
                                  p.dynamic.upper_wr, "dyn_up", minv=1.0, maxv=15.0)
        p.dynamic.lower_wr = _pct("Restore spending when withdrawal rate below",
                                  p.dynamic.lower_wr, "dyn_lo", minv=0.0, maxv=10.0)
        p.dynamic.cut_step = _pct("Cut size per trigger", p.dynamic.cut_step, "dyn_cut", minv=1.0, maxv=50.0)
        p.dynamic.min_factor = _pct("Floor: min flexible spending", p.dynamic.min_factor, "dyn_min", minv=10.0, maxv=100.0)
        st.caption(t("Floor {p}% means flexible spending is never cut below that "
                     "share of your planned amount.").format(
            p=f"{p.dynamic.min_factor*100:.0f}"))

    with st.sidebar.expander(t("Die-With-Zero objective")):
        p.objective.max_ruin_probability = _pct("Max acceptable ruin prob", p.objective.max_ruin_probability, "ruin", minv=0.0, maxv=50.0)
        p.objective.target_ending_real_low = st.number_input(
            t("Target ending assets LOW (today's SGD)"), 0, 3_000_000, int(p.objective.target_ending_real_low), step=25_000)
        p.objective.target_ending_real_high = st.number_input(
            t("Target ending assets HIGH (today's SGD)"), 0, 5_000_000, int(p.objective.target_ending_real_high), step=25_000)
        p.objective.emergency_fund_today = st.number_input(
            t("Emergency fund held aside (today's SGD)"), 0, 500_000, int(p.objective.emergency_fund_today), step=10_000)

    with st.sidebar.expander(t("Simulation controls")):
        p.sim.n_paths = st.select_slider(t("Monte Carlo paths"), [500, 1000, 2000, 4000, 8000], p.sim.n_paths)
        p.sim.seed = st.number_input(t("Random seed"), 0, 99999, p.sim.seed)
        p.sim.return_inflation_corr = st.slider(t("Return/inflation correlation"), -0.9, 0.9, p.sim.return_inflation_corr, 0.1)

    # =====================================================================
    # PERSONAL PARAMETERS  (adjust per person / household)
    # =====================================================================
    st.sidebar.markdown("---")
    st.sidebar.header(t("👤 Personal parameters"))
    st.sidebar.caption(t("Person- and household-specific numbers. These are what you "
                         "change to compare people or scenarios."))

    with st.sidebar.expander(t("Household & timeline"), expanded=True):
        p.household.household_size = st.radio(
            t("Household size"), [1, 2],
            index=[1, 2].index(p.household.household_size), horizontal=True,
            format_func=lambda n: (t("1 person") if n == 1 else t("2 people (couple)")),
            help=t("Per-person costs (living, healthcare, insurance, travel) scale "
                   "with this; shared costs (housing abroad, the HDB flat) do not."))
        p.household.current_age = st.number_input(t("Current age (both spouses)"), 25, 60, p.household.current_age)
        p.household.retirement_age = st.slider(t("Retirement age"), 36, 60, p.household.retirement_age)
        p.household.end_age = st.slider(t("Plan until age"), 90, 110, p.household.end_age)
        p.household.husband_age = p.household.current_age
        p.household.wife_age = p.household.current_age

    with st.sidebar.expander(t("Opening balances & savings")):
        p.balances.investments_start = st.number_input(
            t("Cash + investments (SGD)"), 0, 20_000_000, int(p.balances.investments_start), step=50_000)
        p.balances.cpf_start = st.number_input(
            t("CPF total, both spouses (SGD)"), 0, 5_000_000, int(p.balances.cpf_start), step=25_000)
        p.balances.annual_savings = st.number_input(
            t("Annual savings while working (SGD)"), 0, 500_000, int(p.balances.annual_savings), step=5_000)
        p.balances.savings_growth = _pct("Savings growth /yr", p.balances.savings_growth, "sav_g")

    # HDB runs BEFORE CPF so the salary-based CPF calc can use the mortgage inputs.
    with st.sidebar.expander(t("HDB property")):
        p.hdb.value_start = st.number_input(t("Current flat value (SGD)"), 0, 3_000_000, int(p.hdb.value_start), step=25_000)
        p.hdb.appreciation = _pct("Appreciation /yr", p.hdb.appreciation, "hdb_app")
        p.hdb.mortgage_balance_start = st.number_input(t("Mortgage balance (SGD)"), 0, 2_000_000, int(p.hdb.mortgage_balance_start), step=10_000)
        p.hdb.mortgage_rate = _pct("Mortgage rate /yr", p.hdb.mortgage_rate, "mrate", minv=0.0)
        p.hdb.mortgage_years_remaining = st.slider(t("Mortgage years left"), 0, 30, p.hdb.mortgage_years_remaining)
        p.hdb.monthly_rent_today = st.number_input(t("Monthly rent today (SGD)"), 0, 20_000, int(p.hdb.monthly_rent_today), step=100)
        p.hdb.rent_inflation = _pct("Rent inflation /yr", p.hdb.rent_inflation, "rinf")
        p.hdb.vacancy_rate = _pct("Vacancy rate", p.hdb.vacancy_rate, "vac", minv=0.0)
        p.hdb.maintenance_pct_of_rent = _pct("Maintenance (% of rent)", p.hdb.maintenance_pct_of_rent, "maint", minv=0.0)
        p.hdb.fixed_annual_costs_today = st.number_input(t("Fixed annual costs (SGD)"), 0, 20_000, int(p.hdb.fixed_annual_costs_today), step=100)
        p.hdb.property_tax_pct_of_rent = _pct("Property tax (% of rent)", p.hdb.property_tax_pct_of_rent, "ptax", minv=0.0)
        p.hdb.rent_only_after_retirement = st.checkbox(t("Rent only after retirement"), p.hdb.rent_only_after_retirement)
        colA, colB = st.columns(2)
        p.hdb.sell = colA.checkbox(t("Sell HDB?"), p.hdb.sell)
        p.hdb.sell_age = colB.slider(t("Sell age"), 60, 100, p.hdb.sell_age)
        p.hdb.selling_cost_pct = _pct("Selling cost %", p.hdb.selling_cost_pct, "sell_c", minv=0.0)

    with st.sidebar.expander(t("CPF (salary & savings)")):
        st.caption(t("All CPF inputs are PER PERSON. The model multiplies by household size."))
        n = p.household.household_size

        mode = st.radio(
            t("CPF calculation mode"),
            [t("From salary (auto)"), t("Manual")],
            index=0, horizontal=True,
            help=t("'From salary' computes CPF contributions AND the CPF LIFE payout "
                   "automatically from each person's salary using official 2026 rules."))

        if mode == t("From salary (auto)"):
            salary = st.number_input(
                t("Monthly salary, per person (SGD)"), 0, 60_000, 7_000, step=500,
                help=t("Gross monthly salary. CPF is charged at 37% up to the S$8,000 "
                       "monthly Ordinary Wage ceiling (2026)."))
            bonus_months = st.number_input(
                t("Annual bonus (months of salary)"), 0.0, 12.0, 2.0, step=0.5)
            topup = st.number_input(
                t("Voluntary CPF top-up /yr, per person (SGD)"), 0, 40_000, 8_000, step=1_000,
                help=t("Extra voluntary contribution. Total CPF (mandatory + voluntary) "
                       "is capped at the S$37,740 CPF Annual Limit (2026)."))
            gross_contrib = cpf_contribution_from_salary(salary, bonus_months, topup)
            oa_for_mortgage = st.checkbox(
                t("Pay HDB mortgage from CPF (OA)"), True,
                help=t("If on, the annual mortgage payment (per person share) is deducted "
                       "from CPF inflow, since HDB loans are typically serviced via OA."))
            net_contrib = gross_contrib
            if oa_for_mortgage:
                bal, rate, yrs = (p.hdb.mortgage_balance_start, p.hdb.mortgage_rate,
                                  p.hdb.mortgage_years_remaining)
                if bal > 0 and yrs > 0:
                    ann_pay = (bal / yrs if rate <= 0 else
                               bal * rate / (1.0 - (1.0 + rate) ** (-yrs)))
                    net_contrib = max(gross_contrib - ann_pay / max(n, 1), 0.0)
            p.cpf.annual_contribution_per_person = net_contrib
            st.caption(t("→ net CPF inflow: {v}/yr per person").format(
                v=f"S${net_contrib:,.0f}"))

            cpf_now_pp = p.balances.cpf_start / max(n, 1)
            ra55 = project_cpf_ra_at_55(
                cpf_now_pp, net_contrib, p.household.current_age,
                p.cpf.interest_rate, p.cpf.contribution_growth)
            pay = estimate_cpf_life_monthly(ra55, min(max(p.cpf.payout_age, 65), 70))
            p.cpf.monthly_payout_per_person = float(round(pay))
            st.caption(t("→ projected RA at 55: {ra} → CPF LIFE {pay}/mo per person").format(
                ra=f"S${ra55:,.0f}", pay=f"S${pay:,.0f}"))
        else:
            p.cpf.annual_contribution_per_person = st.number_input(
                t("Net CPF contribution /yr, per person (SGD)"), 0, 100_000, int(p.cpf.annual_contribution_per_person), step=1_000,
                help=t("2026: max mandatory CPF is ~S$37,740 per person (37% up to the "
                       "S$102k annual salary ceiling), less any CPF (OA) used for the mortgage."))
            use_est = st.checkbox(
                t("Estimate CPF LIFE payout from Retirement Account"), value=False,
                help=t("Uses the official 2026 CPF LIFE Standard-Plan table to convert a "
                       "person's Retirement Account balance at 55 into a monthly payout."))
            if use_est:
                sum_names = list(RETIREMENT_SUMS_2026.keys())
                choice = st.selectbox(
                    t("RA at 55, per person"), sum_names + [t("Custom amount")], index=1)
                if choice == t("Custom amount"):
                    ra = st.number_input(t("RA at 55 (SGD)"), 0, 1_000_000, 220_400, step=10_000)
                else:
                    ra = RETIREMENT_SUMS_2026[choice]
                pay = estimate_cpf_life_monthly(ra, min(max(p.cpf.payout_age, 65), 70))
                p.cpf.monthly_payout_per_person = float(round(pay))
                st.caption(t("→ est. {v}/mo per person").format(v=f"S${pay:,.0f}"))
            else:
                p.cpf.monthly_payout_per_person = st.number_input(
                    t("CPF LIFE monthly payout, per person (today's SGD)"),
                    0, 10_000, int(p.cpf.monthly_payout_per_person), step=100,
                    help=t("2026 CPF LIFE Standard, per person from 65: BRS ~S$950, "
                           "FRS ~S$1,780, ERS ~S$3,440. Default assumes ~FRS."))

        if n > 1:
            st.caption(t("→ combined: {c}/yr contribution, {m}/mo payout").format(
                c=f"S${p.cpf.annual_contribution(n):,.0f}",
                m=f"S${p.cpf.monthly_payout(n):,.0f}"))

    with st.sidebar.expander(t("Health insurance coverage")):
        st.caption(t("A Singapore Integrated Shield Plan only covers you for "
                     "EMERGENCIES while abroad. Living in CN/TH/JP, an international "
                     "or regional expat plan is what you can actually use."))
        tier_names = list(INSURANCE_TIERS.keys())
        default_idx = (tier_names.index(p.insurance.expat_tier)
                       if p.insurance.expat_tier in tier_names else 0)
        p.insurance.expat_tier = st.radio(
            t("Expat coverage tier"), tier_names, index=default_idx,
            format_func=lambda s: t(s),
            help=t("Regional Asia is the best fit for a CN/TH/JP lifestyle; "
                   "Worldwide also covers treatment back in Singapore/Japan; "
                   "Local Thai is cheapest but Thailand-only and age-limited."))
        p.insurance.keep_sg_base = st.checkbox(
            t("Also keep a cheap SG MediShield Life base (hybrid)"),
            p.insurance.keep_sg_base,
            help=t("Retains basic Singapore public-hospital coverage (MediSave-payable) "
                   "so you're covered if you return to Singapore for treatment."))

    with st.sidebar.expander(t("Spending categories (today's SGD/yr)")):
        st.caption(t("Edit base amount and inflation per category. Amounts tagged "
                     "'/person' scale with household size; 'shared' do not."))
        hh_size = p.household.household_size
        cats = default_spend_categories(p.insurance)
        new_cats = []
        for i, c in enumerate(cats):
            tag = t("/person") if c.per_person else t("shared")
            st.markdown(f"**{tcat(c.name)}**  \n`{tag}`")
            col1, col2 = st.columns(2)
            # Key by category identity (not positional index) so persisted widget
            # state follows the correct category when the list changes order/length.
            ckey = re.sub(r"[^a-z0-9]+", "_", c.name.lower()).strip("_")
            amt = col1.number_input(t("Amount"), 0, 500_000, int(c.annual_today),
                                    step=250, key=f"amt_{ckey}", label_visibility="collapsed")
            inf = col2.number_input(t("Infl %"), -5.0, 20.0, float(c.inflation * 100),
                                    step=0.25, key=f"inf_{ckey}", label_visibility="collapsed") / 100.0
            new_cats.append(SpendCategory(
                c.name, amt, inf, c.phase_multipliers, c.retired_only, c.working_only,
                c.per_person, c.flexible))
        p.spend = new_cats
        working_total = sum(c.effective_annual(hh_size) for c in new_cats if not c.retired_only)
        retired_total = sum(c.effective_annual(hh_size) for c in new_cats if not c.working_only)
        st.markdown("---")
        _totals_label = t("Totals (today's SGD/yr)")
        st.markdown(
            f"**{_totals_label}** ({hh_size}p)  \n"
            f"{t('While working:')} **S${working_total:,.0f}**  \n"
            f"{t('When retired:')} **S${retired_total:,.0f}**"
        )

    return p
