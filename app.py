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

from src import metrics as m
from src.i18n import LANGUAGES, WEEKDAY_NAMES, WEEKDAY_SHORT, fmt_date, fmt_month, t, tv

st.set_page_config(page_title="IT Service Desk Analytics", page_icon="🛠️", layout="wide")

SLA_TARGET = 85  # internal goal for resolution-SLA compliance (%)
PALETTE = ["#2E86AB", "#F18F01", "#3BB273", "#C73E1D", "#7768AE", "#E1BC29", "#1B998B", "#8D6A9F"]
TEAM_COLORS = {
    "Service Desk N1": "#2E86AB", "Infrastructure N2": "#3BB273", "Applications N2": "#F18F01",
    "ERP N3": "#C73E1D", "Security N3": "#7768AE",
}


# --------------------------------------------------------------------------- #
# Data
# --------------------------------------------------------------------------- #
@st.cache_data(show_spinner=False)
def get_data() -> pd.DataFrame:
    return m.load_data()


df_all = get_data()

# --------------------------------------------------------------------------- #
# Sidebar: language + filters
# --------------------------------------------------------------------------- #
with st.sidebar:
    lang = st.selectbox("🌐 Idioma · Language · 言語", options=list(LANGUAGES),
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
    st.caption(t("tickets_selected", lang, n=len(df)))
    st.divider()
    st.caption(t("synthetic_note", lang))

# --------------------------------------------------------------------------- #
# Header
# --------------------------------------------------------------------------- #
st.title("🛠️ " + t("page_title", lang))
st.caption(t("subtitle", lang))

if df.empty:
    st.warning(t("no_data", lang))
    st.stop()

H = t("hours_short", lang)


def label_values(frame: pd.DataFrame, col: str, kind: str) -> pd.DataFrame:
    out = frame.copy()
    out[col] = out[col].map(lambda v: tv(kind, v, lang))
    return out


def month_axis(frame: pd.DataFrame) -> list[str]:
    return [fmt_month(x, lang) for x in frame["month"]]


def fmt_num(x: float, digits: int = 1, suffix: str = "") -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "–"
    return f"{x:,.{digits}f}{suffix}"


def style_fig(fig: go.Figure, height: int = 380) -> go.Figure:
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=50, b=10),
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
                      colorway=PALETTE, hoverlabel=dict(namelength=-1))
    return fig


tabs = st.tabs([t(k, lang) for k in
                ("tab_overview", "tab_sla", "tab_demand", "tab_team", "tab_csat", "tab_insights", "tab_data")])

