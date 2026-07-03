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


def fan_chart(ages, matrix, title, ytitle, real=True):
    """Fan chart of percentiles across Monte Carlo paths."""
    p10 = np.percentile(matrix, 10, axis=0)
    p25 = np.percentile(matrix, 25, axis=0)
    p50 = np.percentile(matrix, 50, axis=0)
    p75 = np.percentile(matrix, 75, axis=0)
    p90 = np.percentile(matrix, 90, axis=0)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=ages, y=p90, line=dict(width=0), showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=ages, y=p10, fill="tonexty", fillcolor="rgba(31,119,180,0.12)",
                             line=dict(width=0), name="10-90th pct"))
    fig.add_trace(go.Scatter(x=ages, y=p75, line=dict(width=0), showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=ages, y=p25, fill="tonexty", fillcolor="rgba(31,119,180,0.25)",
                             line=dict(width=0), name="25-75th pct"))
    fig.add_trace(go.Scatter(x=ages, y=p50, line=dict(color="#1f77b4", width=3), name="Median"))
    fig.update_layout(template=_TEMPLATE, title=title, xaxis_title="Age",
                      yaxis_title=ytitle, height=420, hovermode="x unified")
    return fig


def line_chart(df, x, ys, title, ytitle, colors=None):
    fig = go.Figure()
    for i, y in enumerate(ys):
        fig.add_trace(go.Scatter(x=df[x], y=df[y], name=y,
                                 line=dict(width=2, color=None if not colors else colors[i])))
    fig.update_layout(template=_TEMPLATE, title=title, xaxis_title="Age",
                      yaxis_title=ytitle, height=400, hovermode="x unified")
    return fig


def stacked_spending(df, categories):
    fig = go.Figure()
    for cat in categories:
        col = f"spend::{cat}"
        if col in df.columns:
            fig.add_trace(go.Scatter(x=df["age"], y=df[col], name=cat,
                                     stackgroup="one", mode="lines", line=dict(width=0.5)))
    fig.update_layout(template=_TEMPLATE, title="Annual spending by category (nominal SGD)",
                      xaxis_title="Age", yaxis_title="SGD / yr", height=440, hovermode="x unified")
    return fig


def income_chart(df):
    fig = go.Figure()
    fig.add_trace(go.Bar(x=df["age"], y=df["new_savings"], name="Employment savings"))
    fig.add_trace(go.Bar(x=df["age"], y=df["cpf_life_income"], name="CPF LIFE"))
    fig.add_trace(go.Bar(x=df["age"], y=df["net_rent"], name="Net rental"))
    fig.add_trace(go.Bar(x=df["age"], y=df["hdb_sale_proceeds"], name="HDB sale"))
    fig.add_trace(go.Scatter(x=df["age"], y=df["withdrawal"], name="Portfolio withdrawal",
                             line=dict(color="crimson", width=2)))
    fig.update_layout(template=_TEMPLATE, barmode="stack", title="Annual income sources & withdrawals (nominal)",
                      xaxis_title="Age", yaxis_title="SGD / yr", height=420, hovermode="x unified")
    return fig


def withdrawal_rate_chart(df, swr):
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df["age"], y=df["withdrawal_rate"] * 100,
                             name="Withdrawal rate", line=dict(color="#d62728", width=2)))
    fig.add_hline(y=swr * 100, line_dash="dash", line_color="green",
                  annotation_text=f"Reference SWR {swr*100:.1f}%")
    fig.update_layout(template=_TEMPLATE, title="Portfolio withdrawal rate",
                      xaxis_title="Age", yaxis_title="% of portfolio", height=380, hovermode="x unified")
    return fig


def success_bar(sweep):
    fig = go.Figure()
    colors = ["#2ca02c" if s >= 0.95 else ("#ff7f0e" if s >= 0.8 else "#d62728")
              for s in sweep["success_prob"]]
    fig.add_trace(go.Bar(x=sweep["retirement_age"].astype(str),
                         y=sweep["success_prob"] * 100, marker_color=colors,
                         text=[f"{s*100:.0f}%" for s in sweep["success_prob"]],
                         textposition="outside"))
    fig.add_hline(y=95, line_dash="dash", line_color="green")
    fig.update_layout(template=_TEMPLATE, title="Probability of success by retirement age",
                      xaxis_title="Retirement age", yaxis_title="Success probability (%)",
                      height=400, yaxis_range=[0, 105])
    return fig
