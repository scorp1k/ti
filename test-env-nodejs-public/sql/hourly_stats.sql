-- SQL#2: Почасовые статистики с генерацией всех часов
WITH all_hours AS (
    SELECT generate_series(
        '2025-01-01 10:00:00 +0300'::timestamptz,
        '2025-01-02 09:00:00 +0300'::timestamptz,
        '1 hour'::interval
    ) as hour_start
),
metric_groups AS (
    SELECT DISTINCT metric, group_name
    FROM demo_schema.demo_metrics
    WHERE group_name IN ('host-1', 'host-2')
),
hourly_data AS (
    SELECT 
        date_trunc('hour', ts AT TIME ZONE 'Europe/Moscow') AT TIME ZONE 'Europe/Moscow' as hour_start,
        group_name,
        metric,
        SUM(value) as total_value
    FROM demo_schema.demo_metrics
    WHERE ts >= '2025-01-01 10:00:00 +0300' 
      AND ts < '2025-01-02 10:00:00 +0300'
      AND group_name IN ('host-1', 'host-2')
    GROUP BY 1, 2, 3
)
SELECT 
    h.hour_start,
    mg.metric,
    mg.group_name,
    hd.total_value
FROM all_hours h
CROSS JOIN metric_groups mg
LEFT JOIN hourly_data hd 
    ON h.hour_start = hd.hour_start 
    AND mg.metric = hd.metric 
    AND mg.group_name = hd.group_name
ORDER BY h.hour_start, mg.metric, mg.group_name;