# --------------------------------------------------------------------------- #
# 1. Overview
# --------------------------------------------------------------------------- #
with tabs[0]:
    k = m.kpis(df)
    prev = m.delta_vs_previous(df_all, df, start, end)

    def delta(cur, attr, unit="", digits=1):
        if prev is None:
            return None
        p = getattr(prev, attr)
        if p is None or (isinstance(p, float) and math.isnan(p)) or (isinstance(cur, float) and math.isnan(cur)):
            return None
        return f"{cur - p:+,.{digits}f}{unit}"

    c = st.columns(5)
    c[0].metric(t("kpi_tickets", lang), f"{k.tickets:,}", delta(k.tickets, "tickets", digits=0),
                delta_color="off", help=t("delta_help", lang))
    c[1].metric(t("kpi_sla_res", lang), fmt_num(k.sla_resolution_pct, 1, "%"),
                delta(k.sla_resolution_pct, "sla_resolution_pct", " pp"), help=t("delta_help", lang))
    c[2].metric(t("kpi_sla_resp", lang), fmt_num(k.sla_response_pct, 1, "%"),
                delta(k.sla_response_pct, "sla_response_pct", " pp"), help=t("delta_help", lang))
    c[3].metric(t("kpi_median_res", lang), fmt_num(k.median_resolution_h, 1, f" {H}"),
                delta(k.median_resolution_h, "median_resolution_h", f" {H}"), delta_color="inverse",
                help=t("delta_help", lang))
    c[4].metric(t("kpi_csat", lang), fmt_num(k.csat_avg, 2, " / 5"),
                delta(k.csat_avg, "csat_avg", digits=2), help=t("delta_help", lang))

    c = st.columns(5)
    c[0].metric(t("kpi_fcr", lang), fmt_num(k.fcr_pct, 1, "%"), delta(k.fcr_pct, "fcr_pct", " pp"))
    c[1].metric(t("kpi_escalation", lang), fmt_num(k.escalation_pct, 1, "%"),
                delta(k.escalation_pct, "escalation_pct", " pp"), delta_color="inverse")
    c[2].metric(t("kpi_reopen", lang), fmt_num(k.reopen_pct, 1, "%"),
                delta(k.reopen_pct, "reopen_pct", " pp"), delta_color="inverse")
    c[3].metric(t("kpi_p90", lang), fmt_num(k.p90_resolution_h, 0, f" {H}"),
                delta(k.p90_resolution_h, "p90_resolution_h", f" {H}", 0), delta_color="inverse")
    c[4].metric(t("kpi_backlog", lang), f"{k.open_backlog:,}")

    trend = m.monthly_trend(df)
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_bar(x=month_axis(trend), y=trend["tickets"], name=t("tickets", lang),
                marker_color="#9DC3D9", secondary_y=False)
    fig.add_scatter(x=month_axis(trend), y=trend["sla_resolution_pct"], name=t("sla_res_pct", lang),
                    mode="lines+markers", line=dict(color="#C73E1D", width=3), secondary_y=True)
    fig.add_scatter(x=month_axis(trend), y=[SLA_TARGET] * len(trend), name=f"{t('target', lang)} {SLA_TARGET}%",
                    mode="lines", line=dict(color="#C73E1D", dash="dot", width=1.5), opacity=0.6,
                    hoverinfo="skip", secondary_y=True)
    fig.update_yaxes(title_text=t("tickets", lang), secondary_y=False)
    fig.update_yaxes(title_text=t("sla_res_pct", lang), range=[0, 100], secondary_y=True, showgrid=False)
    fig.update_layout(title=t("monthly_volume_sla", lang))
    st.plotly_chart(style_fig(fig, 420), use_container_width=True)

    bl = m.backlog_daily(df)
    bl = bl[(bl["date"] >= pd.Timestamp(start)) & (bl["date"] <= pd.Timestamp(end))]
    bl["rolling"] = bl["open_tickets"].rolling(7, min_periods=1).mean()
    fig = go.Figure()
    fig.add_scatter(x=bl["date"], y=bl["open_tickets"], name=t("open_tickets", lang),
                    line=dict(color="#9DC3D9", width=1))
    fig.add_scatter(x=bl["date"], y=bl["rolling"], name=t("rolling_7d", lang), line=dict(color="#2E86AB", width=3))
    fig.update_layout(title=t("backlog_title", lang), xaxis_title=t("date", lang),
                      yaxis_title=t("open_tickets", lang))
    st.plotly_chart(style_fig(fig, 340), use_container_width=True)

