"""Visual layer: palette, CSS, Plotly template and small HTML components."""

from __future__ import annotations

import html
import math
import re

import plotly.graph_objects as go
import plotly.io as pio

# --------------------------------------------------------------------------- #
# Tokens
# --------------------------------------------------------------------------- #
INK = "#16222D"        # page background: night-shift console blue
PANEL = "#1C2A37"      # raised surfaces
LINE = "#2B3D4D"       # grid lines, borders
TEXT = "#DCE3E9"
MUTED = "#8C9DAB"
AMBER = "#F0B23E"      # primary accent (phosphor amber)
RED = "#E5534B"        # breach
GREEN = "#4FB286"      # within target
STEEL = "#6FA8DC"      # neutral data

SERIES = ["#6FA8DC", "#F0B23E", "#4FB286", "#A98BD9", "#4FC1C6", "#C3CAD3", "#E38FB0", "#93A86A"]
TEAM_COLORS = {
    "Service Desk N1": "#6FA8DC", "Infrastructure N2": "#4FB286", "Applications N2": "#F0B23E",
    "ERP N3": "#E5534B", "Security N3": "#A98BD9",
}
CATEGORY_COLORS = {
    "Access & Identity": "#6FA8DC", "Software": "#4FC1C6", "Hardware": "#C3CAD3",
    "Email & Collaboration": "#A98BD9", "Network": "#F0B23E", "ERP": "#E5534B",
    "Printing": "#93A86A", "Security": "#E38FB0",
}
FONT_SANS = "'IBM Plex Sans', 'IBM Plex Sans JP', system-ui, sans-serif"
FONT_MONO = "'IBM Plex Mono', ui-monospace, Consolas, monospace"


def sla_status(pct: float, target: float) -> str:
    if pct is None or math.isnan(pct):
        return "na"
    if pct >= target:
        return "ok"
    return "warn" if pct >= target - 10 else "bad"


# --------------------------------------------------------------------------- #
# Number formatting per locale
# --------------------------------------------------------------------------- #
_NUM = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+\.\d+")


def localize_numbers(s: str, lang: str) -> str:
    """Swap decimal/thousands separators for Portuguese (1,234.5 -> 1.234,5)."""
    if lang != "pt":
        return s
    return _NUM.sub(lambda m: m.group(0).translate(str.maketrans({",": ".", ".": ","})), s)


def num(x, digits: int, lang: str) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "–"
    return localize_numbers(f"{x:,.{digits}f}", lang)


def money(x: float, lang: str) -> str:
    """Compact Brazilian-real amount: R$ 2,34 mi / R$ 2.34M / R$ 233.6万."""
    if lang == "ja":
        return f"R$ {x / 10_000:,.1f}万" if x >= 10_000 else f"R$ {x:,.0f}"
    if x >= 1_000_000:
        return "R$ " + (localize_numbers(f"{x / 1e6:.2f}", lang) + " mi" if lang == "pt" else f"{x / 1e6:.2f}M")
    if x >= 1_000:
        return "R$ " + (f"{x / 1e3:.0f} mil" if lang == "pt" else f"{x / 1e3:.0f}K")
    return "R$ " + num(x, 0, lang)


# --------------------------------------------------------------------------- #
# CSS
# --------------------------------------------------------------------------- #
CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=IBM+Plex+Sans+JP:wght@400;500;600&family=IBM+Plex+Sans:wght@400;500;600&display=swap');

html, body, [class*="css"], .stApp, .stMarkdown, button, input, textarea, select {{
  font-family: {FONT_SANS};
}}
.stApp {{ background: {INK}; }}
header[data-testid="stHeader"] {{ background: transparent; }}
#MainMenu, footer, [data-testid="stDecoration"] {{ display: none; }}
.block-container {{ padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1400px; }}

/* sidebar */
section[data-testid="stSidebar"] {{ background: {PANEL}; border-right: 1px solid {LINE}; }}
section[data-testid="stSidebar"] h2 {{ font-size: .95rem; font-weight: 600; color: {TEXT}; margin-top: .4rem; }}
section[data-testid="stSidebar"] label p {{ color: {MUTED}; font-size: .82rem; }}

