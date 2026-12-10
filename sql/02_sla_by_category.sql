-- Where SLA breaks: compliance, escalation and hand-offs by category.
SELECT
    category,
    COUNT(*)                                             AS tickets,
    ROUND(100.0 * (1 - AVG(sla_resolution_breached)), 1) AS sla_resolution_pct,
    ROUND(100.0 * AVG(escalated), 1)                     AS escalation_pct,
    ROUND(AVG(reassignment_count), 2)                    AS avg_reassignments,
    ROUND(AVG(csat_score), 2)                            AS csat_avg
FROM tickets
GROUP BY category
ORDER BY sla_resolution_pct;
