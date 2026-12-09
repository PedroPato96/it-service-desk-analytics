"""
IT Service Desk Analytics: Streamlit dashboard (PT / EN / JA).

Run:  streamlit run app.py
"""

from __future__ import annotations

import math

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from src import inventory as iv
from src import metrics as m
from src import ui
from src.i18n import LANGUAGES, WEEKDAY_NAMES, WEEKDAY_SHORT, fmt_date, fmt_month, t, tv

st.set_page_config(page_title="IT Service Desk Analytics", layout="wide")
st.markdown(ui.CSS, unsafe_allow_html=True)
ui.register_plotly_template()

SLA_TARGET = 85  # internal goal for resolution-SLA compliance (%)


@st.cache_data(show_spinner=False)
def get_data(mtime: float) -> pd.DataFrame:  # mtime in the key: reload when the CSV changes
    return m.load_data()


@st.cache_data(show_spinner=False)
def get_inventory(mtime: float) -> pd.DataFrame:
    return iv.load_inventory()


df_all = get_data(m.DATA_PATH.stat().st_mtime)
inv_all = get_inventory((iv.DATA_DIR / "inventory.csv").stat().st_mtime)

# --------------------------------------------------------------------------- #
# Sidebar
# --------------------------------------------------------------------------- #
with st.sidebar:
    lang = st.selectbox("Idioma / Language / 言語", options=list(LANGUAGES),
                        format_func=LANGUAGES.get, key="lang")
    st.header(t("filters", lang))

    min_d, max_d = df_all["opened_at"].min().date(), df_all["opened_at"].max().date()
    period = st.date_input(t("period", lang), value=(min_d, max_d), min_value=min_d, max_value=max_d)
    start, end = (period if isinstance(period, (list, tuple)) and len(period) == 2 else (min_d, max_d))

    def multiselect(label_key: str, col: str, kind: str):
        opts = sorted(df_all[col].unique())
        return st.multiselect(t(label_key, lang), opts, format_func=lambda v: tv(kind, v, lang),
                              placeholder=t("all", lang))

    sel_cat = multiselect("category", "category", "category")
    sel_pri = multiselect("priority", "priority", "priority")
    sel_team = multiselect("team", "assigned_team", "team")
    sel_ch = multiselect("channel", "channel", "channel")

    df = m.apply_filters(df_all, start, end, sel_cat, sel_pri, sel_team, sel_ch)
    st.divider()
    st.caption(t("synthetic_note", lang))

# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
H = t("hours_short", lang)
DEC = {"decimal": ",", "thousands": "."} if lang == "pt" else {"decimal": ".", "thousands": ","}


def html(s: str) -> None:
    st.markdown(s, unsafe_allow_html=True)


def section(title_key: str, note_key: str | None = None) -> None:
    html(ui.section(t(title_key, lang), t(note_key, lang) if note_key else None))


def chart(fig: go.Figure, height: int = 380) -> None:
    fig.update_layout(height=height)
    st.plotly_chart(fig, use_container_width=True, theme=None, config={"displaylogo": False})


def label_values(frame: pd.DataFrame, col: str, kind: str) -> pd.DataFrame:
    out = frame.copy()
    out[col] = out[col].map(lambda v: tv(kind, v, lang))
    return out


def month_axis(frame: pd.DataFrame) -> list[str]:
    return [fmt_month(x, lang) for x in frame["month"]]


def sla_text_color(v) -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return ""
    return f"color: {dict(ok=ui.GREEN, warn=ui.AMBER, bad=ui.RED)[ui.sla_status(v, SLA_TARGET)]}"


def table(frame: pd.DataFrame, sla_cols=(), formats=None, amber_above: dict | None = None) -> None:
    fmt = {c: "{:,.1f}" for c in frame.select_dtypes("number").columns}
    fmt.update(formats or {})
    sty = frame.style.format(fmt, na_rep="–", **DEC)
    for c in sla_cols:
        sty = sty.map(sla_text_color, subset=[c])
    for c, limit in (amber_above or {}).items():
        sty = sty.map(lambda v, lim=limit: f"color: {ui.AMBER}; font-weight: 600" if v > lim else "", subset=[c])
    st.dataframe(sty, hide_index=True, use_container_width=True)


