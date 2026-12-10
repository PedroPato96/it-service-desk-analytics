-- When tickets arrive: volume by weekday and hour (0 = Sunday in SQLite).
SELECT
    CAST(strftime('%w', opened_at) AS INTEGER) AS weekday,
    CAST(strftime('%H', opened_at) AS INTEGER) AS hour,
    COUNT(*)                                   AS tickets
FROM tickets
GROUP BY weekday, hour
ORDER BY tickets DESC;
