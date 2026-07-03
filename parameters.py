"""
parameters.py
=============
Every configurable assumption for the Singapore "Die With Zero" retirement model.

DESIGN PRINCIPLE: There are NO hidden assumptions. Every number that influences a
result lives here as a named, documented field with an explicit default. The
Streamlit UI binds directly to these dataclasses, so anything you see in the model
can be changed in the app.

All monetary values are in SGD. Unless a field name says "today" or "real", flows
are modelled in NOMINAL terms and grown by their own inflation series. Reporting
can convert back to today's purchasing power using the general inflation series.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Dict, List


# ---------------------------------------------------------------------------
# 1. Household / timeline
# ---------------------------------------------------------------------------
@dataclass
class Household:
    husband_age: int = 32
    wife_age: int = 32
    # We model on a single household timeline keyed to the (equal) current age.
    current_age: int = 32
    # Simulate until this age (life expectancy horizon).
    end_age: int = 100
    # Retirement age under test (the age at which employment income stops and
    # withdrawals may begin). Compared across many values elsewhere.
    retirement_age: int = 42
    # Number of people in the household (1 = single, 2 = couple). Per-person
    # spending categories scale with this; shared costs (housing, HDB) do not.
    household_size: int = 2


# ---------------------------------------------------------------------------
# 2. Opening balances & income
# ---------------------------------------------------------------------------
@dataclass
class Balances:
    # Liquid, investable assets (cash + investments) at current age.
    investments_start: float = 1_000_000.0
    # CPF total across both spouses (OA + SA + MA) at current age.
    cpf_start: float = 500_000.0
    # Combined take-home household income used to fund savings before retirement.
    # (Only 'annual_savings' actually feeds the model; income is context.)
    annual_savings: float = 100_000.0
    # Savings growth per year while still working (career progression), nominal.
    savings_growth: float = 0.02


# ---------------------------------------------------------------------------
# 3. Investment / market assumptions
# ---------------------------------------------------------------------------
@dataclass
class Market:
    # Expected NOMINAL annual return on the investment portfolio (geometric-ish
    # mean used as the drift of the random return process).
    expected_return: float = 0.06
    # Annual volatility (std dev) of portfolio returns. Drives sequence risk.
    volatility: float = 0.12
    # General price inflation (applied to spending categories that track "general").
    inflation: float = 0.025
    # Standard deviation of the annual inflation shock (0 => deterministic inflation).
    inflation_vol: float = 0.01
    # Safe withdrawal rate used only for the simple SWR reference line / guardrails.
    safe_withdrawal_rate: float = 0.035
    # If True, returns are drawn randomly each year (Monte Carlo). If False, the
    # expected_return is applied deterministically every year.
    stochastic: bool = True


# ---------------------------------------------------------------------------
# 4. CPF model
# ---------------------------------------------------------------------------
@dataclass
class CPF:
    """
    Simplified but transparent CPF model treated as a SEPARATE account that is
    locked until `payout_age`.

    Before retirement: annual net CPF contributions are added.
    Always: the balance earns a blended interest rate.
    At `payout_age`: CPF LIFE begins and pays a monthly annuity for life. We model
    payouts as coming OUT of investable cash flow needs (i.e. income), and we
    optionally deplete the CPF balance to fund them (annuity view) or keep the
    balance as a notional reserve.
    """
    # Blended annual interest on CPF balance (OA ~2.5%, SA/RA ~4%, extra interest).
    interest_rate: float = 0.04
    # Net annual CPF inflow PER PERSON while working (employer+employee less any
    # usage), nominal. Context (2026): max mandatory CPF is ~S$37,740 per person
    # (37% up to the S$102k annual salary ceiling), less any OA used for the mortgage.
    annual_contribution_per_person: float = 20_000.0
    # Growth of the contribution each working year (wage growth), nominal.
    contribution_growth: float = 0.02
    # Age at which CPF LIFE payouts start (deferring past 65 raises payouts ~7%/yr).
    payout_age: int = 65
    # Estimated monthly CPF LIFE payout PER PERSON at payout_age, in TODAY's dollars;
    # inflated to nominal at payout start. Context (2026, CPF LIFE Standard, from 65):
    #   Basic Retirement Sum  (S$110,200) -> ~S$950/mo
    #   Full Retirement Sum   (S$220,400) -> ~S$1,780/mo
    #   Enhanced Retirement Sum (S$440,800) -> ~S$3,440/mo
    # Default assumes each person ~ Full Retirement Sum.
    monthly_payout_per_person: float = 1_800.0
    # CPF LIFE Standard plan payouts are broadly level in nominal terms; set a
    # small escalation if modelling the Escalating plan.
    payout_escalation: float = 0.0
    # If True, the per-person payout is inflated from now to payout_age using
    # general inflation. If False, it is treated as already nominal at payout_age.
    inflate_payout_to_start: bool = True

    def annual_contribution(self, household_size: int = 2) -> float:
        """Total household net CPF inflow per year (per-person x size)."""
        return self.annual_contribution_per_person * household_size

    def monthly_payout(self, household_size: int = 2) -> float:
        """Total household CPF LIFE monthly payout (per-person x size), today's SGD."""
        return self.monthly_payout_per_person * household_size


