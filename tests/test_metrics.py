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