# --------------------------------------------------------------------------- #
# Header
# --------------------------------------------------------------------------- #
html(ui.topbar(
    t("page_title", lang), t("subtitle", lang), t("snapshot_label", lang),
    m.SNAPSHOT.strftime("%Y-%m-%d %H:%M"),
    ui.localize_numbers(t("tickets_selected", lang, n=len(df)), lang),
))

if df.empty:
    st.warning(t("no_data", lang))
    st.stop()

tabs = st.tabs([t(k, lang) for k in
                ("tab_overview", "tab_sla", "tab_demand", "tab_team", "tab_inventory", "tab_csat", "tab_insights",
                 "tab_data")])

# --------------------------------------------------------------------------- #
# 1. Overview
# --------------------------------------------------------------------------- #
with tabs[0]:
    k = m.kpis(df)
    prev = m.delta_vs_previous(df_all, df, start, end)

    def delta(attr: str, unit: str = "", digits: int = 1, higher_is_better: bool | None = True):
        """Returns (text, tone) comparing with the previous period."""
        if prev is None:
            return None, ""
        cur, p = getattr(k, attr), getattr(prev, attr)
        if any(isinstance(v, float) and math.isnan(v) for v in (cur, p)):
            return None, ""
        diff = cur - p
        arrow = "▲" if diff > 0 else ("▼" if diff < 0 else "■")
        tone = "" if higher_is_better is None or diff == 0 else (
            "good" if (diff > 0) == higher_is_better else "bad")
        return f"{arrow} {ui.num(abs(diff), digits, lang)}{unit}", tone

    def cell(label_key, value, unit="", attr=None, d_unit="", digits=1, hib=True, status=""):
        d, tone = delta(attr, d_unit, digits, hib) if attr else (None, "")
        return ui.kpi_cell(t(label_key, lang), value, unit, d, tone, status)

    html(ui.board([
        cell("kpi_tickets", ui.num(k.tickets, 0, lang), attr="tickets", digits=0, hib=None),
        cell("kpi_sla_res", ui.num(k.sla_resolution_pct, 1, lang), "%", "sla_resolution_pct", " pp",
             status=ui.sla_status(k.sla_resolution_pct, SLA_TARGET)),
        cell("kpi_sla_resp", ui.num(k.sla_response_pct, 1, lang), "%", "sla_response_pct", " pp",
             status=ui.sla_status(k.sla_response_pct, SLA_TARGET)),
        cell("kpi_median_res", ui.num(k.median_resolution_h, 1, lang), H, "median_resolution_h", f" {H}", hib=False),
        cell("kpi_csat", ui.num(k.csat_avg, 2, lang), "/ 5", "csat_avg", "", 2),
        cell("kpi_fcr", ui.num(k.fcr_pct, 1, lang), "%", "fcr_pct", " pp"),
        cell("kpi_escalation", ui.num(k.escalation_pct, 1, lang), "%", "escalation_pct", " pp", hib=False),
        cell("kpi_reopen", ui.num(k.reopen_pct, 1, lang), "%", "reopen_pct", " pp", hib=False),
        cell("kpi_p90", ui.num(k.p90_resolution_h, 0, lang), H, "p90_resolution_h", f" {H}", 0, hib=False),
        cell("kpi_backlog", ui.num(k.open_backlog, 0, lang)),
    ]))
    html(f'<div class="board-note">{t("board_note", lang)}</div>')

    section("monthly_volume_sla", "note_monthly")
    trend = m.monthly_trend(df)
    x = month_axis(trend)
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_bar(x=x, y=trend["tickets"], name=t("tickets", lang), marker_color="#33536B",
                marker_line_width=0, secondary_y=False)
    fig.add_scatter(x=x, y=trend["sla_resolution_pct"], name=t("sla_res_pct", lang), mode="lines+markers",
                    line=dict(color=ui.AMBER, width=2.5), marker=dict(size=6), secondary_y=True)
    fig.add_scatter(x=x, y=[SLA_TARGET] * len(trend), name=f"{t('target', lang)} {SLA_TARGET}%", mode="lines",
                    line=dict(color=ui.MUTED, dash="dot", width=1), hoverinfo="skip", secondary_y=True)
    fig.update_yaxes(title_text=t("tickets", lang), secondary_y=False)
    fig.update_yaxes(title_text=t("sla_res_pct", lang), range=[0, 100], tickmode="linear", tick0=0, dtick=20,
                     secondary_y=True, showgrid=False)
    fig.update_layout(bargap=0.25, margin=dict(r=64))
    chart(fig, 400)

    section("backlog_title", "note_backlog")
    bl = m.backlog_daily(df)
    bl = bl[(bl["date"] >= pd.Timestamp(start)) & (bl["date"] <= pd.Timestamp(end))].copy()
    bl["rolling"] = bl["open_tickets"].rolling(7, min_periods=1).mean()
    fig = go.Figure()
    fig.add_scatter(x=bl["date"], y=bl["open_tickets"], name=t("open_tickets", lang),
                    line=dict(color="#3E5A70", width=1), fill="tozeroy", fillcolor="rgba(111,168,220,0.08)")
    fig.add_scatter(x=bl["date"], y=bl["rolling"], name=t("rolling_7d", lang), line=dict(color=ui.STEEL, width=2.5))
    fig.update_layout(yaxis_title=t("open_tickets", lang))
    chart(fig, 320)