# ---------------------------------------------------------------------------
# 5. HDB / property model
# ---------------------------------------------------------------------------
@dataclass
class HDB:
    """
    5-room HDB in Keat Hong. Kept and rented out after retirement.
    Sale is optional (Scenario B/C) at a configurable age.
    """
    # Current market value of the flat.
    value_start: float = 650_000.0
    # Long-run nominal appreciation of the flat value.
    appreciation: float = 0.02
    # --- Mortgage ---
    mortgage_balance_start: float = 400_000.0
    mortgage_rate: float = 0.026          # HDB/bank blended rate
    mortgage_years_remaining: int = 20    # years left on the loan from current age
    # --- Rental (only counts once retired & the couple lives abroad) ---
    # Gross monthly rent achievable today for the whole flat.
    monthly_rent_today: float = 3_600.0
    rent_inflation: float = 0.02
    # Fraction of the year the unit sits empty (no rent).
    vacancy_rate: float = 0.06
    # Annual maintenance + agent + minor repairs as a fraction of annual gross rent.
    maintenance_pct_of_rent: float = 0.12
    # Fixed annual costs: conservancy/town-council + insurance (today's dollars).
    fixed_annual_costs_today: float = 1_800.0
    # Property tax: IRAS taxes rented HDB on Annual Value at progressive rates.
    # We approximate as a flat % of annual gross rent (configurable).
    property_tax_pct_of_rent: float = 0.10
    # Rental income is only realised once the couple has retired and moved abroad.
    rent_only_after_retirement: bool = True
    # --- Sale option ---
    sell: bool = False           # if True, sell at sell_age
    sell_age: int = 70
    # Selling costs (agent, legal) as fraction of sale price.
    selling_cost_pct: float = 0.02


# ---------------------------------------------------------------------------
# 6. Spending model (multi-category, independent inflation, life phases)
# ---------------------------------------------------------------------------
@dataclass
class SpendCategory:
    """One spending line item, in TODAY's dollars, with its own inflation."""
    name: str
    annual_today: float          # base annual amount in today's SGD
    inflation: float             # this category's own inflation rate
    # Phase multipliers let spending change with life stage. Ages are the LOWER
    # bound of each phase. Example go-go / slow-go / no-go travel curve.
    # Dict of {start_age: multiplier}. The applicable multiplier is the one whose
    # start_age is the greatest value <= current age.
    phase_multipliers: Dict[int, float] = field(default_factory=lambda: {0: 1.0})
    # If True this category only applies AFTER retirement (e.g. lots of travel).
    retired_only: bool = False
    # If True this category only applies BEFORE retirement (e.g. commuting).
    working_only: bool = False
    # If True, `annual_today` is a PER-PERSON amount and the household total scales
    # with household_size. If False, it is a SHARED/household amount that does NOT
    # change with the number of people (e.g. housing/lodging, one rented flat).
    per_person: bool = False
    # If True, this category is DISCRETIONARY and can be trimmed by the dynamic
    # spending guardrail in bad markets. Essentials (healthcare, insurance, housing)
    # should be False so they are never cut.
    flexible: bool = False

    def multiplier_at(self, age: int) -> float:
        applicable = [a for a in self.phase_multipliers if a <= age]
        if not applicable:
            return 1.0
        return self.phase_multipliers[max(applicable)]

    def effective_annual(self, household_size: int = 2) -> float:
        """Base today's amount adjusted for household size (per-person scales)."""
        if self.per_person:
            return self.annual_today * household_size
        return self.annual_today


