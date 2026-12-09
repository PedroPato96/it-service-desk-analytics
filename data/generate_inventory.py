"""
Synthetic hardware inventory for Nimbus Logística S.A., linked to the tickets.

Builds three things:

  * employees.csv   ~1,750 people, with department and site
  * inventory.csv   every laptop/desktop the company has owned since 2019,
                    including devices already retired in a refresh
  * tickets.csv     gets two new columns: requester_id and asset_id
                    (the device the requester was using when the ticket opened)

The ticket columns produced by generate_data.py are not changed, so every
ticket metric stays the same. Assets use their own random stream.

Stories embedded in the data:

  * Hardware tickets grow with device age, sharply after year 4.
  * The Dell Latitude 5420 batch (2021-2022) has a battery/keyboard defect
    and generates far more hardware tickets than any other model.
  * The 2020-2021 remote-work purchase wave is now out of warranty, and only
    part of it was refreshed in 2025-2026.
  * Some Windows devices are still on Windows 10, which reached end of
    support on 2025-10-14.

Usage:
    python data/generate_inventory.py      # reads and updates data/*.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

try:  # works both as a module (tests) and as a script
    from data.generate_data import DEPARTMENTS, DEPT_W, END, SITES, SITE_W
except ImportError:  # pragma: no cover
    from generate_data import DEPARTMENTS, DEPT_W, END, SITES, SITE_W

DATA_DIR = Path(__file__).resolve().parent
N_EMPLOYEES = 1750
WARRANTY_MONTHS = 36
WIN10_EOL = pd.Timestamp("2025-10-14")

# model: (type, platform, manufacturer, buy_from, buy_to, price BRL, defect factor)
MODELS = {
    "Dell Latitude 5400":       ("Laptop", "Windows", "Dell",   "2019-01-01", "2020-06-30",  6200, 1.3),
    "Lenovo ThinkPad T490":     ("Laptop", "Windows", "Lenovo", "2019-01-01", "2020-09-30",  6500, 1.2),
    "Dell Latitude 5420":       ("Laptop", "Windows", "Dell",   "2020-10-01", "2022-06-30",  6800, 3.4),
    "Lenovo ThinkPad T14 Gen 2": ("Laptop", "Windows", "Lenovo", "2020-10-01", "2022-12-31",  7000, 1.0),
    "Dell Latitude 5440":       ("Laptop", "Windows", "Dell",   "2023-01-01", "2024-12-31",  7200, 0.9),
    "Lenovo ThinkPad T14 Gen 4": ("Laptop", "Windows", "Lenovo", "2023-01-01", "2024-12-31",  7500, 0.9),
    "Dell Latitude 5450":       ("Laptop", "Windows", "Dell",   "2025-01-01", "2026-11-30",  7600, 0.9),
    "MacBook Air M1":           ("Laptop", "macOS",   "Apple",  "2020-11-15", "2022-06-30",  8500, 0.7),
    "MacBook Air M2":           ("Laptop", "macOS",   "Apple",  "2022-07-01", "2024-03-31",  9500, 0.7),
    "MacBook Air M3":           ("Laptop", "macOS",   "Apple",  "2024-04-01", "2026-11-30", 10500, 0.7),
    "MacBook Pro 14 M3":        ("Laptop", "macOS",   "Apple",  "2023-11-15", "2026-11-30", 16000, 0.7),
    "Dell OptiPlex 7090":       ("Desktop", "Windows", "Dell",  "2019-01-01", "2022-12-31",  4500, 0.8),
    "Dell OptiPlex 7010":       ("Desktop", "Windows", "Dell",  "2023-01-01", "2026-11-30",  4800, 0.8),
}
# standard replacement per platform/type (used for the refresh budget)
REPLACEMENT = {("Laptop", "macOS"): "MacBook Air M3", ("Laptop", "Windows"): "Dell Latitude 5450",
               ("Desktop", "Windows"): "Dell OptiPlex 7010"}

MAC_SHARE = {"Marketing": 0.75, "IT": 0.55, "Sales": 0.40, "Legal": 0.35, "HR": 0.30,
             "Finance": 0.15, "Procurement": 0.10, "Operations": 0.08, "Logistics": 0.05}
DESKTOP_SHARE = {"Operations": 0.20, "Logistics": 0.25}


def _pick_model(platform: str, kind: str, when: pd.Timestamp, dept: str, rng) -> str:
    options = [m for m, (t, p, _, a, b, _, _) in MODELS.items()
               if t == kind and p == platform and pd.Timestamp(a) <= when <= pd.Timestamp(b)]
    if not options:  # fall back to the closest model of that platform/type
        options = [m for m, v in MODELS.items() if v[0] == kind and v[1] == platform]
        options = [min(options, key=lambda m: abs((pd.Timestamp(MODELS[m][3]) - when).days))]
    if "MacBook Pro 14 M3" in options and dept not in ("Marketing", "IT"):
        options.remove("MacBook Pro 14 M3")
    return options[rng.integers(len(options))]


def _first_purchase_date(rng) -> pd.Timestamp:
    # big remote-work wave in 2020-2021, steady buying otherwise
    r = rng.random()
    if r < 0.22:
        lo, hi = "2019-01-01", "2020-03-31"
    elif r < 0.70:
        lo, hi = "2020-04-01", "2021-12-31"
    elif r < 0.85:
        lo, hi = "2022-01-01", "2023-12-31"
    else:
        lo, hi = "2024-01-01", "2026-09-30"
    lo, hi = pd.Timestamp(lo), pd.Timestamp(hi)
    return lo + pd.Timedelta(days=int(rng.integers(0, (hi - lo).days)))


def build(tickets: pd.DataFrame, seed: int = 4242):
    rng = np.random.default_rng(seed)

    # ---------------- employees ----------------
    emp = pd.DataFrame({
        "employee_id": [f"EMP{i:04d}" for i in range(1, N_EMPLOYEES + 1)],
        "department": rng.choice(DEPARTMENTS, size=N_EMPLOYEES, p=DEPT_W),
        "site": rng.choice(SITES, size=N_EMPLOYEES, p=SITE_W),
    })

    # ---------------- devices (with refresh history) ----------------
    devices = []
    n_asset = 0
    for e in emp.itertuples():
        kind = "Desktop" if rng.random() < DESKTOP_SHARE.get(e.department, 0) else "Laptop"
        platform = "macOS" if (kind == "Laptop" and rng.random() < MAC_SHARE[e.department]) else "Windows"
        when = _first_purchase_date(rng)
        while True:
            model = _pick_model(platform, kind, when, e.department, rng)
            n_asset += 1
            prefix = "NB" if kind == "Laptop" else "DT"
            dev = {"asset_id": f"{prefix}-{n_asset:05d}", "asset_type": kind, "platform": platform,
                   "manufacturer": MODELS[model][2], "model": model, "purchase_date": when.normalize(),
                   "warranty_end": (when + pd.DateOffset(months=WARRANTY_MONTHS)).normalize(),
                   "purchase_cost_brl": MODELS[model][5], "assigned_to": e.employee_id,
                   "department": e.department, "site": e.site, "retired_date": pd.NaT}
            devices.append(dev)
            # refresh policy: from 2025 the company refreshes some devices older than ~4.5 years,
            # limited by budget (Macs and older batches first)
            age_at_2025 = (pd.Timestamp("2025-01-01") - when).days / 365.25
            refresh_p = 0.0
            if age_at_2025 >= 5:
                refresh_p = 0.72
            elif age_at_2025 >= 4:
                refresh_p = 0.40
            elif age_at_2025 >= 3:
                refresh_p = 0.12
            if platform == "macOS":
                refresh_p *= 1.2
            if model == "Dell Latitude 5420":
                refresh_p *= 0.6  # defect not identified yet: no extra priority
            if refresh_p and rng.random() < refresh_p:
                new_when = pd.Timestamp("2025-01-15") + pd.Timedelta(days=int(rng.integers(0, 640)))
                if new_when < END:
                    dev["retired_date"] = new_when.normalize()
                    when = new_when
                    continue
            break

    inv = pd.DataFrame(devices)

    # spare / loaner pool (in stock), bought along the years
    spares = []
    for _ in range(110):
        n_asset += 1
        platform = "macOS" if rng.random() < 0.3 else "Windows"
        when = pd.Timestamp("2021-01-01") + pd.Timedelta(days=int(rng.integers(0, 2100)))
        model = _pick_model(platform, "Laptop", min(when, END), "IT", rng)
        spares.append({"asset_id": f"NB-{n_asset:05d}", "asset_type": "Laptop", "platform": platform,
                       "manufacturer": MODELS[model][2], "model": model, "purchase_date": when.normalize(),
                       "warranty_end": (when + pd.DateOffset(months=WARRANTY_MONTHS)).normalize(),
                       "purchase_cost_brl": MODELS[model][5], "assigned_to": None,
                       "department": "IT", "site": rng.choice(SITES[:4]), "retired_date": pd.NaT})
    inv = pd.concat([inv, pd.DataFrame(spares)], ignore_index=True)
    inv = inv[inv["purchase_date"] <= END].reset_index(drop=True)

    # status and OS at snapshot
    status = np.where(inv["retired_date"].notna(), "Retired",
                      np.where(inv["assigned_to"].isna(), "In stock", "In use")).astype(object)
    in_repair = (status == "In use") & (rng.random(len(inv)) < 0.012)
    status[in_repair] = "In repair"
    inv["status"] = status

    os_version = []
    for d in inv.itertuples():
        if d.platform == "macOS":
            age = (END - d.purchase_date).days / 365.25
            os_version.append(rng.choice(["macOS 26", "macOS 15", "macOS 14"],
                                         p=[0.78, 0.17, 0.05] if age < 4 else [0.55, 0.30, 0.15]))
        else:
            old = d.purchase_date < pd.Timestamp("2021-01-01")
            p10 = 0.32 if old else (0.08 if d.purchase_date < pd.Timestamp("2023-01-01") else 0.0)
            os_version.append("Windows 10 22H2" if rng.random() < p10
                              else rng.choice(["Windows 11 24H2", "Windows 11 25H2"], p=[0.6, 0.4]))
    inv["os_version"] = os_version
    inv.loc[inv["status"] == "Retired", "os_version"] = None

    # ---------------- link tickets to requester + device ----------------
    tickets = tickets.copy()
    by_group = {k: g["employee_id"].to_numpy() for k, g in emp.groupby(["department", "site"])}
    by_dept = {k: g["employee_id"].to_numpy() for k, g in emp.groupby("department")}
    assigned = inv[inv["assigned_to"].notna()].sort_values("purchase_date")
    dev_by_emp: dict[str, list[dict]] = {}
    for d in assigned.to_dict("records"):
        dev_by_emp.setdefault(d["assigned_to"], []).append(d)

    def device_at(emp_id: str, ts: pd.Timestamp):
        found = None
        for d in dev_by_emp.get(emp_id, []):
            if d["purchase_date"] <= ts and (pd.isna(d["retired_date"]) or d["retired_date"] > ts):
                found = d
        return found

    def hw_weight(d, ts) -> float:
        if d is None:
            return 1.0
        age = max(0.0, (ts - d["purchase_date"]).days / 365.25)
        age_factor = 1 + 0.35 * max(0.0, age - 2) ** 1.6
        return age_factor * MODELS[d["model"]][6]

    req_ids, asset_ids = [], []
    for t in tickets.itertuples():
        pool = by_group.get((t.requester_department, t.site))
        if pool is None or len(pool) == 0:
            pool = by_dept[t.requester_department]
        cand = pool if len(pool) <= 12 else rng.choice(pool, size=12, replace=False)
        devs = [device_at(c, t.opened_at) for c in cand]
        if t.category in ("Hardware",):
            w = np.array([hw_weight(d, t.opened_at) for d in devs])
        elif t.category in ("Software", "Printing"):
            w = np.array([0.3 + 0.7 * hw_weight(d, t.opened_at) ** 0.4 for d in devs])
        else:
            w = np.ones(len(cand))
        has_dev = np.array([d is not None for d in devs])
        if has_dev.any():
            w = np.where(has_dev, w, 0.0)
        i = rng.choice(len(cand), p=w / w.sum())
        req_ids.append(cand[i])
        asset_ids.append(devs[i]["asset_id"] if devs[i] is not None else None)
    tickets["requester_id"] = req_ids
    tickets["asset_id"] = asset_ids

    cols = ["asset_id", "asset_type", "platform", "manufacturer", "model", "os_version", "status",
            "purchase_date", "warranty_end", "retired_date", "purchase_cost_brl", "assigned_to",
            "department", "site"]
    return emp, inv[cols], tickets


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=4242)
    args = ap.parse_args()
    t_path = DATA_DIR / "tickets.csv"
    tickets = pd.read_csv(t_path, parse_dates=["opened_at", "first_response_at", "resolved_at"])
    tickets = tickets.drop(columns=["requester_id", "asset_id"], errors="ignore")
    emp, inv, tickets = build(tickets, args.seed)
    emp.to_csv(DATA_DIR / "employees.csv", index=False)
    inv.to_csv(DATA_DIR / "inventory.csv", index=False)
    tickets["csat_score"] = tickets["csat_score"].astype("Int64")
    tickets.to_csv(t_path, index=False)
    print(f"{len(emp):,} employees, {len(inv):,} devices, {tickets['asset_id'].notna().sum():,} tickets linked")


if __name__ == "__main__":
    main()