# --------------------------------------------------------------------------- #
# 2. SLA
# --------------------------------------------------------------------------- #
with tabs[1]:
    left, right = st.columns([1, 1], gap="large")
    with left:
        section("sla_by_priority")
        spp = m.sla_by_priority(df)
        fig = go.Figure()
        fig.add_bar(x=spp["priority"], y=spp["sla_response_pct"], name=t("sla_resp_pct", lang),
                    marker_color="#3E5A70")
        fig.add_bar(x=spp["priority"], y=spp["sla_resolution_pct"], name=t("sla_res_pct", lang),
                    marker_color=ui.STEEL)
        fig.add_hline(y=SLA_TARGET, line_dash="dot", line_color=ui.MUTED, line_width=1)
        fig.update_layout(barmode="group", yaxis_range=[0, 100], bargap=0.3)
        chart(fig, 300)
        sp = spp.rename(columns={
            "priority": t("priority", lang), "tickets": t("col_tickets", lang),
            "target_h": t("col_target_h", lang), "median_resolution_h": t("col_median_h", lang),
            "sla_response_pct": t("col_sla_resp", lang), "sla_resolution_pct": t("col_sla_res", lang)})
        table(sp, sla_cols=[t("col_sla_resp", lang), t("col_sla_res", lang)],
              formats={t("col_tickets", lang): "{:,.0f}", t("col_target_h", lang): "{:,.0f}"})

    with right:
        section("sla_by_category", "note_sla_cat")
        cat = label_values(m.by_dimension(df, "category"), "category", "category").sort_values("sla_resolution_pct")
        colors = [ui.RED if v < SLA_TARGET else ui.GREEN for v in cat["sla_resolution_pct"]]
        fig = go.Figure(go.Bar(x=cat["sla_resolution_pct"], y=cat["category"], orientation="h",
                               marker_color=colors, text=[ui.num(v, 0, lang) + "%" for v in cat["sla_resolution_pct"]],
                               textposition="outside", textfont=dict(color=ui.TEXT)))
        fig.add_vline(x=SLA_TARGET, line_dash="dot", line_color=ui.MUTED, line_width=1)
        fig.update_layout(xaxis_range=[0, 108], xaxis_title=t("sla_res_pct", lang), bargap=0.35)
        chart(fig, 410)

    section("resolution_dist", "note_resolution")
    closed = df[~df["is_open"] & (df["resolution_h"] > 0)]
    fig = px.box(label_values(closed, "category", "category"), x="resolution_h", y="category", color="priority",
                 category_orders={"priority": m.PRIORITIES}, log_x=True, points=False,
                 color_discrete_sequence=[ui.RED, ui.AMBER, ui.STEEL, "#7E8C99"],
                 labels={"resolution_h": t("resolution_hours", lang), "category": "", "priority": t("priority", lang)})
    fig.update_traces(line_width=1.2)
    chart(fig, 520)