# ---------------------------------------------------------------------------
# Health insurance coverage model
# ---------------------------------------------------------------------------
# IMPORTANT: A Singapore Integrated Shield Plan (IP) requires treatment IN
# Singapore; overseas is EMERGENCY-only and capped at SG private-hospital rates.
# For a couple living abroad (China / Thailand / Japan) the practical choice is
# an INTERNATIONAL / REGIONAL expat plan you can actually use where you live.
#
# We model coverage as a "hybrid": optionally keep a cheap Singapore MediShield
# Life-only base (fully MediSave-payable back home) PLUS a chosen expat tier.
#
# Each tier is (base_annual_per_person_today, phase_multipliers). Curves are
# calibrated to 2026 expat/regional insurer quotes (converted to SGD ~1.35 FX):
#   Local Thai (Thailand-only, age-limited): cheapest, thin coverage.
#   Regional Asia (CN/TH/JP portable): the sweet spot for this lifestyle.
#   Worldwide incl. Singapore: priciest; lets you fly to SG/Japan for major care.
INSURANCE_TIERS: Dict[str, Dict] = {
    "Regional Asia (CN/TH/JP portable)": dict(
        base=2_700,
        phase={0: 1.0, 60: 1.5, 65: 1.8, 71: 2.6, 76: 3.4, 81: 4.1},
    ),
    "Local Thai (Thailand-only)": dict(
        base=1_500,
        phase={0: 1.0, 60: 1.5, 65: 2.2, 71: 3.3, 76: 4.5, 81: 5.5},
    ),
    "Worldwide (incl. Singapore)": dict(
        base=4_200,
        phase={0: 1.0, 60: 1.5, 65: 1.9, 71: 2.7, 76: 3.6, 81: 4.4},
    ),
}
DEFAULT_INSURANCE_TIER = "Regional Asia (CN/TH/JP portable)"

# Singapore MediShield Life-only base premium (per person, today's SGD). Fully
# MediSave-payable while it lasts; rises with age. Kept as a cheap safety net so
# you retain some Singapore coverage if you return for treatment.
_SG_BASE_PREMIUM = 600
_SG_BASE_PHASE = {0: 1.0, 65: 2.0, 80: 3.5, 90: 4.5}


@dataclass
class Insurance:
    """Which health-insurance coverage the household buys (see INSURANCE_TIERS)."""
    expat_tier: str = DEFAULT_INSURANCE_TIER
    # Also keep a cheap Singapore MediShield Life-only base (hybrid coverage)?
    keep_sg_base: bool = True


def _insurance_categories(ins: "Insurance") -> List[SpendCategory]:
    """Build the health-insurance spend category/categories from the config."""
    tier = INSURANCE_TIERS.get(ins.expat_tier, INSURANCE_TIERS[DEFAULT_INSURANCE_TIER])
    cats = [
        SpendCategory(
            f"Health insurance — {ins.expat_tier}",
            annual_today=tier["base"], inflation=0.03,
            phase_multipliers=dict(tier["phase"]), per_person=True,
        )
    ]
    if ins.keep_sg_base:
        cats.append(
            SpendCategory(
                "Health insurance — SG MediShield Life base",
                annual_today=_SG_BASE_PREMIUM, inflation=0.03,
                phase_multipliers=dict(_SG_BASE_PHASE), per_person=True,
            )
        )
    return cats


