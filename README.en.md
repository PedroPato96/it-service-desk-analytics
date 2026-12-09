# 🛠️ IT Service Desk Analytics

[Português](README.md) · **English** · [日本語](README.ja.md)

An interactive dashboard and performance analysis of an IT service desk: SLA, backlog, demand, team workload and user satisfaction, in a Streamlit app available in **three languages (PT / EN / JA)**.

> Portfolio project built after completing the **Data Analysis with AI** track at [Asimov Academy](https://asimov.academy) (Dec 2026). The whole analysis was built with generative AI assistance (Claude Code), from data generation to writing the insights.

<!-- After running the app, save a screenshot to docs/dashboard.png and uncomment the line below -->
<!-- ![Dashboard](docs/dashboard.png) -->

---

## 🎯 The problem

**Nimbus Logística S.A.** (a fictional company, ~1,800 employees, 5 sites) receives about **480 IT tickets per month**. Management wants to know:

1. Are we meeting SLA? Where and when are we not?
2. Which categories and teams are bottlenecks?
3. When does demand arrive, and does staffing keep up?
4. Is the workload fairly distributed among agents?
5. What affects user satisfaction the most?

## 📊 Key results (full dataset, Jan 2025 – Nov 2026)

| Metric | Value |
|---|---|
| Tickets analyzed | **11,149** |
| Resolution SLA | **79.2%** (internal target: 85%) |
| First-response SLA | **91.2%** |
| Median resolution time | **9.8 h** |
| First-level resolution (FCR) | **74.9%** |
| Average CSAT | **4.05 / 5** |

**Findings:**

1. **ERP is the main bottleneck.** Only 35% of ERP tickets meet SLA, vs. 79% overall. 56% are escalated and each changes hands ~1.9 times.
2. **Network incident in March 2026.** The week of Mar 9, 2026 had 60% more tickets than a typical week, 46% of them Network (VPN outage).
3. **Capacity crisis in Q3 2026.** After two agents left in June, SLA fell to 67% in August and the average backlog nearly doubled. With two hires in October, it was back to 85% by November.
4. **One overloaded agent.** An Applications N2 analyst handles 1.5× the team's average load and resolves more slowly (31 h median vs. 23 h for the team).
5. **SLA breaches kill satisfaction.** CSAT is 2.8 when SLA is breached vs. 4.4 when met. Reopened tickets have a similar effect (2.6 vs. 4.1).
6. **Monday concentrates demand**, 24% above other weekdays, with peaks at 9–11 am and 2–4 pm.
7. **Chat is the fastest channel** at first level (5.5 h median vs. 8.5 h for the portal).

**Recommendations:** an ERP knowledge base for N1 and a single owner per ticket, extra staff on Mondays, tracking a per-agent load index, earlier capacity planning, and promoting chat for simple requests.

> The **💡 Insights** tab is **computed automatically** from the filters. Change the period or category and the text updates.

## 🖥️ The dashboard

| Tab | What it shows |
|---|---|
| 📊 Overview | 10 KPIs with change vs. previous period, monthly volume × SLA, daily backlog |
| ⏱️ SLA | Compliance by priority and category, resolution-time distribution |
| 📥 Demand | Weekday × hour heatmap, volume by category, channel, department and site |
| 👥 Team | Load per agent, load index, individual SLA and CSAT |
| ⭐ Satisfaction | Score distribution, what drags CSAT down, monthly trend |
| 💡 Insights | Automatic findings, recommendations and methodology |
| 🗂️ Data | Filtered data preview and CSV download |

Filters: period, category, priority, team and channel. Language: selector at the top of the sidebar.

## 🧰 Stack

- **Python** · **pandas** · **NumPy**: data generation and metrics
- **Streamlit**: web app
- **Plotly**: interactive charts
- **pytest**: tests for the metrics layer
- **Claude Code**: AI-assisted development

## 🤖 How AI was used

Following the workflow taught in the track (*Data analysis in 10 minutes with Claude Code*, *Your First Dashboard with AI*):

1. **Scenario design:** the fictional company, the service-desk metrics (SLA, FCR, backlog, CSAT) and the patterns to hide in the data.
2. **Data generation:** a reproducible script with seasonality, an incident, a capacity crisis and bottlenecks.
3. **Exploration and metrics:** a pandas metrics layer, separate from the UI and covered by tests.
4. **Dashboard:** a Streamlit app with filters, three-language translation and data-driven insights.
5. **Human review:** checking the numbers, KPI definitions and whether the recommendations hold up.

[`CLAUDE.md`](CLAUDE.md) documents the project conventions for Claude Code.

## 📁 Structure

```
it-service-desk-analytics/
├── app.py                  # Streamlit dashboard
├── data/
│   ├── generate_data.py    # Synthetic data generator (fixed seed)
│   └── tickets.csv         # 11,149 generated tickets
├── src/
│   ├── metrics.py          # KPIs and aggregations (pure pandas)
│   └── i18n.py             # PT / EN / JA translations
├── tests/
│   └── test_metrics.py     # Tests for metrics, data and translations
├── .streamlit/config.toml  # Theme
├── CLAUDE.md               # Project context for Claude Code
└── requirements.txt
```

## ▶️ How to run

**Windows (shortcut):** double-click `rodar_dashboard.bat`. It creates the environment, installs dependencies and opens the dashboard. To push changes to GitHub, use `publicar_github.bat`.

**Manual:**

```bash
git clone https://github.com/PedroPato96/it-service-desk-analytics.git
cd it-service-desk-analytics
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt

streamlit run app.py          # opens the dashboard at http://localhost:8501
pytest                        # runs the tests
python data/generate_data.py  # (optional) regenerates the data
```

## 📖 Data dictionary

| Column | Description |
|---|---|
| `ticket_id` | Ticket identifier (INC100000…) |
| `opened_at` / `first_response_at` / `resolved_at` | Opening, first response and resolution |
| `status` | Closed, Resolved, In Progress, On Hold, New |
| `priority` | P1 (critical) to P4 (low) |
| `category` / `subcategory` | Issue type (8 categories, 38 subcategories) |
| `channel` | Portal, Email, Phone, Chat, Monitoring |
| `requester_department` / `site` | Requester's department and site |
| `support_level` / `assigned_team` / `assigned_agent` | Level (N1–N3), team and agent |
| `escalated` / `reassignment_count` / `reopened` | Escalation, number of reassignments, reopening |
| `sla_*_target_h` / `sla_*_breached` | SLA targets (h) and breach flag |
| `csat_score` | Satisfaction score 1–5 (empty = no answer) |

**SLA targets:** P1 4 h · P2 8 h · P3 24 h · P4 72 h (resolution); P1 15 min · P2 1 h · P3 4 h · P4 8 h (first response).

## ⚠️ About the data

The data is **synthetic**: the company, people and tickets are fictional. It was generated to reproduce patterns common in real service desks, so the full analysis can be shown without exposing any company's data.

## 🚀 Next steps

- Weekly volume forecasting (time series) for staffing
- Automatic ticket classification with an LLM from the description text
- Deploy to Streamlit Community Cloud

## 👤 Author

**Pedro Ricardo** · *Data Analysis with AI* certificate, Asimov Academy (2026)

[GitHub](https://github.com/PedroPato96)

[MIT](LICENSE) license.