# --------------------------------------------------------------------------- #
# 3. Demand
# --------------------------------------------------------------------------- #
with tabs[2]:
    section("heatmap_title", "note_heatmap")
    hm = m.weekday_hour_heatmap(df)
    fig = px.imshow(hm.values, x=[f"{h:02d}" for h in hm.columns], y=WEEKDAY_SHORT[lang],
                    color_continuous_scale=ui.HEAT_SCALE, aspect="auto",
                    labels=dict(x=t("hour", lang), y="", color=t("tickets", lang)))
    fig.update_traces(xgap=2, ygap=2)
    fig.update_xaxes(showgrid=False, side="bottom")
    fig.update_yaxes(showgrid=False)
    chart(fig, 320)

    section("category_trend")
    ct = df.groupby(["month", "category"]).size().reset_index(name="tickets").sort_values("month")
    ct["month_label"] = ct["month"].map(lambda v: fmt_month(v, lang))
    colors = {tv("category", c, lang): col for c, col in ui.CATEGORY_COLORS.items()}
    ct = label_values(ct, "category", "category")
    fig = px.bar(ct, x="month_label", y="tickets", color="category", color_discrete_map=colors,
                 labels={"month_label": "", "tickets": t("tickets", lang), "category": ""})
    fig.update_traces(marker_line_width=0)
    fig.update_layout(barmode="stack", bargap=0.2)
    chart(fig, 420)

    c1, c2, c3 = st.columns(3, gap="large")
    with c1:
        section("by_channel")
        ch = df["channel"].value_counts().sort_values()
        fig = go.Figure(go.Bar(x=ch.values, y=[tv("channel", v, lang) for v in ch.index], orientation="h",
                               marker_color=ui.STEEL))
        chart(fig, 300)
    with c2:
        section("by_department")
        dp = df["requester_department"].value_counts().sort_values()
        fig = go.Figure(go.Bar(x=dp.values, y=[tv("department", v, lang) for v in dp.index], orientation="h",
                               marker_color=ui.STEEL))
        chart(fig, 300)
    with c3:
        section("by_site")
        si = df["site"].value_counts().sort_values()
        fig = go.Figure(go.Bar(x=si.values, y=[tv("site", v, lang) for v in si.index], orientation="h",
                               marker_color=ui.STEEL))
        chart(fig, 300)

    section("category_table")
    tbl = label_values(m.by_dimension(df, "category"), "category", "category").rename(columns={
        "category": t("category", lang), "tickets": t("col_tickets", lang), "share_pct": t("col_share", lang),
        "sla_resolution_pct": t("col_sla_res", lang), "median_resolution_h": t("col_median_h", lang),
        "escalation_pct": t("col_escalation", lang), "avg_reassignments": t("col_reassign", lang),
        "reopen_pct": t("col_reopen", lang), "csat_avg": t("col_csat", lang)})
    table(tbl, sla_cols=[t("col_sla_res", lang)],
          formats={t("col_tickets", lang): "{:,.0f}", t("col_csat", lang): "{:.2f}"})

# --------------------------------------------------------------------------- #
# 4. Team
# --------------------------------------------------------------------------- #
with tabs[3]:
    section("agent_load", "load_index_help")
    ag = m.agent_table(df)
    ag_plot = ag.sort_values("tickets_per_month")
    fig = go.Figure(go.Bar(
        x=ag_plot["tickets_per_month"], y=ag_plot["assigned_agent"], orientation="h",
        marker_color=[ui.TEAM_COLORS.get(tm, ui.MUTED) for tm in ag_plot["assigned_team"]],
        customdata=[[tv("team", tm, lang), li] for tm, li in zip(ag_plot["assigned_team"], ag_plot["load_index"])],
        hovertemplate="%{y}<br>%{customdata[0]}<br>" + t("col_per_month", lang) + ": %{x:.1f}<br>"
                      + t("col_load", lang) + ": %{customdata[1]:.2f}<extra></extra>"))
    fig.update_layout(xaxis_title=t("col_per_month", lang), bargap=0.3)
    chart(fig, 540)
    html(ui.legend([(tv("team", tm, lang), c) for tm, c in ui.TEAM_COLORS.items()]))

    section("agent_table")
    tbl = ag.copy()
    tbl["assigned_team"] = tbl["assigned_team"].map(lambda v: tv("team", v, lang))
    tbl = tbl.rename(columns={
        "assigned_team": t("team", lang), "assigned_agent": t("agent", lang), "tickets": t("col_tickets", lang),
        "tickets_per_month": t("col_per_month", lang), "sla_resolution_pct": t("col_sla_res", lang),
        "median_resolution_h": t("col_median_h", lang), "csat_avg": t("col_csat", lang),
        "reopen_pct": t("col_reopen", lang), "load_index": t("col_load", lang)})
    table(tbl, sla_cols=[t("col_sla_res", lang)],
          formats={t("col_tickets", lang): "{:,.0f}", t("col_load", lang): "{:.2f}", t("col_csat", lang): "{:.2f}"},
          amber_above={t("col_load", lang): 1.25})

