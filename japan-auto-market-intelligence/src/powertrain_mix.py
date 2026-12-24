"""Share of electric and plug-in cars by carmaker and market, from public files.

Toyota and Honda publish their electrified sales, Nissan its sales by model.
JADA is not used here, so the results can be published.

Two periods are compared: the year to date, and the same months of last year.
"""

from pathlib import Path

import pandas as pd

import collect_honda
import collect_toyota
from config import CHINA, EUROPE, JAPAN, NORTH_AMERICA, PRODUCTION_REGIONS, RAW_DIR, REFERENCE_DIR, REST
from download import source_name
from tidy import edition_month, to_units

MIX_COLUMNS = ["maker", "market", "period", "start", "end", "sales", "without_tank", "plug_in_hybrid", "detail",
               "source_file"]


def latest_file(maker: str) -> Path:
    return max((RAW_DIR / maker).glob(f"{maker}_*.xlsx"), key=lambda path: path.stem)


def windows(last_month: pd.Timestamp, calendar: bool = False) -> dict[str, pd.DatetimeIndex]:
    """Fiscal year to date if it has 6 months or more, else calendar year to date."""
    start = pd.Timestamp(last_month.year - (last_month.month < 4), 4, 1)
    if calendar or len(pd.date_range(start, last_month, freq="MS")) < 6:
        start = pd.Timestamp(last_month.year, 1, 1)
    recent = pd.date_range(start, last_month, freq="MS")
    return {"recent": recent, "year_before": recent - pd.DateOffset(years=1)}


def _row(maker, market, period, months, sales, without_tank, plug_in, detail, path) -> dict:
    return dict(zip(MIX_COLUMNS, (maker, market, period, months[0], months[-1], int(sales), int(round(without_tank)),
                                  int(round(plug_in)), detail, source_name(path))))


def read_toyota(path: Path) -> list[dict]:
    """Toyota only splits electric and plug-in cars between Japan and abroad."""
    last_month = edition_month(path.stem.split("_")[1])
    sheets = pd.read_excel(path, sheet_name=None, header=None, engine="calamine")
    electrified = next(sheet for name, sheet in sheets.items() if "Electrified" in name)
    sales = sheets["Sales by country or region"]
    columns = {"electrified": collect_toyota._month_columns(electrified, last_month),
               "sales": collect_toyota._month_columns(sales, last_month)}

    def blocks(word: str) -> int:
        """Row of the title of a block, such as 'PHEV'."""
        return next(row for row in range(len(electrified)) if collect_toyota._label(electrified, row) == word)

    def total(sheet, name: str, row: int, months) -> int:
        return sum(to_units(sheet.iat[row, columns[name][month]]) for month in months)

    rows = []
    for period, months in windows(last_month).items():
        world = total(sales, "sales", collect_toyota._find_row(sales, "Worldwidesales"), months)
        japan = total(sales, "sales", collect_toyota._find_row(sales, "日本/Japan", exact=True), months)
        # In each block: worldwide, then Japan (2 rows below), then abroad (4 rows below)
        for markets, position, size in (([JAPAN], 3, japan), (PRODUCTION_REGIONS[1:], 5, world - japan)):
            units = {name: total(electrified, "electrified", blocks(name) + position, months)
                     for name in ("PHEV", "BEV", "FCEV")}
            detail = "Japan" if markets == [JAPAN] else "Average of all markets outside Japan"
            rows += [_row("Toyota", market, period, months, size, units["BEV"] + units["FCEV"], units["PHEV"], detail,
                          path) for market in markets]
    return rows


HONDA_MARKETS = {JAPAN: ["日本/Japan"], NORTH_AMERICA: ["北米/NorthAmerica"], EUROPE: ["欧州/Europe"],
                 CHINA: ["中国/China"], REST: ["南米/SouthAmerica", "中東＆アフリカ", "アジア＆オセアニア"]}


