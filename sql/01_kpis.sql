-- Headline service-desk KPIs for the whole period.
-- Median is computed with window functions (SQLite has no MEDIAN()).
WITH t AS (
    SELECT *,
           (julianday(resolved_at) - julianday(opened_at)) * 24 AS resolution_h
    FROM tickets
),
ranked AS (
    SELECT resolution_h,
           ROW_NUMBER() OVER (ORDER BY resolution_h) AS rn,
           COUNT(*)     OVER ()                      AS n
    FROM t
    WHERE resolution_h IS NOT NULL
)
SELECT
    COUNT(*)                                                         AS tickets,
    SUM(resolved_at IS NULL)                                         AS open_backlog,
    ROUND(100.0 * (1 - AVG(sla_resolution_breached)), 1)             AS sla_resolution_pct,
    ROUND(100.0 * (1 - AVG(sla_response_breached)), 1)               AS sla_response_pct,
    (SELECT ROUND(AVG(resolution_h), 1) FROM ranked
      WHERE rn IN ((n + 1) / 2, (n + 2) / 2))                        AS median_resolution_h,
    ROUND(100.0 * AVG(escalated), 1)                                 AS escalation_pct,
    ROUND(100.0 * AVG(CASE WHEN resolved_at IS NOT NULL
                           THEN (escalated = 0 AND reopened = 0) END), 1) AS fcr_pct,
    ROUND(AVG(csat_score), 2)                                        AS csat_avg
FROM t;