def default_spend_categories(insurance: "Insurance" | None = None) -> List[SpendCategory]:
    """
    A transparent baseline for a Singapore couple with a geographic-arbitrage
    retirement (6mo China, 4mo Chiang Mai, 2mo Japan/developed). All figures are
    TODAY's SGD per YEAR for the couple and are fully editable in the UI.

    Travel/living costs reflect a comfortable-but-not-lavish lifestyle in lower
    cost-of-living countries. The go-go/slow-go/no-go curve reduces discretionary
    travel as the couple ages.

    `insurance` selects the health-insurance coverage tier (see INSURANCE_TIERS);
    when omitted the default hybrid (Regional Asia + SG base) is used.
    """
    if insurance is None:
        insurance = Insurance()
    # Go-go (retire..64): full energy. Slow-go (65..79): less. No-go (80+): minimal.
    travel_curve = {0: 1.0, 65: 0.75, 80: 0.35}
    daily_curve = {0: 1.0, 80: 0.9}
    # NOTE ON CALIBRATION: this couple pursues geographic arbitrage — ~6 months in
    # China, ~4 in Chiang Mai, ~2 in Japan. Cost of living in China/Thailand is a
    # fraction of Singapore's, so a *comfortable* lifestyle there is far cheaper
    # than staying in SG. The defaults below target a realistic all-in couple spend
    # of roughly SGD 60-75k/yr in the go-go years (today's dollars), which is
    # generous for CN/TH living. Every number is editable in the UI.
    return [
        SpendCategory(
            "Daily living (food, local transport, utilities)",
            annual_today=9_000, inflation=0.025, phase_multipliers=daily_curve,
            per_person=True,
        ),
        SpendCategory(
            "Housing abroad (rent/lodging in CN/TH/JP)",
            annual_today=15_000, inflation=0.03, retired_only=True,
        ),
        SpendCategory(
            "Healthcare (out-of-pocket, routine)",
            # Routine care/meds/dental NOT covered by hospitalisation insurance,
            # incurred wherever you live (CN/TH/JP). ~S$1,800 base per person, mild
            # rise with age (major/hospital costs sit in the insurance line below).
            annual_today=1_800, inflation=0.03,
            phase_multipliers={0: 1.0, 65: 1.2, 80: 1.5}, per_person=True,
        ),
        *_insurance_categories(insurance),
        SpendCategory(
            "International travel (base: CN/TH flights & trips)",
            annual_today=5_000, inflation=0.03, phase_multipliers=travel_curve,
            retired_only=True, per_person=True, flexible=True,
        ),
        SpendCategory(
            "Japan / developed-country stay (2 months)",
            annual_today=6_000, inflation=0.03, phase_multipliers=travel_curve,
            retired_only=True, per_person=True, flexible=True,
        ),
        SpendCategory(
            "Electronics replacement (amortised)",
            annual_today=1_250, inflation=0.01, per_person=True, flexible=True,
        ),
        SpendCategory(
            "Major purchases / lumpy (amortised)",
            annual_today=4_000, inflation=0.025, flexible=True,
        ),
        SpendCategory(
            "Emergency buffer (amortised annual)",
            annual_today=3_000, inflation=0.025,
        ),
        SpendCategory(
            "Pre-retirement lifestyle top-up (SG cost of living)",
            annual_today=10_000, inflation=0.025, working_only=True, per_person=True,
        ),
    ]


# ---------------------------------------------------------------------------
# 7. Tax (Singapore is light for retirees; kept explicit & configurable)
# ---------------------------------------------------------------------------
@dataclass
class Tax:
    """
    Singapore has no capital gains tax and no tax on CPF LIFE payouts. Rental
    income IS taxable as income. We model a simple effective rate on NET rental
    income (after deductible expenses) as a stand-in for the progressive PIT.
    Investment withdrawals are NOT taxed (return of capital + untaxed gains).
    """
    effective_rate_on_net_rent: float = 0.07
    # Effective tax on any other income (kept 0 by default for retirees).
    effective_rate_other_income: float = 0.0


# ---------------------------------------------------------------------------
# 8. Die-With-Zero targets & simulation controls
# ---------------------------------------------------------------------------
@dataclass
class Objective:
    # Probability-of-ruin tolerance: we want < this chance of running out.
    max_ruin_probability: float = 0.05
    # Target ending investable assets at end_age, in TODAY's dollars (Die-With-Zero
    # aims for a small legacy/buffer, not maximised wealth).
    target_ending_real_low: float = 200_000.0
    target_ending_real_high: float = 500_000.0
    # Emergency fund to hold OUTSIDE the invested portfolio (today's dollars).
    emergency_fund_today: float = 60_000.0


@dataclass
class SimControl:
    n_paths: int = 2_000          # Monte Carlo paths
    seed: int = 42
    # Correlation between annual equity return and inflation shock (usually mild
    # negative: high inflation tends to hurt real returns).
    return_inflation_corr: float = -0.2


