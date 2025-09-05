-- SQL#1: Топ-3 значения для каждой метрики и группы за период
WITH metric_groups AS (
    SELECT DISTINCT metric, group_name
    FROM demo_schema.demo_metrics
),
period_data AS (
    SELECT 
        ts,
        group_name,
        metric,
        value,
        ROW_NUMBER() OVER (PARTITION BY metric, group_name ORDER BY value DESC) as rank
    FROM demo_schema.demo_metrics
    WHERE ts >= '2025-01-01 10:00:00 +0300' 
      AND ts < '2025-01-01 11:00:00 +0300'
)
SELECT 
    mg.metric,
    mg.group_name,
    pd.ts,
    pd.value
FROM metric_groups mg
LEFT JOIN period_data pd 
    ON mg.metric = pd.metric 
    AND mg.group_name = pd.group_name 
    AND pd.rank <= 3
ORDER BY mg.metric, mg.group_name, pd.value DESC NULLS LAST;