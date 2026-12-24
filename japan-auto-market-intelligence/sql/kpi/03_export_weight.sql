-- How much of the production in Japan depends on exports?
-- By Japanese fiscal year (April to March). A supplier in Japan depends on
-- foreign demand when this share is high. Cars built one month can be shipped
-- the next one, and Toyota also counts kits for assembly abroad in its
-- production, so the share is approximate.

WITH by_year AS (
    SELECT
        maker,
        fiscal_year,
        fiscal_label,
        count(DISTINCT month_start) AS months,
        sum(units) FILTER (WHERE indicator = 'production' AND region = 'Japan') AS built_in_japan,
        sum(units) FILTER (WHERE indicator = 'exports') AS exported,
        sum(units) FILTER (WHERE indicator = 'exports' AND region = 'North America') AS exported_to_north_america
    FROM vehicles
    WHERE indicator IN ('production', 'exports')
    GROUP BY ALL
)
SELECT
    maker,
    fiscal_label,
    months,                                -- below 12: incomplete year
    built_in_japan,
    exported,
    round(100.0 * exported / built_in_japan, 1) AS export_share_pct,
    round(100.0 * exported_to_north_america / exported, 1) AS north_america_share_of_exports_pct
FROM by_year
-- Keep complete years and the current one. FY2018 only has three months.
QUALIFY months = 12 OR fiscal_year = max(fiscal_year) OVER ()
ORDER BY maker, fiscal_year;