# ---------------------------------------------------------------------------
# Dynamic spending (guardrails)
# ---------------------------------------------------------------------------
@dataclass
class DynamicSpending:
    """
    Guardrail rule (Guyton-Klinger style) that adjusts DISCRETIONARY spending in
    retirement based on how the portfolio is doing, measured by the current
    withdrawal rate (withdrawal / portfolio).

    Intuition: real retirees don't rigidly spend the same inflation-adjusted amount
    through a market crash — they cut back on flexible things (travel, big-ticket
    purchases) and restore them when markets recover. Modelling this removes the
    artificial pessimism of a fixed-withdrawal simulation.

    Only categories flagged `flexible=True` are adjusted. Essentials (healthcare,
    insurance, housing abroad) are NEVER cut.
    """
    enabled: bool = True
    # If the withdrawal rate exceeds this ceiling, the portfolio is under stress ->
    # cut flexible spending. (e.g. 5.5% of the portfolio in one year is too hot.)
    upper_wr: float = 0.055
    # If the withdrawal rate falls below this floor AND the portfolio is ahead, allow
    # flexible spending to recover back toward baseline (never a permanent splurge).
    lower_wr: float = 0.030
    # Fractional cut applied to flexible spending when above the upper guardrail.
    cut_step: float = 0.10
    # Fractional raise (recovery) applied when comfortably below the lower guardrail.
    raise_step: float = 0.10
    # Bounds on the cumulative flexible-spending multiplier (0.5 = never cut flex
    # spending below 50% of baseline; 1.0 = the recovery ceiling — by default we do
    # NOT splurge above the baseline plan, so guardrails only ever protect, never
    # add ruin risk. Raise max_factor above 1.0 if you want upside splurging.)
    min_factor: float = 0.50
    max_factor: float = 1.00


# ---------------------------------------------------------------------------
# Master params container
# ---------------------------------------------------------------------------
@dataclass
class Params:
    household: Household = field(default_factory=Household)
    balances: Balances = field(default_factory=Balances)
    market: Market = field(default_factory=Market)
    cpf: CPF = field(default_factory=CPF)
    hdb: HDB = field(default_factory=HDB)
    tax: Tax = field(default_factory=Tax)
    objective: Objective = field(default_factory=Objective)
    sim: SimControl = field(default_factory=SimControl)
    dynamic: DynamicSpending = field(default_factory=DynamicSpending)
    insurance: Insurance = field(default_factory=Insurance)
    spend: List[SpendCategory] = field(default_factory=default_spend_categories)

    def to_dict(self) -> dict:
        d = asdict(self)
        return d


# Named market scenarios required by the brief.
SCENARIOS = {
    "Optimistic":        dict(expected_return=0.08, volatility=0.14, inflation=0.025),
    "Expected":          dict(expected_return=0.06, volatility=0.12, inflation=0.025),
    "Conservative":      dict(expected_return=0.04, volatility=0.10, inflation=0.030),
    "Very conservative": dict(expected_return=0.02, volatility=0.08, inflation=0.035),
}


# ---------------------------------------------------------------------------
# CPF LIFE payout estimator (official CPF reference table, 2026)
# ---------------------------------------------------------------------------
# Source: CPF Board "How much CPF payouts can I get every month?" (2026).
# CPF LIFE Standard Plan, per person, based on Retirement Account (RA) savings at
# age 55, with payouts starting at 65 or deferred to 70. Figures are in today's
# SGD. Between rows we interpolate linearly; deferral 66-69 is interpolated too.
CPF_LIFE_TABLE_2026 = [
    # (RA at 55, monthly payout from 65, monthly payout from 70)
    (50_000,   490,   670),
    (110_200,  950,   1_280),   # Basic Retirement Sum (BRS)
    (150_000,  1_250, 1_670),
    (220_400,  1_780, 2_380),   # Full Retirement Sum (FRS)
    (300_000,  2_380, 3_170),
    (440_800,  3_440, 4_580),   # Enhanced Retirement Sum (ERS)
]

RETIREMENT_SUMS_2026 = {
    "Basic Retirement Sum (BRS)": 110_200,
    "Full Retirement Sum (FRS)": 220_400,
    "Enhanced Retirement Sum (ERS)": 440_800,
}


