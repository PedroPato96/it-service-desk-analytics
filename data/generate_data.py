"""
Synthetic IT Service Desk ticket generator.

Creates a realistic, reproducible dataset of IT support tickets for a fictional
mid-size company ("Nimbus Logística S.A.", ~1,800 employees, 5 sites).

The data is fictional, but it embeds patterns that real service desks show, so
the analysis has real stories to find:

  * Weekly rhythm: Monday peak, quiet weekends, business-hour peaks.
  * Seasonality: onboarding wave of access requests in January/February.
  * Incident: network outage in the week of 2026-03-09 (ticket spike).
  * Capacity crisis: Q3 2026 understaffing -> backlog, slower resolution and
    more SLA breaches; recovery after two N1 hires in October 2026.
  * Bottleneck: ERP tickets escalate often, bounce between teams and breach SLA.
  * Overload: one N2 applications analyst receives a disproportionate share.
  * Satisfaction: CSAT falls with SLA breaches, reopenings and reassignments.

Usage:
    python data/generate_data.py            # writes data/tickets.csv
    python data/generate_data.py --seed 7   # different (but reproducible) sample
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

START = pd.Timestamp("2025-01-01")
END = pd.Timestamp("2026-11-30 23:59:59")  # snapshot moment of the extract

CATEGORIES = {
    # category: (weight, subcategories, escalation prob, time factor)
    "Access & Identity": (0.21, ["Password reset", "New account", "Permission request", "MFA issue", "Account lockout"], 0.12, 0.6),
    "Software": (0.20, ["Installation", "License", "Bug / crash", "Update", "Configuration"], 0.18, 1.0),
    "Hardware": (0.14, ["Laptop", "Monitor", "Peripherals", "Mobile device", "Replacement"], 0.20, 1.6),
    "Email & Collaboration": (0.12, ["Mailbox", "Teams", "Shared drive", "Calendar", "Distribution list"], 0.12, 0.8),
    "Network": (0.11, ["VPN", "Wi-Fi", "Internet access", "Firewall rule", "DNS"], 0.35, 1.2),
    "ERP": (0.09, ["Invoice posting", "Inventory module", "Access profile", "Report error", "Integration failure"], 0.55, 2.2),
    "Printing": (0.07, ["Printer offline", "Driver", "Scanner", "Toner / supplies"], 0.08, 0.9),
    "Security": (0.06, ["Phishing report", "Malware alert", "Suspicious login", "Data access request"], 0.40, 1.1),
}

PRIORITY_MIX = {
    # category -> P1..P4 probabilities
    "default": [0.03, 0.15, 0.52, 0.30],
    "Security": [0.12, 0.38, 0.40, 0.10],
    "Network": [0.08, 0.27, 0.45, 0.20],
    "ERP": [0.06, 0.30, 0.48, 0.16],
    "Printing": [0.00, 0.05, 0.40, 0.55],
    "Access & Identity": [0.01, 0.12, 0.55, 0.32],
}
PRIORITIES = ["P1", "P2", "P3", "P4"]

# SLA targets in hours (24x7 clock, simplified)
SLA_RESPONSE_H = {"P1": 0.25, "P2": 1, "P3": 4, "P4": 8}
SLA_RESOLUTION_H = {"P1": 4, "P2": 8, "P3": 24, "P4": 72}
# median resolution hours by priority (before multipliers)
BASE_RES_H = {"P1": 1.0, "P2": 2.2, "P3": 6.0, "P4": 18.0}

CHANNELS = ["Portal", "Email", "Phone", "Chat", "Monitoring"]
CHANNEL_W = [0.42, 0.25, 0.15, 0.12, 0.06]

DEPARTMENTS = ["Operations", "Logistics", "Finance", "Sales", "HR", "Marketing", "Legal", "IT", "Procurement"]
DEPT_W = [0.22, 0.20, 0.13, 0.13, 0.08, 0.07, 0.04, 0.06, 0.07]

SITES = ["São Paulo", "Rio de Janeiro", "Curitiba", "Recife", "Remote"]
SITE_W = [0.45, 0.18, 0.12, 0.10, 0.15]

TEAMS = {
    "Service Desk N1": ["Ana Souza", "Bruno Lima", "Carla Mendes", "Diego Rocha", "Elisa Prado", "Felipe Nunes"],
    "Infrastructure N2": ["Gustavo Reis", "Helena Costa", "Igor Martins"],
    "Applications N2": ["Juliana Alves", "Marcos Teixeira", "Natália Ramos"],
    "ERP N3": ["Otávio Freitas", "Paula Siqueira"],
    "Security N3": ["Rafael Duarte", "Sofia Vieira"],
}
NEW_HIRES = {"Service Desk N1": ["Thiago Moraes", "Vanessa Lopes"]}  # join 2026-10-01
LEAVERS = {"Service Desk N1": ["Felipe Nunes"], "Infrastructure N2": ["Igor Martins"]}  # leave 2026-06-30
HIRE_DATE = pd.Timestamp("2026-10-01")
LEAVE_DATE = pd.Timestamp("2026-06-30 23:59:59")

ESCALATION_TEAM = {
    "Access & Identity": "Infrastructure N2",
    "Software": "Applications N2",
    "Hardware": "Infrastructure N2",
    "Email & Collaboration": "Applications N2",
    "Network": "Infrastructure N2",
    "ERP": "ERP N3",
    "Printing": "Infrastructure N2",
    "Security": "Security N3",
}

OUTAGE_START = pd.Timestamp("2026-03-09")
OUTAGE_END = pd.Timestamp("2026-03-13 23:59:59")


def capacity_factor(ts: pd.Timestamp) -> float:
    """Resolution-time multiplier reflecting team capacity over time."""
    if pd.Timestamp("2026-07-01") <= ts < pd.Timestamp("2026-10-01"):
        return 1.75  # understaffed quarter
    if ts >= pd.Timestamp("2026-10-01"):
        return 0.88  # new hires + process review
    return 1.0


def daily_volume(day: pd.Timestamp, rng: np.random.Generator) -> int:
    dow = day.dayofweek
    base = {0: 23.0, 1: 20.0, 2: 19.0, 3: 18.5, 4: 15.5, 5: 3.0, 6: 2.0}[dow]
    progress = (day - START).days / (END - START).days
    base *= 1 + 0.18 * progress  # headcount growth
    if day.month in (1, 2):
        base *= 1.12  # onboarding season
    if day.month == 12 and day.day > 20:
        base *= 0.55  # holidays
    return int(rng.poisson(base))


def opening_time(day: pd.Timestamp, channel: str, rng: np.random.Generator) -> pd.Timestamp:
    if channel == "Monitoring" or day.dayofweek >= 5:
        hour = rng.integers(0, 24)
    else:
        hours = np.arange(7, 20)
        w = np.array([3, 7, 12, 13, 11, 6, 7, 11, 10, 8, 5, 3, 2], dtype=float)
        hour = rng.choice(hours, p=w / w.sum())
    return day + pd.Timedelta(hours=int(hour), minutes=int(rng.integers(0, 60)), seconds=int(rng.integers(0, 60)))


def pick_agent(team: str, ts: pd.Timestamp, rng: np.random.Generator) -> str:
    members = list(TEAMS[team])
    if ts > LEAVE_DATE:
        members = [m for m in members if m not in LEAVERS.get(team, [])]
    if ts >= HIRE_DATE:
        members += NEW_HIRES.get(team, [])
    w = np.ones(len(members))
    if team == "Applications N2" and "Marcos Teixeira" in members:
        w[members.index("Marcos Teixeira")] = 2.4  # the "go-to" analyst
    return members[rng.choice(len(members), p=w / w.sum())]


def generate(seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    cats = list(CATEGORIES)
    cat_w = np.array([CATEGORIES[c][0] for c in cats])
    rows = []

    for day in pd.date_range(START, END.normalize(), freq="D"):
        n = daily_volume(day, rng)
        extra = []
        if OUTAGE_START <= day <= OUTAGE_END and day.dayofweek < 5:
            extra = ["Network"] * int(rng.poisson(14))
        for forced in [None] * n + extra:
            w = cat_w.copy()
            if day.month in (1, 2):
                w[cats.index("Access & Identity")] *= 1.6
            category = forced or cats[rng.choice(len(cats), p=w / w.sum())]
            rows.append(_ticket(day, category, forced is not None, rng))

    df = pd.DataFrame(rows).sort_values("opened_at").reset_index(drop=True)
    df.insert(0, "ticket_id", [f"INC{100000 + i}" for i in range(len(df))])
    return df


def _ticket(day: pd.Timestamp, category: str, outage: bool, rng: np.random.Generator) -> dict:
    _, subs, esc_p, cat_factor = CATEGORIES[category]
    subcategory = "VPN" if outage else subs[rng.integers(len(subs))]

    if outage or (category in ("Network", "Security") and rng.random() < 0.25):
        channel = "Monitoring" if rng.random() < 0.3 else rng.choice(["Phone", "Chat", "Portal"])
    else:
        channel = CHANNELS[rng.choice(len(CHANNELS), p=CHANNEL_W)]
    opened = opening_time(day, channel, rng)

    pmix = PRIORITY_MIX.get(category, PRIORITY_MIX["default"])
    priority = "P2" if outage else PRIORITIES[rng.choice(4, p=pmix)]

    escalated = rng.random() < esc_p
    team = ESCALATION_TEAM[category] if escalated else "Service Desk N1"
    level = team.split()[-1]
    agent = pick_agent(team, opened, rng)

    reassign = int(rng.poisson(0.25 + (1.2 if escalated else 0) + (1.0 if category == "ERP" else 0)))

    # --- first response -------------------------------------------------
    resp_med = {"P1": 0.08, "P2": 0.4, "P3": 1.6, "P4": 3.5}[priority]
    if channel in ("Phone", "Chat"):
        resp_med *= 0.15
    cap = capacity_factor(opened)
    resp_h = float(rng.lognormal(np.log(resp_med * (1 + (cap - 1) * 0.8)), 0.7))

    # --- resolution -----------------------------------------------------
    res_med = BASE_RES_H[priority] * cat_factor * cap
    if escalated:
        res_med *= 1.9
    res_med *= 1 + 0.35 * reassign
    if channel == "Chat" and not escalated:
        res_med *= 0.65
    if agent == "Marcos Teixeira":
        res_med *= 1.5
    if outage:
        res_med = 6.0
    if opened.dayofweek >= 4 and priority in ("P3", "P4"):
        res_med *= 1.3  # weekend carry-over
    res_h = max(resp_h + 0.05, float(rng.lognormal(np.log(res_med), 0.85)))

    first_response_at = opened + pd.Timedelta(hours=resp_h)
    resolved_at = opened + pd.Timedelta(hours=res_h)

    reopened = rng.random() < (0.04 + (0.07 if res_h < 1 and level == "N1" else 0)
                               + (0.08 if category == "ERP" else 0))
    if reopened:
        resolved_at += pd.Timedelta(hours=float(rng.lognormal(np.log(12), 0.6)))
        res_h = (resolved_at - opened).total_seconds() / 3600

    if first_response_at > END:
        status, first_response_at, resolved_at = "New", pd.NaT, pd.NaT
    elif resolved_at > END:
        status, resolved_at = ("On Hold" if rng.random() < 0.25 else "In Progress"), pd.NaT
    else:
        status = "Closed" if (END - resolved_at) > pd.Timedelta(days=3) else "Resolved"

    breach_res = (res_h > SLA_RESOLUTION_H[priority]) if pd.notna(resolved_at) else (
        (END - opened).total_seconds() / 3600 > SLA_RESOLUTION_H[priority])
    breach_resp = (resp_h > SLA_RESPONSE_H[priority]) if pd.notna(first_response_at) else True

    csat = np.nan
    if pd.notna(resolved_at) and rng.random() < 0.34:
        mu = 4.55 - (1.35 if breach_res else 0) - (1.0 if reopened else 0) - 0.18 * reassign
        csat = int(np.clip(round(rng.normal(mu, 0.75)), 1, 5))

    return {
        "opened_at": opened.floor("s"),
        "first_response_at": first_response_at.floor("s") if pd.notna(first_response_at) else pd.NaT,
        "resolved_at": resolved_at.floor("s") if pd.notna(resolved_at) else pd.NaT,
        "status": status,
        "priority": priority,
        "category": category,
        "subcategory": subcategory,
        "channel": channel,
        "requester_department": DEPARTMENTS[rng.choice(len(DEPARTMENTS), p=DEPT_W)],
        "site": SITES[rng.choice(len(SITES), p=SITE_W)],
        "support_level": level,
        "assigned_team": team,
        "assigned_agent": agent,
        "escalated": bool(escalated),
        "reassignment_count": reassign,
        "reopened": bool(reopened),
        "sla_response_target_h": SLA_RESPONSE_H[priority],
        "sla_resolution_target_h": SLA_RESOLUTION_H[priority],
        "sla_response_breached": bool(breach_resp),
        "sla_resolution_breached": bool(breach_res),
        "csat_score": csat,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", type=Path, default=Path(__file__).parent / "tickets.csv")
    args = ap.parse_args()
    df = generate(args.seed)
    df["csat_score"] = df["csat_score"].astype("Int64")
    df.to_csv(args.out, index=False)
    print(f"{len(df):,} tickets written to {args.out}")
    if args.out.resolve() == (Path(__file__).parent / "tickets.csv").resolve():
        from generate_inventory import main as build_inventory  # adds requester/device to tickets
        import sys
        sys.argv = sys.argv[:1]
        build_inventory()


if __name__ == "__main__":
    main()