/* tabs */
.stTabs [data-baseweb="tab-list"] {{ gap: 0; border-bottom: 1px solid {LINE}; }}
.stTabs [data-baseweb="tab"] {{
  padding: .55rem 1.1rem; color: {MUTED}; font-weight: 500; background: transparent;
}}
.stTabs [aria-selected="true"] {{ color: {TEXT}; }}
.stTabs [data-baseweb="tab-highlight"] {{ background: {AMBER}; height: 2px; }}
.stTabs [data-baseweb="tab-border"] {{ display: none; }}

/* headings */
h3.sec {{ font-size: 1.02rem; font-weight: 600; color: {TEXT}; margin: 1.6rem 0 .15rem; letter-spacing: 0; }}
p.sec-note {{ color: {MUTED}; font-size: .86rem; margin: 0 0 .6rem; max-width: 70ch; }}

/* top bar */
.topbar {{
  display: flex; justify-content: space-between; align-items: flex-end; gap: 1.5rem; flex-wrap: wrap;
  padding-bottom: 1rem; margin-bottom: 1.2rem; border-bottom: 1px solid {LINE};
}}
.topbar .path {{ font-family: {FONT_MONO}; font-size: .8rem; color: {MUTED}; margin-bottom: .35rem; }}
.topbar .path b {{ color: {AMBER}; font-weight: 500; }}
.topbar h1 {{ font-size: 1.9rem; font-weight: 600; margin: 0; padding: 0; color: {TEXT}; letter-spacing: -.01em; }}
.topbar .sub {{ color: {MUTED}; margin: .3rem 0 0; font-size: .92rem; max-width: 70ch; }}
.snapshot {{ text-align: right; font-size: .8rem; color: {MUTED}; line-height: 1.55; }}
.snapshot code {{
  font-family: {FONT_MONO}; color: {TEXT}; background: {PANEL}; border: 1px solid {LINE};
  padding: .1rem .4rem; border-radius: 3px; font-size: .8rem;
}}