# --------------------------------------------------------------------------- #
# 2. SLA
# --------------------------------------------------------------------------- #
with tabs[1]:
    left, right = st.columns([1, 1])
    with left:
        st.subheader(t("sla_by_priority", lang))
        sp = m.sla_by_priority(df).rename(columns={
            "priority": t("priority", lang), "tickets": t("col_tickets", lang),
            "target_h": t("col_target_h", lang), "median_resolution_h": t("col_median_h", lang),
            "sla_response_pct": t("col_sla_resp", lang), "sla_resolution_pct": t("col_sla_res", lang)})
        st.dataframe(sp.style.format(precision=1, thousands=","), hide_index=True, use_container_width=True)

        fig = go.Figure()
        spp = m.sla_by_priority(df)
        fig.add_bar(x=spp["priority"], y=spp["sla_response_pct"], name=t("sla_resp_pct", lang),
                    marker_color="#9DC3D9")
        fig.add_bar(x=spp["priority"], y=spp["sla_resolution_pct"], name=t("sla_res_pct", lang),
                    marker_color="#2E86AB")
        fig.add_hline(y=SLA_TARGET, line_dash="dot", line_color="#C73E1D",
                      annotation_text=f"{t('target', lang)} {SLA_TARGET}%")
        fig.update_layout(barmode="group", yaxis_range=[0, 100], xaxis_title=t("priority", lang))
        st.plotly_chart(style_fig(fig, 330), use_container_width=True)

    with right:
        cat = label_values(m.by_dimension(df, "category"), "category", "category").sort_values("sla_resolution_pct")
        colors = ["#C73E1D" if v < SLA_TARGET else "#3BB273" for v in cat["sla_resolution_pct"]]
        fig = go.Figure(go.Bar(x=cat["sla_resolution_pct"], y=cat["category"], orientation="h",
                               marker_color=colors, text=[f"{v:.0f}%" for v in cat["sla_resolution_pct"]],
                               textposition="outside"))
        fig.add_vline(x=SLA_TARGET, line_dash="dot", line_color="#555",
                      annotation_text=f"{t('target', lang)} {SLA_TARGET}%")
        fig.update_layout(title=t("sla_by_category", lang), xaxis_range=[0, 105],
                          xaxis_title=t("sla_res_pct", lang))
        st.plotly_chart(style_fig(fig, 420), use_container_width=True)

    closed = df[~df["is_open"] & (df["resolution_h"] > 0)]
    fig = px.box(label_values(closed, "category", "category"), x="resolution_h", y="category", color="priority",
                 category_orders={"priority": m.PRIORITIES}, log_x=True, points=False,
                 labels={"resolution_h": t("resolution_hours", lang), "category": "", "priority": t("priority", lang)})
    fig.update_layout(title=t("resolution_dist", lang))
    st.plotly_chart(style_fig(fig, 520), use_container_width=True)

# --------------------------------------------------------------------------- #
# 3. Demand
# --------------------------------------------------------------------------- #
with tabs[2]:
    hm = m.weekday_hour_heatmap(df)
    fig = px.imshow(hm.values, x=[f"{h:02d}" for h in hm.columns], y=WEEKDAY_SHORT[lang],
                    color_continuous_scale="Blues", aspect="auto",
                    labels=dict(x=t("hour", lang), y=t("weekday", lang), color=t("tickets", lang)))
    fig.update_layout(title=t("heatmap_title", lang))
    st.plotly_chart(style_fig(fig, 360), use_container_width=True)

    ct = df.groupby(["month", "category"]).size().reset_index(name="tickets")
    ct["month_label"] = ct["month"].map(lambda x: fmt_month(x, lang))
    ct = label_values(ct, "category", "category").sort_values("month")
    fig = px.bar(ct, x="month_label", y="tickets", color="category",
                 labels={"month_label": t("month", lang), "tickets": t("tickets", lang), "category": t("category", lang)})
    fig.update_layout(title=t("category_trend", lang), barmode="stack")
    st.plotly_chart(style_fig(fig, 430), use_container_width=True)

    c1, c2, c3 = st.columns(3)
    with c1:
        ch = label_values(df, "channel", "channel")["channel"].value_counts().reset_index()
        ch.columns = ["channel", "tickets"]
        fig = px.pie(ch, names="channel", values="tickets", hole=0.55)
        fig.update_layout(title=t("by_channel", lang), showlegend=True)
        st.plotly_chart(style_fig(fig, 360), use_container_width=True)
    with c2:
        dp = label_values(df, "requester_department", "department")["requester_department"].value_counts().sort_values()
        fig = go.Figure(go.Bar(x=dp.values, y=dp.index, orientation="h", marker_color="#2E86AB"))
        fig.update_layout(title=t("by_department", lang), xaxis_title=t("tickets", lang))
        st.plotly_chart(style_fig(fig, 360), use_container_width=True)
    with c3:
        si = label_values(df, "site", "site")["site"].value_counts().sort_values()
        fig = go.Figure(go.Bar(x=si.values, y=si.index, orientation="h", marker_color="#1B998B"))
        fig.update_layout(title=t("by_site", lang), xaxis_title=t("tickets", lang))
        st.plotly_chart(style_fig(fig, 360), use_container_width=True)

    st.subheader(t("category_table", lang))
    tbl = label_values(m.by_dimension(df, "category"), "category", "category").rename(columns={
        "category": t("category", lang), "tickets": t("col_tickets", lang), "share_pct": t("col_share", lang),
        "sla_resolution_pct": t("col_sla_res", lang), "median_resolution_h": t("col_median_h", lang),
        "escalation_pct": t("col_escalation", lang), "avg_reassignments": t("col_reassign", lang),
        "reopen_pct": t("col_reopen", lang), "csat_avg": t("col_csat", lang)})
    st.dataframe(tbl.style.format(precision=1, thousands=",").background_gradient(
        subset=[t("col_sla_res", lang)], cmap="RdYlGn", vmin=30, vmax=100),
        hide_index=True, use_container_width=True)

