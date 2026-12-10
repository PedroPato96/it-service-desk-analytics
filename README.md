# IT Service Desk Analytics

[Português](README.pt.md) | **English** | [日本語](README.ja.md)

An interactive dashboard and performance analysis of an IT service desk: SLA, backlog, demand, team workload, user satisfaction and a hardware inventory with a refresh plan, in a Streamlit app available in **three languages (PT / EN / JA)**.

> Portfolio project built after completing the **Data Analysis with AI** track at [Asimov Academy](https://asimov.academy) (Dec 2026).

![Dashboard overview](docs/overview.jpg)

![Inventory tab](docs/inventory.jpg)

---

## The problem

**Nimbus Logística S.A.** (a fictional company, ~1,800 employees, 5 sites) receives about **480 IT tickets per month**. Management wants to know:

1. Are we meeting SLA? Where and when are we not?
2. Which categories and teams are bottlenecks?
3. When does demand arrive, and does staffing keep up?
4. Is the workload fairly distributed among agents?
5. What affects user satisfaction the most?
6. Which devices should be replaced first, and what will it cost?

## Key results (full dataset, Jan 2025 – Nov 2026)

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

**Hardware inventory (1,860 active devices):**

8. **Old hardware breaks more.** Devices 5 years or older generate 5.8× more hardware tickets than those up to 3 years old (81 vs. 14 per 100 device-years).
9. **A defective model.** The Dell Latitude 5420 has 2.5× the fleet average in hardware tickets. The ThinkPad T14 Gen 2, the same age, has a third of that: the problem is the model. 216 are still in use.
10. **Unsupported Windows 10.** 132 devices still run Windows 10, more than a year after end of support (Oct 14, 2025).
11. **Refresh plan.** 305 devices to replace now (R$ 2.34M) and 598 within 12 months (R$ 4.81M), with a prioritized list to download.

**Recommendations:** an ERP knowledge base for N1 and a single owner per ticket, extra staff on Mondays, tracking a per-agent load index, earlier capacity planning, promoting chat for simple requests, replacing the Latitude 5420 first, and moving the remaining Windows 10 machines right away.

> The **Insights** tab is **computed automatically** from the filters. Change the period or category and the text updates.

## SQL

The same questions are also answered in SQL, in [`sql/`](sql/). The data is loaded into SQLite, which ships with Python, and the tests check that every query matches the pandas result.

| Query | Question | Techniques |
|---|---|---|
| `01_kpis` | Headline KPIs | median with `ROW_NUMBER()` |
| `02_sla_by_category` | Where SLA breaks | conditional aggregation |
| `03_monthly_trend` | Monthly trend | `LAG()` for month-over-month change |
| `04_agent_load` | Each agent's load against their own team | `AVG() OVER (PARTITION BY ...)` |
| `05_csat_drivers` | What drags satisfaction down | `UNION ALL` + `CASE` |
| `06_weekday_hour` | When tickets arrive | `strftime` |
| `07_hw_rate_by_model` | Hardware tickets per 100 device-years | `JOIN`, date-based exposure |
| `08_refresh_plan` | Which devices to replace | chained CTEs, business rule in `CASE` |

```bash
python -m src.db                      # builds data/service_desk.db (open it in DBeaver, for example)
python -m src.db 07_hw_rate_by_model  # runs one query and prints the result
```

## The dashboard

| Tab | What it shows |
|---|---|
| Overview | 10 KPIs with change vs. previous period, monthly volume × SLA, daily backlog |
| SLA | Compliance by priority and category, resolution-time distribution |
| Demand | Weekday × hour heatmap, volume by category, channel, department and site |
| Team | Load per agent, load index, individual SLA and CSAT |
| Inventory | Fleet age and warranty, hardware tickets by age and model, Windows 10, refresh plan with cost |
| Satisfaction | Score distribution, what drags CSAT down, monthly trend |
| Insights | Automatic findings, recommendations and methodology |
| Data | Filtered data preview and CSV download |

Filters: period, category, priority, team and channel. Language: selector at the top of the sidebar.

## Stack

- **Python**, **pandas** and **NumPy**: data generation and metrics
- **Streamlit**: web app
- **Plotly**: interactive charts
- **SQL (SQLite)**: the core metrics in SQL as well
- **pytest**: tests for the metrics layer
- **Claude Code**: development support

## Process

1. **Scenario design:** the fictional company, the service-desk metrics (SLA, FCR, backlog, CSAT) and the patterns to hide in the data.
2. **Data generation:** a reproducible script with seasonality, an incident, a capacity crisis and bottlenecks.
3. **Exploration and metrics:** a pandas metrics layer, separate from the UI and covered by tests.
4. **Dashboard:** a Streamlit app with filters, three-language translation and data-driven insights.
5. **Review:** checking the numbers, KPI definitions and whether the recommendations hold up.

## Structure

```
it-service-desk-analytics/
├── app.py                  # Streamlit dashboard
├── data/
│   ├── generate_data.py    # Synthetic ticket generator (fixed seed)
│   ├── generate_inventory.py  # Inventory generator and ticket → device link
│   ├── inventory.csv       # 2,315 devices (including retired ones)
│   ├── employees.csv       # 1,750 employees
│   └── tickets.csv         # 11,149 generated tickets
├── src/
│   ├── metrics.py          # KPIs and aggregations (pure pandas)
│   ├── inventory.py        # Inventory metrics and refresh plan
│   ├── db.py               # Loads the CSVs into SQLite and runs the queries in sql/
│   ├── ui.py               # Theme, CSS and UI components
│   └── i18n.py             # PT / EN / JA translations
├── sql/                    # 8 SQL queries (KPIs, SLA, workload, inventory, refresh plan)
├── tests/
│   └── test_metrics.py     # Tests for metrics, data and translations
├── .streamlit/config.toml  # Theme
└── requirements.txt
```

## How to run

**Windows (shortcut):** double-click `rodar_dashboard.bat`. It creates the environment, installs dependencies and opens the dashboard.

**Manual:**

```bash
git clone https://github.com/PedroPato96/it-service-desk-analytics.git
cd it-service-desk-analytics
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt

streamlit run app.py          # opens the dashboard at http://localhost:8501
pytest                        # runs the tests
python data/generate_data.py  # (optional) regenerates tickets and inventory
```

## Data dictionary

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

Columns linking a ticket to the inventory: `requester_id` (employee) and `asset_id` (device in use when the ticket was opened).

**Inventory (`inventory.csv`):** `asset_id`, `asset_type` (Laptop/Desktop), `platform`, `manufacturer`, `model`, `os_version`, `status` (In use, In stock, In repair, Retired), `purchase_date`, `warranty_end` (36 months), `retired_date`, `purchase_cost_brl`, `assigned_to`, `department`, `site`.

**Refresh rule:** replace now what is out of warranty and, at 5+ years, has recurring tickets or is a high-risk model (more than twice the average ticket rate), or had 3+ hardware tickets in the last year. Cost uses the standard replacement model's price.

**SLA targets:** P1 4 h, P2 8 h, P3 24 h, P4 72 h (resolution); P1 15 min, P2 1 h, P3 4 h, P4 8 h (first response).

## About the data

The data is **synthetic**: the company, people and tickets are fictional. It was generated to reproduce patterns common in real service desks, so the full analysis can be shown without exposing any company's data.

## Next steps

- Weekly volume forecasting (time series) for staffing
- Automatic ticket classification with an LLM from the description text
- Deploy to Streamlit Community Cloud

## Author

**Pedro Ricardo**, *Data Analysis with AI* certificate, Asimov Academy (2026)

[GitHub](https://github.com/PedroPato96)

[MIT](LICENSE) license.