/* KPI board: one panel split by 1px lines, status on the left edge */
.board {{
  display: grid; grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 1px; background: {LINE}; border: 1px solid {LINE}; border-radius: 6px; overflow: hidden;
  margin: .4rem 0 .6rem;
}}
.kpi {{ background: {PANEL}; padding: .85rem 1rem .8rem 1.05rem; position: relative; min-height: 104px; }}
.kpi::before {{ content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 3px; background: transparent; }}
.kpi.ok::before {{ background: {GREEN}; }}
.kpi.warn::before {{ background: {AMBER}; }}
.kpi.bad::before {{ background: {RED}; }}
.kpi .label {{ color: {MUTED}; font-size: .8rem; }}
.kpi .value {{
  font-family: {FONT_MONO}; font-size: 1.85rem; font-weight: 500; color: {TEXT};
  margin-top: .25rem; line-height: 1.1; font-variant-numeric: tabular-nums;
}}
.kpi .value .unit {{ font-size: .95rem; color: {MUTED}; margin-left: .2rem; }}
.kpi .delta {{ font-family: {FONT_MONO}; font-size: .76rem; margin-top: .35rem; color: {MUTED}; }}
.kpi .delta.good {{ color: {GREEN}; }}
.kpi .delta.bad {{ color: {RED}; }}
@media (max-width: 1100px) {{ .board {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
.board-note {{ color: {MUTED}; font-size: .78rem; margin-bottom: .4rem; }}

/* findings as an incident log */
.log {{ border: 1px solid {LINE}; border-radius: 6px; overflow: hidden; margin: .3rem 0 1rem; }}
.log-row {{
  display: grid; grid-template-columns: 76px 1fr; gap: 1rem; padding: .8rem 1rem;
  background: {PANEL}; border-top: 1px solid {LINE}; align-items: baseline;
}}
.log-row:first-child {{ border-top: none; }}
.log-row .sev {{
  font-family: {FONT_MONO}; font-size: .74rem; padding: .12rem .45rem; border-radius: 3px;
  text-align: center; border: 1px solid currentColor; justify-self: start;
}}
.sev.high {{ color: {RED}; }}
.sev.medium {{ color: {AMBER}; }}
.sev.low {{ color: {STEEL}; }}
.log-row .msg {{ color: {TEXT}; font-size: .93rem; line-height: 1.55; max-width: 78ch; }}
.log-row .msg strong {{ color: #fff; font-weight: 600; }}

.recs {{ margin: .2rem 0 1rem 1.1rem; padding: 0; color: {TEXT}; font-size: .93rem; line-height: 1.65; max-width: 78ch; }}
.recs li::marker {{ color: {AMBER}; }}

.legend {{ display: flex; flex-wrap: wrap; gap: .4rem 1.2rem; font-size: .82rem; color: {MUTED}; margin: -.3rem 0 .8rem; }}
.legend i {{ display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: .4rem; vertical-align: -1px; }}

[data-testid="stDataFrame"] {{ border: 1px solid {LINE}; border-radius: 6px; }}
.stDownloadButton button {{ border-color: {LINE}; }}
.stDownloadButton button:hover {{ border-color: {AMBER}; color: {AMBER}; }}
*:focus-visible {{ outline: 2px solid {AMBER} !important; outline-offset: 2px; }}
</style>
"""


# --------------------------------------------------------------------------- #
# Plotly template
# --------------------------------------------------------------------------- #
def register_plotly_template() -> None:
    axis = dict(automargin=True, gridcolor=LINE, linecolor=LINE, zerolinecolor=LINE, tickcolor=LINE,
                title=dict(font=dict(color=MUTED, size=12)), tickfont=dict(color=MUTED, size=11))
    pio.templates["nimbus"] = go.layout.Template(layout=dict(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT_SANS.replace("'", ""), color=TEXT, size=12),
        title=dict(font=dict(size=14, color=TEXT), x=0, xanchor="left", y=0.98),
        colorway=SERIES, xaxis=axis, yaxis=axis,
        legend=dict(font=dict(color=MUTED, size=11), bgcolor="rgba(0,0,0,0)",
                    orientation="h", yanchor="bottom", y=1.02, x=0, title=dict(text="")),
        hoverlabel=dict(bgcolor=PANEL, bordercolor=LINE, font=dict(family=FONT_MONO.replace("'", ""),
                                                                    color=TEXT, size=12)),
        margin=dict(l=64, r=24, t=48, b=40),
        coloraxis=dict(colorbar=dict(outlinewidth=0, tickfont=dict(color=MUTED))),
    ))
    pio.templates.default = "nimbus"


HEAT_SCALE = [[0, PANEL], [0.35, "#3C4A4A"], [0.7, "#9C7A33"], [1, AMBER]]


# --------------------------------------------------------------------------- #
# HTML components
# --------------------------------------------------------------------------- #
def topbar(title: str, subtitle: str, snapshot_label: str, snapshot: str, count_text: str) -> str:
    return (
        f'<div class="topbar"><div>'
        f'<div class="path">nimbus-logistica / <b>service-desk</b> / analytics</div>'
        f'<h1>{html.escape(title)}</h1><p class="sub">{html.escape(subtitle)}</p></div>'
        f'<div class="snapshot">{html.escape(snapshot_label)} <code>{html.escape(snapshot)}</code><br>'
        f'{html.escape(count_text)}</div></div>'
    )


def kpi_cell(label: str, value: str, unit: str = "", delta: str | None = None,
             delta_tone: str = "", status: str = "") -> str:
    d = f'<div class="delta {delta_tone}">{html.escape(delta)}</div>' if delta else '<div class="delta">&nbsp;</div>'
    u = f'<span class="unit">{html.escape(unit)}</span>' if unit else ""
    return (f'<div class="kpi {status}"><div class="label">{html.escape(label)}</div>'
            f'<div class="value">{html.escape(value)}{u}</div>{d}</div>')


def board(cells: list[str]) -> str:
    return f'<div class="board">{"".join(cells)}</div>'


def section(title: str, note: str | None = None) -> str:
    n = f'<p class="sec-note">{html.escape(note)}</p>' if note else ""
    return f'<h3 class="sec">{html.escape(title)}</h3>{n}'


def _md_bold(s: str) -> str:
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html.escape(s))


def findings_log(rows: list[tuple[str, str, str]]) -> str:
    """rows: (severity_key, severity_label, markdown_text)."""
    body = "".join(
        f'<div class="log-row"><span class="sev {sev}">{html.escape(label)}</span>'
        f'<div class="msg">{_md_bold(text)}</div></div>' for sev, label, text in rows)
    return f'<div class="log">{body}</div>'


def bullet_list(items: list[str]) -> str:
    return '<ul class="recs">' + "".join(f"<li>{_md_bold(i)}</li>" for i in items) + "</ul>"


def legend(items: list[tuple[str, str]]) -> str:
    return '<div class="legend">' + "".join(
        f'<span><i style="background:{c}"></i>{html.escape(name)}</span>' for name, c in items) + "</div>"