# --------------------------------------------------------------------------- #
# 5. Inventory
# --------------------------------------------------------------------------- #
with tabs[4]:
    html(f'<p class="sec-note" style="margin-top:1rem">{t("inv_intro", lang)}</p>')
    plan = iv.refresh_plan(df_all, inv_all)
    ik = iv.inventory_kpis(plan)
    yrs = t("years_short", lang)
    html(ui.board([
        ui.kpi_cell(t("inv_active", lang), ui.num(ik.active_devices, 0, lang)),
        ui.kpi_cell(t("inv_avg_age", lang), ui.num(ik.avg_age, 1, lang), yrs),
        ui.kpi_cell(t("inv_oow", lang), ui.num(ik.out_of_warranty_pct, 1, lang), "%",
                    status="bad" if ik.out_of_warranty_pct > 40 else "warn"),
        ui.kpi_cell(t("inv_old4", lang), ui.num(ik.older_than_4, 0, lang)),
        ui.kpi_cell(t("inv_win10", lang), ui.num(ik.win10_active, 0, lang), status="bad" if ik.win10_active else "ok"),
        ui.kpi_cell(t("inv_replace_now", lang), ui.num(ik.replace_now, 0, lang), status="bad"),
        ui.kpi_cell(t("inv_budget_now", lang), ui.money(ik.replace_now_budget, lang)),
        ui.kpi_cell(t("inv_next", lang), ui.num(ik.next_12m, 0, lang), status="warn"),
        ui.kpi_cell(t("inv_budget_next", lang), ui.money(ik.next_12m_budget, lang)),
        ui.kpi_cell(t("inv_hw_tickets", lang), ui.num(int((df_all["category"] == "Hardware").sum()), 0, lang)),
    ]))
    html(f'<div class="board-note">{t("inv_board_note", lang)}</div>')

    fi = iv.inventory_findings(df_all, inv_all)
    rows = [
        ("high", t("sev_high", lang), t("ins_worst_model", lang, model=fi["worst_model"]["model"],
                                        rate=fi["worst_model"]["rate"], multiple=fi["worst_model"]["multiple"],
                                        peer=fi["worst_model"]["peer"], peer_rate=fi["worst_model"]["peer_rate"],
                                        active=fi["worst_model"]["active"])),
        ("high", t("sev_high", lang), t("ins_win10", lang, devices=fi["win10"]["devices"], days=fi["win10"]["days"])),
        ("medium", t("sev_medium", lang), t("ins_age_effect", lang, multiple=fi["age_effect"]["multiple"],
                                            old=fi["age_effect"]["old_rate"], young=fi["age_effect"]["young_rate"])),
        ("medium", t("sev_medium", lang), t("ins_refresh", lang, now=fi["refresh"]["now"],
                                            budget=ui.money(fi["refresh"]["budget"], lang),
                                            next=fi["refresh"]["next"],
                                            next_budget=ui.money(fi["refresh"]["next_budget"], lang))),
    ]
    section("inv_findings")
    html(ui.findings_log([(sev, lab, ui.localize_numbers(txt, lang) if "R$" not in txt else txt)
                          for sev, lab, txt in rows]))

    left, right = st.columns(2, gap="large")
    with left:
        section("inv_age_title", "inv_age_note")
        ra = iv.rate_by_age(df_all, inv_all)
        top = ra["rate_per_100"].max()
        fig = go.Figure(go.Bar(
            x=ra["age_band"], y=ra["rate_per_100"],
            marker_color=[ui.RED if v == top else (ui.AMBER if v > 30 else ui.STEEL) for v in ra["rate_per_100"]],
            text=[ui.num(v, 0, lang) for v in ra["rate_per_100"]], textposition="outside",
            textfont=dict(color=ui.TEXT),
            customdata=ra[["hw_tickets", "device_years"]].to_numpy(),
            hovertemplate="%{x}<br>%{y:.1f}<br>%{customdata[0]:.0f} / %{customdata[1]:.0f}<extra></extra>"))
        fig.update_layout(xaxis_title=t("inv_age_axis", lang), yaxis_title=t("inv_rate_axis", lang), bargap=0.3,
                          yaxis_range=[0, top * 1.18])
        chart(fig, 380)
    with right:
        section("inv_model_title", "inv_model_note")
        rm = iv.rate_by_model(df_all, inv_all).sort_values("rate_per_100")
        fig = go.Figure(go.Bar(
            x=rm["rate_per_100"], y=rm["model"], orientation="h",
            marker_color=[ui.RED if v >= 2 else (ui.AMBER if v >= 1.4 else ui.STEEL) for v in rm["vs_fleet"]],
            text=[f"{ui.num(r, 0, lang)}  ({ui.num(a, 0, lang)})" for r, a in zip(rm["rate_per_100"], rm["active_devices"])],
            textposition="outside", textfont=dict(color=ui.MUTED, size=11)))
        fig.update_layout(xaxis_title=t("inv_rate_axis", lang), bargap=0.3,
                          xaxis_range=[0, rm["rate_per_100"].max() * 1.3])
        chart(fig, 420)

    left, right = st.columns(2, gap="large")
    with left:
        section("inv_fleet_title", "inv_fleet_note")
        fy = iv.fleet_by_year(inv_all)
        fig = go.Figure()
        for plat, col in (("Windows", ui.STEEL), ("macOS", "#A98BD9")):
            if plat in fy:
                fig.add_bar(x=fy.index.astype(str), y=fy[plat], name=plat, marker_color=col)
        fig.update_layout(barmode="stack", bargap=0.3, yaxis_title=t("devices", lang), xaxis_type="category")
        chart(fig, 340)
    with right:
        section("inv_warranty_title")
        wc = iv.warranty_calendar(inv_all)
        fig = go.Figure(go.Bar(x=[fmt_month(x, lang) for x in wc["month"]], y=wc["devices"], marker_color=ui.AMBER))
        fig.update_layout(yaxis_title=t("devices", lang), bargap=0.3)
        chart(fig, 340)

    section("inv_plan_title", "inv_plan_note")
    show = plan[["asset_id", "model", "os_version", "department", "age_years", "warranty_state", "hw_tickets_12m",
                 "priority_score", "action", "replacement_cost_brl"]].copy()
    show["warranty_state"] = show["warranty_state"].map(lambda v: tv("warranty", v, lang))
    show["action"] = show["action"].map(lambda v: tv("action", v, lang))
    show["department"] = show["department"].map(lambda v: tv("department", v, lang))
    show = show.rename(columns={
        "asset_id": t("col_asset", lang), "model": t("col_model", lang), "os_version": t("col_os", lang),
        "department": t("col_dept", lang), "age_years": t("col_age", lang), "warranty_state": t("col_warranty", lang),
        "hw_tickets_12m": t("col_hw12", lang), "priority_score": t("col_score", lang), "action": t("col_action", lang),
        "replacement_cost_brl": t("col_cost", lang)})
    action_col = t("col_action", lang)
    colors = {tv("action", "replace_now", lang): ui.RED, tv("action", "next_12m", lang): ui.AMBER,
              tv("action", "keep", lang): ui.GREEN}
    fmt = {c: "{:,.1f}" for c in show.select_dtypes("number").columns}
    fmt.update({t("col_hw12", lang): "{:,.0f}", t("col_cost", lang): "{:,.0f}"})
    sty = (show.head(300).style.format(fmt, na_rep="–", **DEC)
           .map(lambda v: f"color: {colors.get(v, ui.TEXT)}; font-weight: 600", subset=[action_col]))
    st.dataframe(sty, hide_index=True, use_container_width=True, height=420)
    st.download_button(t("download_plan", lang), plan.to_csv(index=False).encode("utf-8"),
                       file_name="refresh_plan.csv", mime="text/csv", key="dl_plan")

