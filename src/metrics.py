"""Data loading and service-desk KPIs (pure pandas, no UI code)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "tickets.csv"
SNAPSHOT = pd.Timestamp("2026-11-30 23:59:59")  # moment the extract was taken
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
PRIORITIES = ["P1", "P2", "P3", "P4"]


# --------------------------------------------------------------------------- #
# Loading
# --------------------------------------------------------------------------- #
def load_data(path: Path | str = DATA_PATH) -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["opened_at", "first_response_at", "resolved_at"])
    df["csat_score"] = df["csat_score"].astype("Float64")
    df["response_h"] = (df["first_response_at"] - df["opened_at"]).dt.total_seconds() / 3600
    df["resolution_h"] = (df["resolved_at"] - df["opened_at"]).dt.total_seconds() / 3600
    df["is_open"] = df["resolved_at"].isna()
    df["month"] = df["opened_at"].dt.to_period("M").dt.to_timestamp()
    df["weekday"] = df["opened_at"].dt.dayofweek  # 0 = Monday
    df["hour"] = df["opened_at"].dt.hour
    # First Contact Resolution: solved by N1, no escalation, not reopened
    df["fcr"] = (~df["escalated"]) & (~df["reopened"]) & (~df["is_open"])
    return df


def apply_filters(
    df: pd.DataFrame,
    start=None,
    end=None,
    categories=None,
    priorities=None,
    teams=None,
    channels=None,
) -> pd.DataFrame:
    mask = pd.Series(True, index=df.index)
    if start is not None:
        mask &= df["opened_at"] >= pd.Timestamp(start)
    if end is not None:
        mask &= df["opened_at"] < pd.Timestamp(end) + pd.Timedelta(days=1)
    for col, values in (("category", categories), ("priority", priorities),
                        ("assigned_team", teams), ("channel", channels)):
        if values:
            mask &= df[col].isin(values)
    return df[mask]


# --------------------------------------------------------------------------- #
# KPIs
# --------------------------------------------------------------------------- #
@dataclass
class KPIs:
    tickets: int
    open_backlog: int
    sla_resolution_pct: float
    sla_response_pct: float
    median_resolution_h: float
    p90_resolution_h: float
    fcr_pct: float
    escalation_pct: float
    reopen_pct: float
    csat_avg: float
    csat_response_pct: float


def _pct(s: pd.Series) -> float:
    return float(s.mean() * 100) if len(s) else float("nan")


def kpis(df: pd.DataFrame) -> KPIs:
    closed = df[~df["is_open"]]
    return KPIs(
        tickets=len(df),
        open_backlog=int(df["is_open"].sum()),
        sla_resolution_pct=100 - _pct(df["sla_resolution_breached"]),
        sla_response_pct=100 - _pct(df["sla_response_breached"]),
        median_resolution_h=float(closed["resolution_h"].median()) if len(closed) else float("nan"),
        p90_resolution_h=float(closed["resolution_h"].quantile(0.9)) if len(closed) else float("nan"),
        fcr_pct=_pct(closed["fcr"]),
        escalation_pct=_pct(df["escalated"]),
        reopen_pct=_pct(closed["reopened"]),
        csat_avg=float(df["csat_score"].mean()) if df["csat_score"].notna().any() else float("nan"),
        csat_response_pct=_pct(closed["csat_score"].notna()),
    )


def delta_vs_previous(df_all: pd.DataFrame, df_period: pd.DataFrame, start, end) -> KPIs | None:
    """KPIs of the equally long period right before [start, end] (same non-date filters)."""
    if start is None or end is None:
        return None
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    length = end - start + pd.Timedelta(days=1)
    prev = df_all[(df_all["opened_at"] >= start - length) & (df_all["opened_at"] < start)]
    # keep same categorical filters as the current selection
    for col in ("category", "priority", "assigned_team", "channel"):
        prev = prev[prev[col].isin(df_period[col].unique())]
    return kpis(prev) if len(prev) else None


# --------------------------------------------------------------------------- #
# Aggregations for charts
# --------------------------------------------------------------------------- #
def monthly_trend(df: pd.DataFrame) -> pd.DataFrame:
    g = df.groupby("month")
    out = pd.DataFrame({
        "tickets": g.size(),
        "sla_resolution_pct": 100 - g["sla_resolution_breached"].mean() * 100,
        "median_resolution_h": g["resolution_h"].median(),
        "csat_avg": g["csat_score"].mean().astype(float),
    }).reset_index()
    return out


def backlog_daily(df: pd.DataFrame, snapshot: pd.Timestamp = SNAPSHOT) -> pd.DataFrame:
    """Open tickets at the end of each day (created and not yet resolved)."""
    if df.empty:
        return pd.DataFrame(columns=["date", "open_tickets"])
    days = pd.date_range(df["opened_at"].min().normalize(), snapshot.normalize(), freq="D")
    eod = days + pd.Timedelta(days=1)
    opened = np.searchsorted(np.sort(df["opened_at"].values), eod.values, side="left")
    res = np.sort(df["resolved_at"].dropna().values)
    resolved = np.searchsorted(res, eod.values, side="left")
    return pd.DataFrame({"date": days, "open_tickets": opened - resolved})


def weekday_hour_heatmap(df: pd.DataFrame) -> pd.DataFrame:
    pivot = df.pivot_table(index="weekday", columns="hour", values="ticket_id",
                           aggfunc="count", fill_value=0)
    return pivot.reindex(index=range(7), columns=range(24), fill_value=0)


def by_dimension(df: pd.DataFrame, col: str) -> pd.DataFrame:
    g = df.groupby(col)
    out = pd.DataFrame({
        "tickets": g.size(),
        "share_pct": g.size() / len(df) * 100,
        "sla_resolution_pct": 100 - g["sla_resolution_breached"].mean() * 100,
        "median_resolution_h": g["resolution_h"].median(),
        "escalation_pct": g["escalated"].mean() * 100,
        "avg_reassignments": g["reassignment_count"].mean(),
        "reopen_pct": g["reopened"].mean() * 100,
        "csat_avg": g["csat_score"].mean().astype(float),
    })
    return out.sort_values("tickets", ascending=False).reset_index()


def sla_by_priority(df: pd.DataFrame) -> pd.DataFrame:
    g = df.groupby("priority")
    out = pd.DataFrame({
        "tickets": g.size(),
        "target_h": g["sla_resolution_target_h"].first(),
        "median_resolution_h": g["resolution_h"].median(),
        "sla_response_pct": 100 - g["sla_response_breached"].mean() * 100,
        "sla_resolution_pct": 100 - g["sla_resolution_breached"].mean() * 100,
    })
    return out.reindex([p for p in PRIORITIES if p in out.index]).reset_index()


def agent_table(df: pd.DataFrame) -> pd.DataFrame:
    g = df.groupby(["assigned_team", "assigned_agent"])
    months_active = g["month"].nunique().clip(lower=1)
    out = pd.DataFrame({
        "tickets": g.size(),
        "tickets_per_month": g.size() / months_active,
        "sla_resolution_pct": 100 - g["sla_resolution_breached"].mean() * 100,
        "median_resolution_h": g["resolution_h"].median(),
        "csat_avg": g["csat_score"].mean().astype(float),
        "reopen_pct": g["reopened"].mean() * 100,
    }).reset_index()
    # load relative to team average (1.0 = average for the team)
    team_avg = out.groupby("assigned_team")["tickets_per_month"].transform("mean")
    out["load_index"] = out["tickets_per_month"] / team_avg
    return out.sort_values(["assigned_team", "tickets"], ascending=[True, False])


def csat_drivers(df: pd.DataFrame) -> pd.DataFrame:
    """Average CSAT split by each candidate driver (with vs without)."""
    rated = df[df["csat_score"].notna()]
    rows = []
    for key, mask in {
        "sla_breached": rated["sla_resolution_breached"],
        "reopened": rated["reopened"],
        "escalated": rated["escalated"],
        "reassigned_2plus": rated["reassignment_count"] >= 2,
    }.items():
        with_, without = rated.loc[mask, "csat_score"], rated.loc[~mask, "csat_score"]
        if len(with_) and len(without):
            rows.append({"driver": key, "csat_with": float(with_.mean()),
                         "csat_without": float(without.mean()),
                         "impact": float(with_.mean() - without.mean()),
                         "n_with": len(with_)})
    return pd.DataFrame(rows).sort_values("impact") if rows else pd.DataFrame(
        columns=["driver", "csat_with", "csat_without", "impact", "n_with"])


def csat_distribution(df: pd.DataFrame) -> pd.Series:
    return df["csat_score"].dropna().astype(int).value_counts().reindex(range(1, 6), fill_value=0)


# --------------------------------------------------------------------------- #
# Automatic insights (language-neutral facts; text lives in i18n.py)
# --------------------------------------------------------------------------- #
def key_findings(df: pd.DataFrame) -> dict:
    """Facts that feed the Insights tab and the README. Empty dict if not enough data."""
    if len(df) < 200:
        return {}
    f: dict = {}

    # 1. Worst category for SLA
    cat = by_dimension(df, "category")
    cat = cat[cat["tickets"] >= 30]
    worst = cat.sort_values("sla_resolution_pct").iloc[0]
    f["worst_category"] = {
        "category": worst["category"],
        "sla": worst["sla_resolution_pct"],
        "overall_sla": kpis(df).sla_resolution_pct,
        "reassign": worst["avg_reassignments"],
        "escalation": worst["escalation_pct"],
    }

    # 2. Peak weekday
    wd = df.groupby("weekday").size() / df.groupby("weekday")["opened_at"].apply(
        lambda s: s.dt.normalize().nunique())
    weekday_avg = wd[wd.index < 5]
    f["peak_day"] = {
        "weekday": int(weekday_avg.idxmax()),
        "avg": float(weekday_avg.max()),
        "vs_other_weekdays_pct": float((weekday_avg.max() / weekday_avg.drop(weekday_avg.idxmax()).mean() - 1) * 100),
    }

    # 3. Worst month for SLA (capacity crisis) and recovery
    m = monthly_trend(df)
    m = m[m["tickets"] >= 50]
    if len(m) >= 3:
        worst_m = m.loc[m["sla_resolution_pct"].idxmin()]
        f["worst_month"] = {"month": worst_m["month"], "sla": float(worst_m["sla_resolution_pct"]),
                            "median_res": float(worst_m["median_resolution_h"]),
                            "last_month": m.iloc[-1]["month"], "last_sla": float(m.iloc[-1]["sla_resolution_pct"])}

    # 4. Volume spike (week with highest volume vs median week)
    weekly = df.set_index("opened_at").resample("W-MON", label="left", closed="left").size()
    weekly = weekly[weekly > 0]
    if len(weekly) >= 8:
        peak_week = weekly.idxmax()
        wk = df[(df["opened_at"] >= peak_week) & (df["opened_at"] < peak_week + pd.Timedelta(days=7))]
        top_cat = wk["category"].value_counts()
        f["spike_week"] = {"week": peak_week, "tickets": int(weekly.max()),
                           "vs_median_pct": float((weekly.max() / weekly.median() - 1) * 100),
                           "top_category": top_cat.index[0],
                           "top_share": float(top_cat.iloc[0] / len(wk) * 100)}

    # 5. Overloaded agent (outside N1, where load is shared evenly)
    ag = agent_table(df)
    ag = ag[(ag["tickets"] >= 30) & (ag["assigned_team"] != "Service Desk N1")]
    if len(ag):
        top = ag.sort_values("load_index").iloc[-1]
        if top["load_index"] > 1.25:
            f["overloaded_agent"] = {"agent": top["assigned_agent"], "team": top["assigned_team"],
                                     "load_index": float(top["load_index"]),
                                     "median_res": float(top["median_resolution_h"]),
                                     "team_median_res": float(df[df["assigned_team"] == top["assigned_team"]]["resolution_h"].median())}

    # 6. CSAT driver
    drv = csat_drivers(df)
    if len(drv):
        d = drv.iloc[0]
        f["csat_driver"] = {"driver": d["driver"], "with": d["csat_with"], "without": d["csat_without"]}

    # 7. Channel: fastest channel among N1 tickets
    n1 = df[(df["support_level"] == "N1") & (~df["is_open"])]
    ch = n1.groupby("channel")["resolution_h"].median().drop(labels=["Monitoring"], errors="ignore")
    if len(ch) >= 2:
        f["fast_channel"] = {"channel": ch.idxmin(), "median": float(ch.min()),
                             "slowest": ch.idxmax(), "slowest_median": float(ch.max())}
    return f
