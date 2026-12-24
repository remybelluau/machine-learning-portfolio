-- How does the powertrain mix change, and how many cars still need a fuel tank?
-- JADA data: new passenger cars registered in Japan, kei cars excluded. The
-- current year stops at the latest month.

WITH yearly AS (
    SELECT maker, calendar_year, powertrain, has_fuel_tank, sum(units) AS units
    FROM vehicles
    WHERE indicator = 'registrations' AND in_scope
    GROUP BY ALL
)
SELECT
    coalesce(maker, 'Three carmakers') AS maker,
    calendar_year,
    sum(units) AS registrations,
    round(100.0 * sum(units) FILTER (WHERE powertrain = 'petrol') / sum(units), 1) AS petrol_pct,
    round(100.0 * sum(units) FILTER (WHERE powertrain = 'diesel') / sum(units), 1) AS diesel_pct,
    round(100.0 * sum(units) FILTER (WHERE powertrain = 'HEV') / sum(units), 1) AS hybrid_pct,
    round(100.0 * sum(units) FILTER (WHERE powertrain = 'PHEV') / sum(units), 1) AS plug_in_hybrid_pct,
    round(100.0 * sum(units) FILTER (WHERE powertrain = 'BEV') / sum(units), 1) AS battery_electric_pct,
    round(100.0 * sum(units) FILTER (WHERE powertrain = 'FCEV') / sum(units), 2) AS hydrogen_pct,
    round(100.0 * sum(units) FILTER (WHERE has_fuel_tank) / sum(units), 1) AS with_fuel_tank_pct
FROM yearly
GROUP BY GROUPING SETS ((maker, calendar_year), (calendar_year))
ORDER BY grouping(maker), maker, calendar_year;
