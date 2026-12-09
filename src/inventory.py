"""Hardware inventory metrics and refresh planning (pure pandas, no UI code)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from data.generate_inventory import MODELS, REPLACEMENT, WIN10_EOL
from src.metrics import SNAPSHOT

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
PERIOD_START = pd.Timestamp("2025-01-01")  # first ticket in the dataset
AGE_BANDS = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 99)]
AGE_LABELS = ["0–1", "1–2", "2–3", "3–4", "4–5", "5+"]
ACTIVE = ("In use", "In stock", "In repair")
YEAR = 365.25


def load_inventory(path: Path | str = DATA_DIR / "inventory.csv") -> pd.DataFrame:
    inv = pd.read_csv(path, parse_dates=["purchase_date", "warranty_end", "retired_date"])
    inv["active"] = inv["status"].isin(ACTIVE)
    inv["age_years"] = (SNAPSHOT - inv["purchase_date"]).dt.days / YEAR
    days_left = (inv["warranty_end"] - SNAPSHOT).dt.days
    inv["warranty_state"] = np.select([days_left < 0, days_left <= 365], ["expired", "expiring"], "covered")
    inv["win10"] = inv["os_version"].fillna("").str.startswith("Windows 10")
    inv["purchase_year"] = inv["purchase_date"].dt.year
    return inv


# --------------------------------------------------------------------------- #
# Exposure: how many device-years each age band had inside the ticket period
# --------------------------------------------------------------------------- #
def _device_years(inv: pd.DataFrame, start=PERIOD_START, end=SNAPSHOT) -> pd.DataFrame:
    """One row per device and age band with the device-years spent there in [start, end]."""
    p = inv["purchase_date"].to_numpy("datetime64[D]")
    life_end = inv["retired_date"].fillna(end).clip(upper=end).to_numpy("datetime64[D]")
    life_start = np.maximum(p, np.datetime64(start.date()))
    rows = []
    for (a, b), label in zip(AGE_BANDS, AGE_LABELS):
        band_start = p + np.timedelta64(int(a * YEAR), "D")
        band_end = p + np.timedelta64(int(min(b, 40) * YEAR), "D")
        lo = np.maximum(life_start, band_start)
        hi = np.minimum(life_end, band_end)
        years = np.clip((hi - lo).astype("timedelta64[D]").astype(float), 0, None) / YEAR
        rows.append(pd.DataFrame({"asset_id": inv["asset_id"].to_numpy(), "model": inv["model"].to_numpy(),
                                  "age_band": label, "device_years": years}))
    return pd.concat(rows, ignore_index=True)


def hardware_tickets(tickets: pd.DataFrame, inv: pd.DataFrame) -> pd.DataFrame:
    hw = tickets[(tickets["category"] == "Hardware") & tickets["asset_id"].notna()]
    hw = hw.merge(inv[["asset_id", "model", "purchase_date", "platform"]], on="asset_id", how="inner")
    age = (hw["opened_at"] - hw["purchase_date"]).dt.days / YEAR
    hw["age_band"] = pd.cut(age, [a for a, _ in AGE_BANDS] + [99], labels=AGE_LABELS, right=False)
    return hw


def rate_by_age(tickets: pd.DataFrame, inv: pd.DataFrame) -> pd.DataFrame:
    """Hardware tickets per 100 device-years, by device age at the time of the ticket."""
    exp = _device_years(inv).groupby("age_band")["device_years"].sum()
    hw = hardware_tickets(tickets, inv).groupby("age_band", observed=False).size()
    out = pd.DataFrame({"device_years": exp, "hw_tickets": hw}).reindex(AGE_LABELS).fillna(0)
    out["rate_per_100"] = np.where(out["device_years"] > 0, out["hw_tickets"] / out["device_years"] * 100, np.nan)
    return out.reset_index().rename(columns={"index": "age_band"})


def rate_by_model(tickets: pd.DataFrame, inv: pd.DataFrame) -> pd.DataFrame:
    exp = _device_years(inv).groupby("model")["device_years"].sum()
    hw = hardware_tickets(tickets, inv).groupby("model").size()
    fleet = inv[inv["active"]].groupby("model").size()
    age = inv[inv["active"]].groupby("model")["age_years"].mean()
    out = pd.DataFrame({"device_years": exp, "hw_tickets": hw, "active_devices": fleet, "avg_age": age}).fillna(0)
    out = out[out["device_years"] >= 20]
    out["rate_per_100"] = out["hw_tickets"] / out["device_years"] * 100
    overall = out["hw_tickets"].sum() / out["device_years"].sum() * 100
    out["vs_fleet"] = out["rate_per_100"] / overall
    out["platform"] = [MODELS[mdl][1] for mdl in out.index]
    return out.sort_values("rate_per_100", ascending=False).reset_index().rename(columns={"index": "model"})


# --------------------------------------------------------------------------- #
# Refresh plan
# --------------------------------------------------------------------------- #
def refresh_plan(tickets: pd.DataFrame, inv: pd.DataFrame) -> pd.DataFrame:
    active = inv[inv["active"]].copy()
    since = SNAPSHOT - pd.Timedelta(days=365)
    hw = hardware_tickets(tickets, inv)
    hw12 = hw[hw["opened_at"] >= since].groupby("asset_id").size()
    active["hw_tickets_12m"] = active["asset_id"].map(hw12).fillna(0).astype(int)
    risk = rate_by_model(tickets, inv).set_index("model")["vs_fleet"]
    active["model_risk"] = active["model"].map(risk).fillna(1.0)

    expired = active["warranty_state"] == "expired"
    old = active["age_years"] >= 5
    troubled = (active["hw_tickets_12m"] >= 2) | (active["model_risk"] >= 2)
    now = expired & ((old & troubled) | (active["hw_tickets_12m"] >= 3))
    soon = ~now & (old | (expired & troubled) | (active["age_years"] >= 4))
    active["action"] = np.select([now, soon], ["replace_now", "next_12m"], "keep")
    active["priority_score"] = (active["age_years"] + 1.5 * active["hw_tickets_12m"]
                                + 2 * (active["model_risk"] - 1).clip(lower=0) + active["win10"].astype(int))
    repl = [REPLACEMENT[(t, p)] for t, p in zip(active["asset_type"], active["platform"])]
    active["replacement_model"] = repl
    active["replacement_cost_brl"] = [MODELS[r][5] for r in repl]
    order = {"replace_now": 0, "next_12m": 1, "keep": 2}
    return active.sort_values(["action", "priority_score"], key=lambda s: s.map(order) if s.name == "action" else -s)


@dataclass
class InventoryKPIs:
    active_devices: int
    avg_age: float
    out_of_warranty_pct: float
    older_than_4: int
    win10_active: int
    replace_now: int
    replace_now_budget: float
    next_12m: int
    next_12m_budget: float


def inventory_kpis(plan: pd.DataFrame) -> InventoryKPIs:
    now, soon = plan[plan["action"] == "replace_now"], plan[plan["action"] == "next_12m"]
    return InventoryKPIs(
        active_devices=len(plan),
        avg_age=float(plan["age_years"].mean()),
        out_of_warranty_pct=float((plan["warranty_state"] == "expired").mean() * 100),
        older_than_4=int((plan["age_years"] >= 4).sum()),
        win10_active=int(plan["win10"].sum()),
        replace_now=len(now),
        replace_now_budget=float(now["replacement_cost_brl"].sum()),
        next_12m=len(soon),
        next_12m_budget=float(soon["replacement_cost_brl"].sum()),
    )


def fleet_by_year(inv: pd.DataFrame) -> pd.DataFrame:
    act = inv[inv["active"]]
    return act.groupby(["purchase_year", "platform"]).size().unstack(fill_value=0).sort_index()


def warranty_calendar(inv: pd.DataFrame) -> pd.DataFrame:
    act = inv[inv["active"] & (inv["warranty_end"] > SNAPSHOT)
              & (inv["warranty_end"] <= SNAPSHOT + pd.DateOffset(months=12))]
    out = act.groupby(act["warranty_end"].dt.to_period("M").dt.to_timestamp()).size()
    months = pd.date_range((SNAPSHOT + pd.Timedelta(days=1)).normalize(), periods=12, freq="MS")
    return out.reindex(months, fill_value=0).rename_axis("month").reset_index(name="devices")


def inventory_findings(tickets: pd.DataFrame, inv: pd.DataFrame) -> dict:
    f: dict = {}
    age = rate_by_age(tickets, inv).set_index("age_band")
    young = age.loc[["0–1", "1–2", "2–3"]]
    young_rate = young["hw_tickets"].sum() / young["device_years"].sum() * 100
    f["age_effect"] = {"old_rate": float(age.loc["5+", "rate_per_100"]), "young_rate": float(young_rate),
                       "multiple": float(age.loc["5+", "rate_per_100"] / young_rate)}
    models = rate_by_model(tickets, inv)
    mdl = models.iloc[0]
    others = models.iloc[1:]
    others = others[[MODELS[x][0] == MODELS[mdl["model"]][0] for x in others["model"]]]
    peer = others.loc[(others["avg_age"] - mdl["avg_age"]).abs().idxmin()]
    f["worst_model"] = {"model": mdl["model"], "rate": float(mdl["rate_per_100"]), "multiple": float(mdl["vs_fleet"]),
                        "active": int(mdl["active_devices"]), "peer": peer["model"],
                        "peer_rate": float(peer["rate_per_100"]), "age": float(mdl["avg_age"])}
    plan = refresh_plan(tickets, inv)
    k = inventory_kpis(plan)
    f["refresh"] = {"now": k.replace_now, "budget": k.replace_now_budget, "next": k.next_12m,
                    "next_budget": k.next_12m_budget}
    f["win10"] = {"devices": k.win10_active, "days": int((SNAPSHOT - WIN10_EOL).days)}
    return f
