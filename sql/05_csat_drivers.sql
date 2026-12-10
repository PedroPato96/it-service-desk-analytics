-- What drags satisfaction down: average CSAT with and without each factor.
WITH rated AS (
    SELECT * FROM tickets WHERE csat_score IS NOT NULL
),
factors AS (
    SELECT 'sla_breached' AS driver, sla_resolution_breached = 1 AS has_factor, csat_score FROM rated
    UNION ALL SELECT 'reopened',         reopened = 1,            csat_score FROM rated
    UNION ALL SELECT 'escalated',        escalated = 1,           csat_score FROM rated
    UNION ALL SELECT 'reassigned_2plus', reassignment_count >= 2, csat_score FROM rated
)
SELECT
    driver,
    ROUND(AVG(CASE WHEN has_factor THEN csat_score END), 2)     AS csat_with,
    ROUND(AVG(CASE WHEN NOT has_factor THEN csat_score END), 2) AS csat_without,
    ROUND(AVG(CASE WHEN has_factor THEN csat_score END)
        - AVG(CASE WHEN NOT has_factor THEN csat_score END), 2) AS impact,
    SUM(has_factor)                                             AS rated_with_factor
FROM factors
GROUP BY driver
ORDER BY impact;
