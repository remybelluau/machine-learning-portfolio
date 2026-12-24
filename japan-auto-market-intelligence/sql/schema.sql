-- Star schema: one fact table in the centre, one table per dimension around it.
-- The grain of the fact table is one figure per maker, month, indicator,
-- region, vehicle class and powertrain.

CREATE TABLE dim_date (
    date_key        INTEGER PRIMARY KEY,   -- 202610 for October 2026
    month_start     DATE    NOT NULL UNIQUE,
    calendar_year   INTEGER NOT NULL,
    quarter         INTEGER NOT NULL,
    month_number    INTEGER NOT NULL,
    month_name      VARCHAR NOT NULL,
    fiscal_year     INTEGER NOT NULL,      -- Japanese fiscal year: 2025 = April 2025 to March 2026
    fiscal_quarter  INTEGER NOT NULL,
    fiscal_label    VARCHAR NOT NULL
);

CREATE TABLE dim_maker (
    maker_key   INTEGER PRIMARY KEY,
    maker       VARCHAR NOT NULL UNIQUE,
    maker_type  VARCHAR NOT NULL,
    in_scope    BOOLEAN NOT NULL           -- carmakers studied in version 1
);

CREATE TABLE dim_region (
    region_key  INTEGER PRIMARY KEY,
    region      VARCHAR NOT NULL UNIQUE,
    sort_order  INTEGER NOT NULL
);

CREATE TABLE dim_powertrain (
    powertrain_key     INTEGER PRIMARY KEY,
    powertrain         VARCHAR NOT NULL UNIQUE,
    powertrain_name    VARCHAR NOT NULL,
    powertrain_group   VARCHAR NOT NULL,
    has_fuel_tank      BOOLEAN,            -- empty when unknown
    has_hydrogen_tank  BOOLEAN,
    sort_order         INTEGER NOT NULL
);

CREATE TABLE dim_indicator (
    indicator_key  INTEGER PRIMARY KEY,
    indicator      VARCHAR NOT NULL UNIQUE,
    description    VARCHAR NOT NULL
);

-- Not linked to the facts yet: the demand for each product is estimated in the
-- C-Power and H2-Power modules.
CREATE TABLE dim_product (
    product_key   INTEGER PRIMARY KEY,
    product       VARCHAR NOT NULL UNIQUE,
    product_line  VARCHAR NOT NULL,
    powertrains   VARCHAR NOT NULL
);

CREATE TABLE fact_vehicles (
    date_key        INTEGER NOT NULL REFERENCES dim_date,
    maker_key       INTEGER NOT NULL REFERENCES dim_maker,
    region_key      INTEGER NOT NULL REFERENCES dim_region,
    powertrain_key  INTEGER NOT NULL REFERENCES dim_powertrain,
    indicator_key   INTEGER NOT NULL REFERENCES dim_indicator,
    vehicle_class   VARCHAR NOT NULL,
    units           INTEGER NOT NULL CHECK (units >= 0),
    source_file     VARCHAR NOT NULL,
    PRIMARY KEY (date_key, maker_key, region_key, powertrain_key, indicator_key, vehicle_class)
);
