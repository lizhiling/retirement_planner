"""
charts.py
=========
Plotly chart builders for the dashboard. All charts accept either the deterministic
ledger DataFrame or the MonteCarloResult.
"""
from __future__ import annotations

import numpy as np
import plotly.graph_objects as go

_TEMPLATE = "plotly_white"

# Compact money-axis config: SI prefixes (k/M) with a S$ prefix, e.g. S$938k, S$2.5M.
_MONEY_AXIS = dict(tickprefix="S$", tickformat="~s")
_MONEY_HOVER = "S%{y:,.3s}"  # e.g. S$938k / S$2.52M on hover


def fan_chart(ages, matrix, title, ytitle, real=True, xtitle="Age",
              band_1090="10-90th pct", band_2575="25-75th pct", median_name="Median"):
    """Fan chart of percentiles across Monte Carlo paths."""
    p10 = np.percentile(matrix, 10, axis=0)
    p25 = np.percentile(matrix, 25, axis=0)
    p50 = np.percentile(matrix, 50, axis=0)
    p75 = np.percentile(matrix, 75, axis=0)
    p90 = np.percentile(matrix, 90, axis=0)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=ages, y=p90, line=dict(width=0), showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=ages, y=p10, fill="tonexty", fillcolor="rgba(31,119,180,0.12)",
                             line=dict(width=0), name=band_1090, hovertemplate=_MONEY_HOVER))
    fig.add_trace(go.Scatter(x=ages, y=p75, line=dict(width=0), showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=ages, y=p25, fill="tonexty", fillcolor="rgba(31,119,180,0.25)",
                             line=dict(width=0), name=band_2575, hovertemplate=_MONEY_HOVER))
    fig.add_trace(go.Scatter(x=ages, y=p50, line=dict(color="#1f77b4", width=3), name=median_name,
                             hovertemplate=_MONEY_HOVER))
    fig.update_layout(template=_TEMPLATE, title=title, xaxis_title=xtitle,
                      yaxis_title=ytitle, height=420, hovermode="x unified")
    fig.update_yaxes(**_MONEY_AXIS)
    return fig


def line_chart(df, x, ys, title, ytitle, colors=None, xtitle="Age"):
    fig = go.Figure()
    for i, y in enumerate(ys):
        fig.add_trace(go.Scatter(x=df[x], y=df[y], name=y, hovertemplate=_MONEY_HOVER,
                                 line=dict(width=2, color=None if not colors else colors[i])))
    fig.update_layout(template=_TEMPLATE, title=title, xaxis_title=xtitle,
                      yaxis_title=ytitle, height=400, hovermode="x unified")
    fig.update_yaxes(**_MONEY_AXIS)
    return fig


def stacked_spending(df, categories, labels=None,
                     title="Annual spending by category (nominal SGD)",
                     xaxis="Age", yaxis="SGD / yr"):
    fig = go.Figure()
    labels = labels or categories
    for cat, label in zip(categories, labels):
        col = f"spend::{cat}"
        if col in df.columns:
            fig.add_trace(go.Scatter(x=df["age"], y=df[col], name=label, hovertemplate=_MONEY_HOVER,
                                     stackgroup="one", mode="lines", line=dict(width=0.5)))
    fig.update_layout(template=_TEMPLATE, title=title,
                      xaxis_title=xaxis, yaxis_title=yaxis, height=440, hovermode="x unified")
    fig.update_yaxes(**_MONEY_AXIS)
    return fig


def income_chart(df, title="Annual income sources & withdrawals (nominal)",
                 xaxis="Age", yaxis="SGD / yr", names=None):
    n = names or ["Employment savings", "CPF LIFE", "Net rental", "HDB sale", "Portfolio withdrawal"]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=df["age"], y=df["new_savings"], name=n[0], hovertemplate=_MONEY_HOVER))
    fig.add_trace(go.Bar(x=df["age"], y=df["cpf_life_income"], name=n[1], hovertemplate=_MONEY_HOVER))
    fig.add_trace(go.Bar(x=df["age"], y=df["net_rent"], name=n[2], hovertemplate=_MONEY_HOVER))
    fig.add_trace(go.Bar(x=df["age"], y=df["hdb_sale_proceeds"], name=n[3], hovertemplate=_MONEY_HOVER))
    fig.add_trace(go.Scatter(x=df["age"], y=df["withdrawal"], name=n[4],
                             line=dict(color="crimson", width=2), hovertemplate=_MONEY_HOVER))
    fig.update_layout(template=_TEMPLATE, barmode="stack", title=title,
                      xaxis_title=xaxis, yaxis_title=yaxis, height=420, hovermode="x unified")
    fig.update_yaxes(**_MONEY_AXIS)
    return fig


def withdrawal_rate_chart(df, swr, title="Portfolio withdrawal rate",
                          xaxis="Age", yaxis="% of portfolio", swr_label="Reference SWR"):
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df["age"], y=df["withdrawal_rate"] * 100,
                             name=title, line=dict(color="#d62728", width=2)))
    fig.add_hline(y=swr * 100, line_dash="dash", line_color="green",
                  annotation_text=f"{swr_label} {swr*100:.1f}%")
    fig.update_layout(template=_TEMPLATE, title=title,
                      xaxis_title=xaxis, yaxis_title=yaxis, height=380, hovermode="x unified")
    return fig


def success_bar(sweep, title="Probability of success by retirement age",
                xaxis="Retirement age", yaxis="Success probability (%)"):
    fig = go.Figure()
    colors = ["#2ca02c" if s >= 0.95 else ("#ff7f0e" if s >= 0.8 else "#d62728")
              for s in sweep["success_prob"]]
    fig.add_trace(go.Bar(x=sweep["retirement_age"].astype(str),
                         y=sweep["success_prob"] * 100, marker_color=colors,
                         text=[f"{s*100:.0f}%" for s in sweep["success_prob"]],
                         textposition="outside"))
    fig.add_hline(y=95, line_dash="dash", line_color="green")
    fig.update_layout(template=_TEMPLATE, title=title,
                      xaxis_title=xaxis, yaxis_title=yaxis,
                      height=400, yaxis_range=[0, 105])
    return fig


def guardrail_chart(df, title="Dynamic spending: flexible-budget level over time",
                    xaxis="Age", yaxis="Flexible spend vs. plan (%)",
                    line_name="Flexible spend level"):
    """Show the guardrail flexible-spending multiplier across the representative path."""
    r = df[df["phase"] == "Retired"]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=r["age"], y=r["flex_factor"] * 100, name=line_name,
                             line=dict(color="#1f77b4", width=2), fill="tozeroy",
                             fillcolor="rgba(31,119,180,0.12)"))
    fig.add_hline(y=100, line_dash="dash", line_color="gray",
                  annotation_text="Planned (100%)")
    fig.update_layout(template=_TEMPLATE, title=title, xaxis_title=xaxis,
                      yaxis_title=yaxis, height=340, hovermode="x unified",
                      yaxis_range=[0, 110])
    return fig
