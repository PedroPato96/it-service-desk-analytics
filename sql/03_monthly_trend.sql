-- Monthly volume and SLA, with month-over-month change (LAG window function).
WITH monthly AS (
    SELECT
        strftime('%Y-%m', opened_at)                         AS month,
        COUNT(*)                                             AS tickets,
        ROUND(100.0 * (1 - AVG(sla_resolution_breached)), 1) AS sla_resolution_pct,
        ROUND(AVG(csat_score), 2)                            AS csat_avg
    FROM tickets
    GROUP BY month
)
SELECT
    month,
    tickets,
    sla_resolution_pct,
    ROUND(sla_resolution_pct - LAG(sla_resolution_pct) OVER (ORDER BY month), 1) AS sla_change_pp,
    csat_avg
FROM monthly
ORDER BY month;