# --------------------------------------------------------------------------- #
# 6. Satisfaction
# --------------------------------------------------------------------------- #
with tabs[5]:
    k = m.kpis(df)
    c1, c2 = st.columns(2, gap="large")
    with c1:
        section("csat_dist")
        rate = 0 if math.isnan(k.csat_response_pct) else k.csat_response_pct
        html(f'<p class="sec-note">{ui.localize_numbers(t("csat_response_rate", lang, v=rate), lang)}</p>')
        dist = m.csat_distribution(df)
        fig = go.Figure(go.Bar(x=[str(i) for i in dist.index], y=dist.values,
                               marker_color=[ui.RED, "#D9824A", ui.AMBER, "#8DB86E", ui.GREEN]))
        fig.update_layout(xaxis_title=t("score", lang), yaxis_title=t("responses", lang), bargap=0.3)
        chart(fig, 340)
    with c2:
        section("csat_drivers", "note_csat_drivers")
        drv = m.csat_drivers(df)
        if len(drv):
            drv["label"] = drv["driver"].map(lambda v: tv("driver", v, lang))
            fig = go.Figure()
            fig.add_bar(y=drv["label"], x=drv["csat_without"], name=t("without_factor", lang),
                        orientation="h", marker_color="#3E5A70")
            fig.add_bar(y=drv["label"], x=drv["csat_with"], name=t("with_factor", lang),
                        orientation="h", marker_color=ui.RED)
            fig.update_layout(barmode="group", xaxis_range=[1, 5], xaxis_title="CSAT", bargap=0.3)
            chart(fig, 340)

    section("csat_trend")
    tr = m.monthly_trend(df)
    fig = go.Figure(go.Scatter(x=month_axis(tr), y=tr["csat_avg"], mode="lines+markers",
                               line=dict(color=ui.AMBER, width=2.5), marker=dict(size=6)))
    fig.update_layout(yaxis_range=[1, 5], yaxis_title="CSAT")
    chart(fig, 300)