def estimate_cpf_life_monthly(ra_at_55: float, start_age: int = 65) -> float:
    """
    Estimate ONE person's monthly CPF LIFE payout (today's SGD) from their RA
    balance at 55, per the official 2026 Standard-Plan table. `start_age` in
    [65, 70]; values between are interpolated (roughly the ~7%/yr deferral bonus).
    """
    ra = max(ra_at_55, 0.0)
    xs = [row[0] for row in CPF_LIFE_TABLE_2026]
    p65 = [row[1] for row in CPF_LIFE_TABLE_2026]
    p70 = [row[2] for row in CPF_LIFE_TABLE_2026]

    def interp(xs, ys, x):
        if x <= xs[0]:
            # Below the lowest row, scale down proportionally from the first point.
            return ys[0] * (x / xs[0]) if xs[0] > 0 else 0.0
        if x >= xs[-1]:
            # Above ERS, extrapolate at the top marginal rate.
            slope = (ys[-1] - ys[-2]) / (xs[-1] - xs[-2])
            return ys[-1] + slope * (x - xs[-1])
        for i in range(1, len(xs)):
            if x <= xs[i]:
                f = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
                return ys[i - 1] + f * (ys[i] - ys[i - 1])
        return ys[-1]

    pay65 = interp(xs, p65, ra)
    pay70 = interp(xs, p70, ra)
    start_age = min(max(start_age, 65), 70)
    frac = (start_age - 65) / 5.0
    return pay65 + frac * (pay70 - pay65)


# ---------------------------------------------------------------------------
# CPF contribution & balance projection from salary (2026 rules)
# ---------------------------------------------------------------------------
# 2026 CPF parameters (age <= 55; the couple here is 32).
CPF_OW_CEILING_MONTHLY_2026 = 8_000      # Ordinary Wage ceiling / month
CPF_ANNUAL_SALARY_CEILING_2026 = 102_000  # OW+AW subject to CPF / year
CPF_ANNUAL_LIMIT_2026 = 37_740            # total mandatory + voluntary cap / year
CPF_CONTRIBUTION_RATE_2026 = 0.37         # 17% employer + 20% employee (<=55)


def cpf_contribution_from_salary(
    monthly_salary: float,
    annual_bonus_months: float = 2.0,
    voluntary_topup: float = 8_000.0,
) -> float:
    """
    Estimate ONE person's total annual CPF inflow (today's SGD) from salary, per
    2026 rules. Includes mandatory CPF on Ordinary Wages (capped at the monthly OW
    ceiling) plus Additional Wages/bonus (subject to the annual salary ceiling),
    at the 37% rate, then adds a voluntary top-up — with the whole thing capped at
    the CPF Annual Limit (mandatory + voluntary).

    annual_bonus_months: bonus expressed as a number of months of salary (AW).
    """
    ms = max(monthly_salary, 0.0)
    # Ordinary Wages that attract CPF (monthly ceiling), annualised.
    ow_annual = min(ms, CPF_OW_CEILING_MONTHLY_2026) * 12.0
    # Additional Wages (bonus) subject to CPF up to the annual salary ceiling.
    aw_room = max(CPF_ANNUAL_SALARY_CEILING_2026 - ow_annual, 0.0)
    aw = min(ms * annual_bonus_months, aw_room)
    wages_for_cpf = ow_annual + aw
    mandatory = wages_for_cpf * CPF_CONTRIBUTION_RATE_2026
    # Mandatory is itself bounded by the annual limit; voluntary fills remaining room.
    mandatory = min(mandatory, CPF_ANNUAL_LIMIT_2026)
    room_for_voluntary = max(CPF_ANNUAL_LIMIT_2026 - mandatory, 0.0)
    voluntary = min(max(voluntary_topup, 0.0), room_for_voluntary)
    return mandatory + voluntary


def project_cpf_ra_at_55(
    cpf_now_per_person: float,
    annual_contribution_per_person: float,
    current_age: int,
    interest_rate: float = 0.04,
    contribution_growth: float = 0.02,
    ers_cap: float = 440_800.0,
) -> float:
    """
    Project ONE person's CPF balance forward to age 55 (today's SGD), then treat
    the amount available for the Retirement Account as capped at the ERS (the max
    you can annuitise for CPF LIFE). This gives the RA-at-55 that drives payouts.
    """
    years = max(55 - current_age, 0)
    bal = max(cpf_now_per_person, 0.0)
    contrib = annual_contribution_per_person
    for _ in range(years):
        bal = bal * (1 + interest_rate) + contrib
        contrib *= (1 + contribution_growth)
    # Only up to the ERS can be committed to CPF LIFE (the rest stays withdrawable).
    return min(bal, ers_cap)
