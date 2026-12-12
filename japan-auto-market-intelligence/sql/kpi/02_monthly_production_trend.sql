-- What is the trend of each carmaker?
-- Worldwide production by month, with growth on one year and a rolling total
-- of 12 months, which shows the trend without the seasons.

WITH monthly AS (
    SELECT maker, month_start, sum(units) AS units
    FROM vehicles
    WHERE indicator = 'production'
    GROUP BY ALL
)
SELECT
    maker,
    month_start,
    units,
    round(100.0 * units / nullif(lag(units, 12) OVER by_maker, 0) - 100, 1) AS growth_on_one_year_pct,
    CASE WHEN count(*) OVER rolling = 12 THEN sum(units) OVER rolling END AS rolling_12_months
FROM monthly
WINDOW
    by_maker AS (PARTITION BY maker ORDER BY month_start),
    rolling  AS (PARTITION BY maker ORDER BY month_start ROWS BETWEEN 11 PRECEDING AND CURRENT ROW)
ORDER BY maker, month_start;
