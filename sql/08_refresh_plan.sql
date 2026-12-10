-- Refresh plan: which active devices to replace now, within 12 months, or keep.
-- Same rule as the dashboard:
--   replace_now = out of warranty AND ((5+ years AND troubled) OR 3+ hardware tickets in 12 months)
--   troubled    = 2+ hardware tickets in 12 months OR model rate >= 2x fleet average
WITH params AS (SELECT '2026-11-30 23:59:59' AS snapshot),
model_risk AS (
    -- reuses the exposure logic of 07_hw_rate_by_model.sql
    WITH exposure AS (
        SELECT model,
               SUM(MAX(0, julianday(MIN(COALESCE(retired_date, '2026-11-30'), '2026-11-30'))
                        - julianday(MAX(purchase_date, '2025-01-01')))) / 365.25 AS device_years
        FROM inventory GROUP BY model
    ),
    hw AS (
        SELECT i.model, COUNT(*) AS n
        FROM tickets t JOIN inventory i ON i.asset_id = t.asset_id
        WHERE t.category = 'Hardware' GROUP BY i.model
    ),
    r AS (
        SELECT e.model, COALESCE(h.n, 0) AS n, e.device_years
        FROM exposure e LEFT JOIN hw h USING (model) WHERE e.device_years >= 20
    )
    SELECT model, (1.0 * n / device_years) / (SUM(n) OVER () / SUM(device_years) OVER ()) AS risk FROM r
),
hw12 AS (
    SELECT t.asset_id, COUNT(*) AS hw_tickets_12m
    FROM tickets t, params p
    WHERE t.category = 'Hardware'
      AND t.opened_at >= datetime(p.snapshot, '-365 days')
    GROUP BY t.asset_id
),
devices AS (
    SELECT
        i.asset_id, i.model, i.os_version, i.department, i.asset_type, i.platform,
        CAST(julianday(p.snapshot) - julianday(i.purchase_date) AS INTEGER) / 365.25 AS age_years,
        i.warranty_end <= date(p.snapshot)                              AS out_of_warranty,
        COALESCE(h.hw_tickets_12m, 0)                                   AS hw_tickets_12m,
        COALESCE(r.risk, 1.0)                                           AS model_risk,
        i.os_version LIKE 'Windows 10%'                                 AS win10
    FROM inventory i
    CROSS JOIN params p
    LEFT JOIN hw12 h       ON h.asset_id = i.asset_id
    LEFT JOIN model_risk r ON r.model = i.model
    WHERE i.status IN ('In use', 'In stock', 'In repair')
),
classified AS (
    SELECT *,
        CASE
            WHEN out_of_warranty AND ((age_years >= 5 AND (hw_tickets_12m >= 2 OR model_risk >= 2))
                                      OR hw_tickets_12m >= 3)               THEN 'replace_now'
            WHEN age_years >= 5
              OR (out_of_warranty AND (hw_tickets_12m >= 2 OR model_risk >= 2))
              OR age_years >= 4                                             THEN 'next_12m'
            ELSE 'keep'
        END AS action,
        age_years + 1.5 * hw_tickets_12m + 2 * MAX(model_risk - 1, 0) + win10 AS priority_score
    FROM devices
)
SELECT asset_id, model, os_version, department,
       ROUND(age_years, 1) AS age_years, out_of_warranty, hw_tickets_12m,
       ROUND(priority_score, 1) AS priority_score, action
FROM classified
ORDER BY CASE action WHEN 'replace_now' THEN 0 WHEN 'next_12m' THEN 1 ELSE 2 END,
         priority_score DESC;
