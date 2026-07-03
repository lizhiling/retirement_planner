# Singapore "Die With Zero" Retirement Planner

An interactive, fully-transparent retirement cash-flow model for a Singapore couple,
built around the **Die With Zero** philosophy: maximise lifetime spending and
experiences while keeping the probability of running out of money below a chosen
tolerance — *not* maximising inheritance.

Every assumption is explicit and editable in the sidebar. There are **no hidden
assumptions**.

## Quick start

```bash
python3 -m venv .venv
./.venv/bin/pip install -r requirements.txt      # if PyPI is proxied, add:
                                                 #   --index-url https://pypi.org/simple/
./.venv/bin/streamlit run app.py
```

Then open http://localhost:8501.

## What it models

| Area | Details |
|------|---------|
| **Timeline** | Yearly ledger from current age to a configurable horizon (default 100). |
| **Investments** | Log-normal Monte Carlo returns with configurable expected return, volatility, and return/inflation correlation. Captures **sequence-of-returns risk**. |
| **CPF** | Separate, locked account: contributions + blended interest while working; CPF LIFE annuity from a configurable payout age. |
| **HDB** | Mortgage amortisation, rental income (vacancy, maintenance, fixed costs, property tax), rental inflation, appreciation, and optional sale (Scenario A/B/C). |
| **Spending** | Multiple categories, each with its **own inflation** and life-phase (go-go / slow-go / no-go) multipliers. Geographic-arbitrage lifestyle (China / Chiang Mai / Japan). |
| **Tax** | No CGT; effective tax on net rental income (IRAS proxy). |

## Outputs (tabs)

1. **Executive summary** — success probability, ending assets, verdict.
2. **Assumptions** — every key number in one place.
3. **Year-by-year** — the full ledger, downloadable as CSV.
4. **Charts** — investment/net-worth fan charts, CPF balance, spending by category,
   income sources, withdrawal rate.
5. **Sensitivity & scenarios** — Optimistic/Expected/Conservative/Very-conservative,
   stress tests (early bear market, higher inflation, lower rent, medical emergency,
   living to 105), and HDB keep-vs-sell.
6. **Retirement readiness** — success and required assets for ages 36/38/40/42/45/50,
   with the earliest sustainable age.
7. **Die-With-Zero** — the *most you can safely spend*: a safety-first plan and an
   aggressive plan, plus a withdrawal strategy by age.

## Files

- `parameters.py` — every assumption as documented dataclasses + named scenarios.
- `engine.py` — the yearly cash-flow ledger and vectorised Monte Carlo engine.
- `analysis.py` — readiness sweep, scenario/stress tables, Die-With-Zero optimizer.
- `charts.py` — Plotly chart builders.
- `ui_controls.py` — Streamlit sidebar → `Params`.
- `app.py` — the dashboard.

## Modelling notes & caveats

- Flows are **nominal**; each spending category grows at its own inflation. Results
  are also reported in **today's dollars** using the simulated general-inflation path.
- "Ruin" = the liquid **investment portfolio** hitting zero before the horizon. CPF
  LIFE and rental income continue regardless.
- Over a ~55-year retirement, a 5%-ruin-safe plan will, in typical/lucky markets,
  still leave a large median cushion. Hitting *exactly* zero is impossible without
  accepting more risk — hence the safety-first vs. aggressive comparison.
- **This is an illustrative model, not financial advice.** Validate CPF LIFE payout
  estimates, IRAS rental tax, and HDB rental/sale rules against official sources.
