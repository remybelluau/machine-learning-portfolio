-- Where does each carmaker gain or lose volume?
-- Production of the last 12 months against the 12 months before. Comparing
-- full years removes the effect of seasons.

WITH last_month AS (
    SELECT max(month_start) AS m FROM vehicles WHERE indicator = 'production'
),
periods AS (
    SELECT
        maker,
        region,
        region_order,
        sum(units) FILTER (WHERE month_start >  m - INTERVAL 12 MONTH) AS last_12_months,
        sum(units) FILTER (WHERE month_start <= m - INTERVAL 12 MONTH) AS previous_12_months
    FROM vehicles, last_month
    WHERE indicator = 'production' AND month_start > m - INTERVAL 24 MONTH
    GROUP BY ALL
)
SELECT
    maker,
    region,
    last_12_months,
    previous_12_months,
    last_12_months - previous_12_months AS change_units,
    round(100.0 * last_12_months / nullif(previous_12_months, 0) - 100, 1) AS change_pct,
    round(100.0 * last_12_months / sum(last_12_months) OVER (PARTITION BY maker), 1) AS share_of_maker_pct,
    rank() OVER (ORDER BY last_12_months - previous_12_months DESC) AS growth_rank
FROM periods
WHERE last_12_months > 0 OR previous_12_months > 0
ORDER BY growth_rank;
