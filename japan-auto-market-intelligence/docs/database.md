# Database

The clean files are loaded into DuckDB as a star schema: one table of facts, surrounded by the tables that describe
them. Power BI is designed for this shape, and the queries stay short.

```mermaid
erDiagram
    dim_date ||--o{ fact_vehicles : date_key
    dim_maker ||--o{ fact_vehicles : maker_key
    dim_region ||--o{ fact_vehicles : region_key
    dim_powertrain ||--o{ fact_vehicles : powertrain_key
    dim_indicator ||--o{ fact_vehicles : indicator_key
    fact_vehicles {
        int date_key
        int maker_key
        int region_key
        int powertrain_key
        int indicator_key
        string vehicle_class
        int units
        string source_file
    }
    dim_date {
        int date_key
        date month_start
        int calendar_year
        int fiscal_year
    }
    dim_powertrain {
        int powertrain_key
        string powertrain
        bool has_fuel_tank
        bool has_hydrogen_tank
    }
    dim_product {
        int product_key
        string product
        string product_line
    }
```

`dim_product` is not linked yet: the demand for each product is estimated in the C-Power and H2-Power modules.

**One rule:** always filter on one `indicator`. Exports are already part of production, and JADA registrations are part of
sales in Japan, so adding indicators together counts the same car twice.

## KPI queries

| Query in `sql/kpi/` | Question of the sales team | Main SQL techniques |
|---|---|---|
| `01_growth_by_maker_and_region.sql` | Where does each carmaker gain or lose volume? | CTE, `FILTER`, `RANK`, share with a window |
| `02_monthly_production_trend.sql` | What is the trend of each carmaker? | `LAG`, rolling total, named windows |
| `03_export_weight.sql` | How much of the production in Japan depends on exports? | Conditional totals, `QUALIFY` |
| `04_market_share_japan.sql` (JADA) | Who wins market share in Japan? | Same months of each year, share and change in points |
| `05_powertrain_mix.sql` (JADA) | How many cars still need a fuel tank? | `GROUPING SETS` |

```bash
python src/database.py --kpi      # every KPI
python src/database.py --kpi 01   # one KPI
```

Queries 04 and 05 need the JADA data, which is not in this repository: run `python src/update.py` first.

Every KPI is calculated a second time in pandas by `tests/test_database.py`.