def _honda_electrified(sheet: pd.DataFrame, last_month: pd.Timestamp) -> pd.DataFrame:
    """One row per month, market and powertrain. The label of the market is in column 1."""
    text, rows, year, columns, market = collect_honda._text, [], None, {}, None
    for row in range(len(sheet)):
        cells = [text(cell) for cell in sheet.iloc[row]]
        if any(cell.endswith("/Jan.") for cell in cells):
            columns = {number: column for column, cell in enumerate(cells)
                       for name, number in collect_honda.MONTH_NUMBERS.items() if cell.endswith(("/" + name, f"/{name}."))}
            year, market = str(sheet.iat[row - 2, columns[1]]).split(".")[0], None
        elif cells[1]:
            market = cells[1]
        elif cells[2] and market and year and year.isdigit():
            for number, column in columns.items():
                month = pd.Timestamp(int(year), number, 1)
                if month <= last_month:
                    rows.append((month, market, cells[2], to_units(sheet.iat[row, column])))
    return pd.DataFrame(rows, columns=["month", "label", "powertrain", "units"])


def read_honda(path: Path) -> list[dict]:
    last_month = edition_month(path.stem.split("_")[1])
    sheets = pd.read_excel(path, sheet_name=None, header=None, engine="calamine")
    electrified = _honda_electrified(sheets["販売（電動車）_Sales (Electrification)"], last_month)
    sales = dict(collect_honda._recent_months(sheets["販売_Sales"], last_month))
    rows = []
    for period, months in windows(last_month).items():
        for market, labels in HONDA_MARKETS.items():
            size = sum(collect_honda._pick(sales[month], label) for month in months for label in labels)
            found = electrified[electrified["month"].isin(months)
                                & electrified["label"].apply(lambda text: any(text.startswith(x) for x in labels))]
            units = found.groupby("powertrain")["units"].sum()
            # "HEV/PHEV" (North America, 2025) and "HEV/BEV" (South America) are
            # not split by Honda: they count as hybrids, with a standard tank.
            without_tank = units.reindex(["BEV", "BEV/FCEV"]).sum()
            rows.append(_row("Honda", market, period, months, size, without_tank, units.get("PHEV", 0), market, path))
    return rows


def read_nissan(path: Path) -> list[dict]:
    """Nissan: each model is classified in data/reference/nissan_models.csv."""
    last_month = edition_month(path.stem.split("_")[1])
    models = pd.read_csv(REFERENCE_DIR / "nissan_models.csv").set_index("model")
    # Kei cars are left out in Japan: Nissan does not count them in its own production.
    markets = {"Japan": (JAPAN, "Registered Vehicle", "Models sold in Japan, without kei cars"),
               "US": (NORTH_AMERICA, "U.S. Grand Total", "Models sold in the United States"),
               "Europe": (EUROPE, "Europe Grand Total", "Models sold in Europe"),
               "China": (CHINA, "China Grand Total", "Models sold in China")}
    rows = []
    for name, (market, total_label, detail) in markets.items():
        sheet = pd.read_excel(path, sheet_name=name, header=None, engine="calamine")
        periods = windows(last_month, calendar=market == CHINA)  # China is only published by calendar year
        wanted = "CYTD" if periods["recent"][0].month == 1 else "FYTD"
        column = next(column for row in range(6) for column in range(sheet.shape[1])
                      if str(sheet.iat[row, column]).startswith(wanted))
        table = {}
        for row in range(5, len(sheet)):
            label = next((str(cell).strip() for cell in sheet.iloc[row, :5] if isinstance(cell, str)), "")
            if label.startswith(total_label):
                label = "total"
            table.setdefault(label, [to_units(cell) if isinstance(cell, (int, float)) else 0
                                     for cell in sheet.iloc[row, column:column + 2]])
        for position, (period, months) in enumerate(periods.items()):
            units = pd.Series({model: values[position] for model, values in table.items()})
            known = models.join(units.rename("units")).fillna({"units": 0})
            if market == JAPAN:
                known = known.drop(index=["Sakura", "Clipper EV"], errors="ignore")
            rows.append(_row("Nissan", market, period, months, units["total"],
                             (known["bev_share"] * known["units"]).sum(), (known["phev_share"] * known["units"]).sum(),
                             detail, path))
    return rows


def collect() -> pd.DataFrame:
    """Mix of the three carmakers, with the shares in %."""
    table = pd.DataFrame(read_toyota(latest_file("toyota")) + read_honda(latest_file("honda"))
                         + read_nissan(latest_file("nissan")))
    for column in ("without_tank", "plug_in_hybrid"):
        table[f"{column}_pct"] = (100 * table[column] / table["sales"]).round(2)
    return table
