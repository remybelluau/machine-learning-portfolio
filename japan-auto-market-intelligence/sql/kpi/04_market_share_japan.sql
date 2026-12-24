-- Who wins market share in Japan? (JADA data)
-- New passenger cars, kei cars excluded. "Imported" also holds the cars that
-- Japanese brands build abroad. The current year is compared with the
-- same months of the year before, not with the full year.

WITH last_month AS (
    SELECT max(month_start) AS m FROM vehicles WHERE indicator = 'registrations'
),
same_months AS (
    SELECT maker, calendar_year, sum(units) AS units
    FROM vehicles, last_month
    WHERE indicator = 'registrations' AND month_number <= month(m)
    GROUP BY ALL
),
shares AS (
    SELECT
        *,
        100.0 * units / sum(units) OVER (PARTITION BY calendar_year) AS share
    FROM same_months
)
SELECT
    calendar_year,
    maker,
    units,
    round(share, 1) AS share_pct,
    round(share - lag(share) OVER (PARTITION BY maker ORDER BY calendar_year), 1) AS change_in_points
FROM shares
QUALIFY calendar_year = max(calendar_year) OVER ()
ORDER BY share DESC;
