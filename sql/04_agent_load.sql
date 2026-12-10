-- Agent workload compared with the agent's own team (window AVG over the team).
WITH per_agent AS (
    SELECT
        assigned_team,
        assigned_agent,
        COUNT(*)                                             AS tickets,
        COUNT(DISTINCT strftime('%Y-%m', opened_at))         AS active_months,
        1.0 * COUNT(*) / COUNT(DISTINCT strftime('%Y-%m', opened_at)) AS tickets_per_month,
        ROUND(100.0 * (1 - AVG(sla_resolution_breached)), 1) AS sla_resolution_pct
    FROM tickets
    GROUP BY assigned_team, assigned_agent
)
SELECT
    assigned_team,
    assigned_agent,
    tickets,
    ROUND(tickets_per_month, 1)                                                   AS tickets_per_month,
    ROUND(tickets_per_month / AVG(tickets_per_month) OVER (PARTITION BY assigned_team), 2) AS load_index,
    sla_resolution_pct
FROM per_agent
ORDER BY load_index DESC;