# --------------------------------------------------------------------------- #
# 4. Team
# --------------------------------------------------------------------------- #
with tabs[3]:
    ag = m.agent_table(df)
    ag_plot = ag.sort_values("tickets_per_month")
    fig = go.Figure(go.Bar(
        x=ag_plot["tickets_per_month"], y=ag_plot["assigned_agent"], orientation="h",
        marker_color=[TEAM_COLORS.get(tm, "#999") for tm in ag_plot["assigned_team"]],
        customdata=[[tv("team", tm, lang), li] for tm, li in zip(ag_plot["assigned_team"], ag_plot["load_index"])],
        hovertemplate="%{y}<br>%{customdata[0]}<br>" + t("col_per_month", lang) + ": %{x:.1f}<br>"
                      + t("col_load", lang) + ": %{customdata[1]:.2f}<extra></extra>"))
    fig.update_layout(title=t("agent_load", lang), xaxis_title=t("col_per_month", lang))
    st.plotly_chart(style_fig(fig, 560), use_container_width=True)
    legend = " · ".join(f"<span style='color:{c}'>■</span> {tv('team', tm, lang)}" for tm, c in TEAM_COLORS.items())
    st.markdown(legend, unsafe_allow_html=True)

    st.subheader(t("agent_table", lang))
    st.caption(t("load_index_help", lang))
    tbl = ag.copy()
    tbl["assigned_team"] = tbl["assigned_team"].map(lambda v: tv("team", v, lang))
    tbl = tbl.rename(columns={
        "assigned_team": t("team", lang), "assigned_agent": t("agent", lang), "tickets": t("col_tickets", lang),
        "tickets_per_month": t("col_per_month", lang), "sla_resolution_pct": t("col_sla_res", lang),
        "median_resolution_h": t("col_median_h", lang), "csat_avg": t("col_csat", lang),
        "reopen_pct": t("col_reopen", lang), "load_index": t("col_load", lang)})
    st.dataframe(tbl.style.format(precision=1, thousands=",").format({t("col_load", lang): "{:.2f}"})
                 .background_gradient(subset=[t("col_load", lang)], cmap="OrRd", vmin=0.8, vmax=1.6),
                 hide_index=True, use_container_width=True)

# --------------------------------------------------------------------------- #
# 5. Satisfaction
# --------------------------------------------------------------------------- #
with tabs[4]:
    k = m.kpis(df)
    st.caption(t("csat_response_rate", lang, v=k.csat_response_pct if not math.isnan(k.csat_response_pct) else 0))
    c1, c2 = st.columns(2)
    with c1:
        dist = m.csat_distribution(df)
        fig = go.Figure(go.Bar(x=[str(i) + " ★" for i in dist.index], y=dist.values,
                               marker_color=["#C73E1D", "#F18F01", "#E1BC29", "#9BC53D", "#3BB273"]))
        fig.update_layout(title=t("csat_dist", lang), xaxis_title=t("score", lang), yaxis_title=t("responses", lang))
        st.plotly_chart(style_fig(fig, 380), use_container_width=True)
    with c2:
        drv = m.csat_drivers(df)
        if len(drv):
            drv["label"] = drv["driver"].map(lambda v: tv("driver", v, lang))
            fig = go.Figure()
            fig.add_bar(y=drv["label"], x=drv["csat_without"], name=t("without_factor", lang),
                        orientation="h", marker_color="#3BB273")
            fig.add_bar(y=drv["label"], x=drv["csat_with"], name=t("with_factor", lang),
                        orientation="h", marker_color="#C73E1D")
            fig.update_layout(title=t("csat_drivers", lang), barmode="group", xaxis_range=[1, 5],
                              xaxis_title="CSAT")
            st.plotly_chart(style_fig(fig, 380), use_container_width=True)

    tr = m.monthly_trend(df)
    fig = go.Figure(go.Scatter(x=month_axis(tr), y=tr["csat_avg"], mode="lines+markers",
                               line=dict(color="#7768AE", width=3)))
    fig.update_layout(title=t("csat_trend", lang), yaxis_range=[1, 5], yaxis_title="CSAT")
    st.plotly_chart(style_fig(fig, 340), use_container_width=True)

