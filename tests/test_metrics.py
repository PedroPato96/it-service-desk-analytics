"""Sanity tests for the metrics layer. Run with: pytest -q"""

import pandas as pd
import pytest

from data.generate_data import generate
from src import metrics as m
from src.i18n import LANGUAGES, TEXT, VALUES


@pytest.fixture(scope="module")
def df(tmp_path_factory):
    path = tmp_path_factory.mktemp("data") / "tickets.csv"
    raw = generate(seed=42)
    raw["csat_score"] = raw["csat_score"].astype("Int64")
    raw.to_csv(path, index=False)
    return m.load_data(path)


def test_generator_is_reproducible():
    a, b = generate(seed=1), generate(seed=1)
    pd.testing.assert_frame_equal(a, b)


def test_timestamps_are_consistent(df):
    closed = df[~df["is_open"]]
    assert (closed["resolved_at"] >= closed["first_response_at"]).all()
    assert (df["first_response_at"].dropna() >= df.loc[df["first_response_at"].notna(), "opened_at"]).all()


def test_kpis_are_in_range(df):
    k = m.kpis(df)
    assert k.tickets == len(df)
    for pct in (k.sla_resolution_pct, k.sla_response_pct, k.fcr_pct, k.escalation_pct, k.reopen_pct):
        assert 0 <= pct <= 100
    assert 1 <= k.csat_avg <= 5


def test_filters(df):
    sub = m.apply_filters(df, "2026-03-01", "2026-03-31", categories=["Network"])
    assert set(sub["category"]) == {"Network"}
    assert sub["opened_at"].min() >= pd.Timestamp("2026-03-01")
    assert sub["opened_at"].max() < pd.Timestamp("2026-04-01")


def test_backlog_matches_open_tickets_at_snapshot(df):
    bl = m.backlog_daily(df)
    assert bl.iloc[-1]["open_tickets"] == df["is_open"].sum()


def test_embedded_stories_are_found(df):
    f = m.key_findings(df)
    assert f["worst_category"]["category"] == "ERP"
    assert f["peak_day"]["weekday"] == 0  # Monday
    assert f["spike_week"]["top_category"] == "Network"
    assert f["overloaded_agent"]["agent"] == "Marcos Teixeira"
    assert f["worst_month"]["month"].quarter == 3 and f["worst_month"]["month"].year == 2026


def test_every_text_has_all_languages():
    for key, entry in TEXT.items():
        assert set(LANGUAGES) <= set(entry), key
    for kind, values in VALUES.items():
        for value, entry in values.items():
            assert set(LANGUAGES) <= set(entry), (kind, value)


# --------------------------------------------------------------------------- #
# Hardware inventory
# --------------------------------------------------------------------------- #
from data.generate_inventory import build as build_inventory  # noqa: E402
from src import inventory as iv  # noqa: E402


@pytest.fixture(scope="module")
def inv_data(tmp_path_factory):
    raw = generate(seed=42)
    emp, inv, tickets = build_inventory(raw)
    folder = tmp_path_factory.mktemp("inv")
    inv.to_csv(folder / "inventory.csv", index=False)
    tickets["csat_score"] = tickets["csat_score"].astype("Int64")
    tickets.to_csv(folder / "tickets.csv", index=False)
    return raw, m.load_data(folder / "tickets.csv"), iv.load_inventory(folder / "inventory.csv")


def test_inventory_does_not_change_ticket_columns(inv_data):
    raw, tickets, _ = inv_data
    pd.testing.assert_series_equal(raw["category"], tickets["category"], check_names=False)
    assert tickets["sla_resolution_breached"].sum() == raw["sla_resolution_breached"].sum()


def test_every_ticket_points_to_a_device_in_use_at_that_time(inv_data):
    _, tickets, inv = inv_data
    assert tickets["asset_id"].notna().all()
    j = tickets.merge(inv, on="asset_id", how="left")
    assert (j["purchase_date"] <= j["opened_at"]).all()
    assert (j["retired_date"].isna() | (j["retired_date"] > j["opened_at"])).all()


def test_hardware_tickets_grow_with_age(inv_data):
    _, tickets, inv = inv_data
    rates = iv.rate_by_age(tickets, inv)["rate_per_100"].to_numpy()
    assert rates[-1] > 3 * rates[:3].mean()


def test_inventory_findings(inv_data):
    _, tickets, inv = inv_data
    f = iv.inventory_findings(tickets, inv)
    assert f["worst_model"]["model"] == "Dell Latitude 5420"
    assert f["win10"]["devices"] > 0
    plan = iv.refresh_plan(tickets, inv)
    assert set(plan["action"]) <= {"replace_now", "next_12m", "keep"}
    now = plan[plan["action"] == "replace_now"]
    assert f["refresh"]["budget"] == now["replacement_cost_brl"].sum()
    assert (now["warranty_state"] == "expired").all()
