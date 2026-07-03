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


# ---------------------------------------------------------------------------
# 2. Opening balances & income
# ---------------------------------------------------------------------------
@dataclass
class Balances:
    # Liquid, investable assets (cash + investments) at current age.
    investments_start: float = 1_100_000.0
    # CPF total across both spouses (OA + SA + MA) at current age.
    cpf_start: float = 500_000.0
    # Combined take-home household income used to fund savings before retirement.
    # (Only 'annual_savings' actually feeds the model; income is context.)
    annual_savings: float = 90_000.0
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
    # Net annual CPF inflow while working (employer+employee less any usage), nominal.
    annual_contribution: float = 34_000.0
    # Growth of the contribution each working year (wage growth), nominal.
    contribution_growth: float = 0.02
    # Age at which CPF LIFE payouts start (deferring past 65 raises payouts).
    payout_age: int = 65
    # Estimated COMBINED monthly CPF LIFE payout (both spouses) at payout_age,
    # expressed in TODAY's dollars; inflated to nominal at payout start.
    monthly_payout_today: float = 3_000.0
    # CPF LIFE Standard plan payouts are broadly level in nominal terms; set a
    # small escalation if modelling the Escalating plan.
    payout_escalation: float = 0.0
    # If True, monthly_payout_today is inflated from now to payout_age using
    # general inflation. If False, it is treated as already nominal at payout_age.
    inflate_payout_to_start: bool = True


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
    monthly_rent_today: float = 3_200.0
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

    def multiplier_at(self, age: int) -> float:
        applicable = [a for a in self.phase_multipliers if a <= age]
        if not applicable:
            return 1.0
        return self.phase_multipliers[max(applicable)]


def default_spend_categories() -> List[SpendCategory]:
    """
    A transparent baseline for a Singapore couple with a geographic-arbitrage
    retirement (6mo China, 4mo Chiang Mai, 2mo Japan/developed). All figures are
    TODAY's SGD per YEAR for the couple and are fully editable in the UI.

    Travel/living costs reflect a comfortable-but-not-lavish lifestyle in lower
    cost-of-living countries. The go-go/slow-go/no-go curve reduces discretionary
    travel as the couple ages.
    """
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
            annual_today=18_000, inflation=0.025, phase_multipliers=daily_curve,
        ),
        SpendCategory(
            "Housing abroad (rent/lodging in CN/TH/JP)",
            annual_today=15_000, inflation=0.03, retired_only=True,
        ),
        SpendCategory(
            "Healthcare (out-of-pocket, incl. abroad)",
            # Healthcare inflates faster and RISES with age.
            annual_today=6_000, inflation=0.05,
            phase_multipliers={0: 1.0, 65: 1.8, 80: 3.0},
        ),
        SpendCategory(
            "Insurance (IP riders, travel, life)",
            annual_today=6_000, inflation=0.04,
        ),
        SpendCategory(
            "International travel (base: CN/TH flights & trips)",
            annual_today=10_000, inflation=0.03, phase_multipliers=travel_curve,
            retired_only=True,
        ),
        SpendCategory(
            "Japan / developed-country stay (2 months)",
            annual_today=12_000, inflation=0.03, phase_multipliers=travel_curve,
            retired_only=True,
        ),
        SpendCategory(
            "Electronics replacement (amortised)",
            annual_today=2_500, inflation=0.01,
        ),
        SpendCategory(
            "Major purchases / lumpy (amortised)",
            annual_today=4_000, inflation=0.025,
        ),
        SpendCategory(
            "Emergency buffer (amortised annual)",
            annual_today=3_000, inflation=0.025,
        ),
        SpendCategory(
            "Pre-retirement lifestyle top-up (SG cost of living)",
            annual_today=20_000, inflation=0.025, working_only=True,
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
