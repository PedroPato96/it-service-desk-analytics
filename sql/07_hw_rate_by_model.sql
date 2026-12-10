-- Hardware tickets per 100 device-years, by model.
-- Exposure = days each device was in service inside the ticket period,
-- so models with more (or older) units are compared fairly.
WITH params AS (
    SELECT '2025-01-01' AS period_start, '2026-11-30' AS period_end
),
exposure AS (
    SELECT
        i.model,
        SUM(MAX(0, julianday(MIN(COALESCE(i.retired_date, p.period_end), p.period_end))
                 - julianday(MAX(i.purchase_date, p.period_start)))) / 365.25 AS device_years,
        SUM(i.status IN ('In use', 'In stock', 'In repair'))               AS active_devices
    FROM inventory i, params p
    GROUP BY i.model
),
hw AS (
    SELECT i.model, COUNT(*) AS hw_tickets
    FROM tickets t
    JOIN inventory i ON i.asset_id = t.asset_id
    WHERE t.category = 'Hardware'
    GROUP BY i.model
),
rates AS (
    SELECT e.model, e.active_devices, e.device_years, COALESCE(h.hw_tickets, 0) AS hw_tickets,
           100.0 * COALESCE(h.hw_tickets, 0) / e.device_years AS rate_per_100
    FROM exposure e LEFT JOIN hw h USING (model)
    WHERE e.device_years >= 20
)
SELECT
    model,
    active_devices,
    ROUND(device_years, 1)                                                   AS device_years,
    hw_tickets,
    ROUND(rate_per_100, 1)                                                   AS rate_per_100,
    ROUND(rate_per_100 / (100.0 * SUM(hw_tickets) OVER () / SUM(device_years) OVER ()), 2) AS vs_fleet
FROM rates
ORDER BY rate_per_100 DESC;