# --------------------------------------------------------------------------- #
# 6. Insights
# --------------------------------------------------------------------------- #
with tabs[5]:
    st.info(t("insights_intro", lang))
    f = m.key_findings(df)
    if not f:
        st.warning(t("insights_need_data", lang))
    else:
        st.subheader(t("findings", lang))
        lines = []
        if "worst_category" in f:
            x = f["worst_category"]
            lines.append(t("ins_worst_category", lang, category=tv("category", x["category"], lang), sla=x["sla"],
                           overall_sla=x["overall_sla"], escalation=x["escalation"], reassign=x["reassign"]))
        if "spike_week" in f:
            x = f["spike_week"]
            lines.append(t("ins_spike_week", lang, week=fmt_date(x["week"], lang), tickets=x["tickets"],
                           pct=x["vs_median_pct"], top_category=tv("category", x["top_category"], lang),
                           top_share=x["top_share"]))
        if "worst_month" in f:
            x = f["worst_month"]
            lines.append(t("ins_worst_month", lang, month=fmt_month(x["month"], lang), sla=x["sla"],
                           median_res=x["median_res"], last_month=fmt_month(x["last_month"], lang),
                           last_sla=x["last_sla"]))
        if "overloaded_agent" in f:
            x = f["overloaded_agent"]
            lines.append(t("ins_overloaded_agent", lang, agent=x["agent"], team=tv("team", x["team"], lang),
                           load=x["load_index"], median_res=x["median_res"], team_median_res=x["team_median_res"]))
        if "csat_driver" in f:
            x = f["csat_driver"]
            lines.append(t("ins_csat_driver", lang, driver=tv("driver", x["driver"], lang),
                           with_=x["with"], without=x["without"]))
        if "peak_day" in f:
            x = f["peak_day"]
            lines.append(t("ins_peak_day", lang, weekday=WEEKDAY_NAMES[lang][x["weekday"]], avg=x["avg"],
                           pct=x["vs_other_weekdays_pct"]))
        if "fast_channel" in f:
            x = f["fast_channel"]
            lines.append(t("ins_fast_channel", lang, channel=tv("channel", x["channel"], lang), median=x["median"],
                           slowest=tv("channel", x["slowest"], lang), slowest_median=x["slowest_median"]))
        for i, line in enumerate(lines, 1):
            st.markdown(f"{i}. {line}")

    st.subheader(t("recommendations", lang))
    for i in range(1, 6):
        st.markdown(f"- {t(f'rec_{i}', lang)}")

    with st.expander(t("methodology", lang)):
        st.markdown(t("methodology_body", lang))

# --------------------------------------------------------------------------- #
# 7. Data
# --------------------------------------------------------------------------- #
with tabs[6]:
    raw_cols = [c for c in df_all.columns if c not in
                ("response_h", "resolution_h", "is_open", "month", "weekday", "hour", "fcr")]
    st.subheader(t("data_preview", lang))
    st.dataframe(df[raw_cols].head(500), hide_index=True, use_container_width=True)
    st.download_button(t("download_csv", lang), df[raw_cols].to_csv(index=False).encode("utf-8"),
                       file_name="tickets_filtered.csv", mime="text/csv")
