-- SQL#4: Статистики по группе с мин/макс за календарные сутки
WITH daily_stats AS (
    SELECT 
        (ts AT TIME ZONE 'Europe/Moscow')::date as calendar_date,
        group_name,
        MIN(value) as daily_min,
        MAX(value) as daily_max
    FROM demo_schema.demo_metrics
    WHERE group_name = 'host-1' -- Здесь подставляется значение группы
      AND ts >= '2025-01-01 00:00:00 +0300' 
      AND ts < '2025-01-03 00:00:00 +0300'
    GROUP BY 1, 2
),
detailed_data AS (
    SELECT 
        ts,
        group_name,
        metric,
        value,
        (ts AT TIME ZONE 'Europe/Moscow')::date as calendar_date
    FROM demo_schema.demo_metrics
    WHERE group_name = 'host-1' -- Здесь подставляется значение группы
      AND ts >= '2025-01-01 00:00:00 +0300' 
      AND ts < '2025-01-03 00:00:00 +0300'
)
SELECT 
    dd.ts,
    dd.group_name,
    dd.metric,
    dd.value,
    dd.calendar_date,
    ds.daily_min,
    ds.daily_max
FROM detailed_data dd
LEFT JOIN daily_stats ds 
    ON dd.calendar_date = ds.calendar_date 
    AND dd.group_name = ds.group_name
ORDER BY dd.ts;