-- SQL#3: Инкремент между часами для host-2 метрики ram
WITH hourly_data AS (
    SELECT 
        date_trunc('hour', ts) as hour_start,
        group_name,
        metric,
        FIRST_VALUE(value) OVER (
            PARTITION BY date_trunc('hour', ts), group_name, metric 
            ORDER BY ts
        ) as hour_start_value
    FROM demo_schema.demo_metrics
    WHERE group_name = 'host-2' 
      AND metric = 'ram'
),
distinct_hours AS (
    SELECT DISTINCT 
        hour_start,
        group_name,
        metric,
        hour_start_value
    FROM hourly_data
),
hourly_with_prev AS (
    SELECT 
        hour_start,
        group_name,
        metric,
        hour_start_value as current_value,
        LAG(hour_start_value) OVER (
            PARTITION BY group_name, metric 
            ORDER BY hour_start
        ) as previous_value,
        hour_start_value - LAG(hour_start_value) OVER (
            PARTITION BY group_name, metric 
            ORDER BY hour_start
        ) as increment
    FROM distinct_hours
)
SELECT 
    hour_start,
    group_name,
    metric,
    current_value,
    previous_value,
    increment
FROM hourly_with_prev
WHERE hour_start >= '2025-01-01 10:00:00 +0300'
ORDER BY hour_start;