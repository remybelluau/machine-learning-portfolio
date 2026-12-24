-- Fill the star schema. The tables named stg_* ("staging") are the clean CSV
-- files, loaded as they are by src/database.py.

INSERT INTO dim_date
SELECT
    year(m) * 100 + month(m),
    m,
    year(m),
    quarter(m),
    month(m),
    strftime(m, '%b'),
    year(m - INTERVAL 3 MONTH),            -- January to March belong to the year before
    quarter(m - INTERVAL 3 MONTH),
    'FY' || year(m - INTERVAL 3 MONTH)
FROM (
    SELECT unnest(generate_series(min(month), max(month), INTERVAL 1 MONTH))::DATE AS m
    FROM stg_vehicles
);

INSERT INTO dim_maker
SELECT row_number() OVER (), maker, maker_type, in_scope FROM stg_makers;

INSERT INTO dim_region VALUES
    (1, 'Japan', 1),
    (2, 'North America', 2),
    (3, 'Europe', 3),
    (4, 'China', 4),
    (5, 'Rest of the world', 5);

INSERT INTO dim_powertrain
SELECT sort_order, powertrain, powertrain_name, powertrain_group, has_fuel_tank, has_hydrogen_tank, sort_order
FROM stg_powertrains;

INSERT INTO dim_indicator VALUES
    (1, 'production', 'Vehicles built, by region of the plant'),
    (2, 'sales', 'Vehicles sold in Japan, kei cars included (carmakers)'),
    (3, 'exports', 'Vehicles shipped from Japan, by destination. Already counted in production'),
    (4, 'registrations', 'New passenger cars registered in Japan, without kei cars (JADA)');

INSERT INTO dim_product
SELECT row_number() OVER (), product, product_line, powertrains FROM stg_products;

-- LEFT JOIN on purpose: an unknown maker or region gives an empty key, which
-- the NOT NULL rule refuses. An INNER JOIN would lose the row in silence.
INSERT INTO fact_vehicles
SELECT
    d.date_key,
    m.maker_key,
    r.region_key,
    p.powertrain_key,
    i.indicator_key,
    s.vehicle_class,
    s.units,
    s.source_file
FROM stg_vehicles AS s
LEFT JOIN dim_date       AS d ON d.month_start = s.month
LEFT JOIN dim_maker      AS m ON m.maker = s.maker
LEFT JOIN dim_region     AS r ON r.region = s.region
LEFT JOIN dim_powertrain AS p ON p.powertrain = s.powertrain
LEFT JOIN dim_indicator  AS i ON i.indicator = s.indicator;

-- One wide view, to keep the KPI queries short.
CREATE VIEW vehicles AS
SELECT
    d.month_start, d.calendar_year, d.month_number, d.fiscal_year, d.fiscal_label,
    m.maker, m.in_scope,
    r.region, r.sort_order AS region_order,
    p.powertrain, p.powertrain_name, p.has_fuel_tank, p.has_hydrogen_tank, p.sort_order AS powertrain_order,
    i.indicator,
    f.vehicle_class,
    f.units
FROM fact_vehicles AS f
JOIN dim_date       AS d USING (date_key)
JOIN dim_maker      AS m USING (maker_key)
JOIN dim_region     AS r USING (region_key)
JOIN dim_powertrain AS p USING (powertrain_key)
JOIN dim_indicator  AS i USING (indicator_key);