# --------------------------------------------------------------------------- #
# 7. Insights
# --------------------------------------------------------------------------- #
with tabs[6]:
    section("findings", "insights_intro")
    f = m.key_findings(df)
    if not f:
        st.warning(t("insights_need_data", lang))
    else:
        rows = []

        def add(sev: str, text: str) -> None:
            rows.append((sev, t(f"sev_{sev}", lang), ui.localize_numbers(text, lang)))

        if "worst_category" in f:
            x = f["worst_category"]
            add("high", t("ins_worst_category", lang, category=tv("category", x["category"], lang), sla=x["sla"],
                          overall_sla=x["overall_sla"], escalation=x["escalation"], reassign=x["reassign"]))
        if "worst_month" in f:
            x = f["worst_month"]
            add("high" if x["sla"] < SLA_TARGET - 10 else "medium",
                t("ins_worst_month", lang, month=fmt_month(x["month"], lang), sla=x["sla"],
                  median_res=x["median_res"], last_month=fmt_month(x["last_month"], lang), last_sla=x["last_sla"]))
        if "spike_week" in f:
            x = f["spike_week"]
            add("medium", t("ins_spike_week", lang, week=fmt_date(x["week"], lang), tickets=x["tickets"],
                            pct=x["vs_median_pct"], top_category=tv("category", x["top_category"], lang),
                            top_share=x["top_share"]))
        if "overloaded_agent" in f:
            x = f["overloaded_agent"]
            add("medium", t("ins_overloaded_agent", lang, agent=x["agent"], team=tv("team", x["team"], lang),
                            load=x["load_index"], median_res=x["median_res"], team_median_res=x["team_median_res"]))
        if "csat_driver" in f:
            x = f["csat_driver"]
            add("medium", t("ins_csat_driver", lang, driver=tv("driver", x["driver"], lang),
                            with_=x["with"], without=x["without"]))
        if "peak_day" in f:
            x = f["peak_day"]
            add("low", t("ins_peak_day", lang, weekday=WEEKDAY_NAMES[lang][x["weekday"]], avg=x["avg"],
                         pct=x["vs_other_weekdays_pct"]))
        if "fast_channel" in f:
            x = f["fast_channel"]
            add("low", t("ins_fast_channel", lang, channel=tv("channel", x["channel"], lang), median=x["median"],
                         slowest=tv("channel", x["slowest"], lang), slowest_median=x["slowest_median"]))
        html(ui.findings_log(rows))

    section("recommendations")
    html(ui.bullet_list([t(f"rec_{i}", lang) for i in range(1, 6)]))

    with st.expander(t("methodology", lang)):
        st.markdown(t("methodology_body", lang))

# --------------------------------------------------------------------------- #
# 8. Data
# --------------------------------------------------------------------------- #
with tabs[7]:
    raw_cols = [c for c in df_all.columns if c not in
                ("response_h", "resolution_h", "is_open", "month", "weekday", "hour", "fcr")]
    section("data_preview")
    st.dataframe(df[raw_cols].head(500), hide_index=True, use_container_width=True)
    st.download_button(t("download_csv", lang), df[raw_cols].to_csv(index=False).encode("utf-8"),
                       file_name="tickets_filtered.csv", mime="text/csv")
