"""The workbook of the Power BI report: links that work, and values that agree with the published results."""
import pandas as pd

import powerbi
from compare_models import OUT


def test_links_between_tables():
    tables = powerbi.build_tables()
    dates, names = tables["dim_date"]["date"], tables["dim_forecast"]["forecast"]
    assert dates.is_unique and names.is_unique
    assert len(dates) == (dates.max() - dates.min()).days + 1
    for name in ("fact_errors", "fact_cost", "fact_daily"):
        assert tables[name]["date"].isin(dates).all(), name
    for name in ("fact_errors", "fact_cost"):
        assert tables[name]["forecast"].isin(names).all(), name
        assert not tables[name].duplicated(["date", "forecast"]).any(), name


def test_check_values_agree_with_the_final_test():
    values = powerbi.check_values(powerbi.build_tables())
    final = pd.read_csv(OUT / "final_score.csv").query("group == 'all days'").set_index("rule")
    assert values.at["Final test", "Error of the model (MW)"] == f"{final.at['main model', 'mae_mw']:,.0f}"
    assert values.at["Final test", "Error of the simple rule (MW)"] == f"{final.at['last_similar_day', 'mae_mw']:,.0f}"


def test_next_day_is_the_last_forecast():
    tables = powerbi.build_tables()
    hours, last = tables["fact_next_day"], tables["fact_daily"].iloc[-1]
    assert len(hours) == 48 and hours["start"].is_unique
    assert (hours["start"].dt.normalize() == last["date"]).all()
    hourly = hours.groupby(hours["start"].dt.hour)["forecast_gw"].mean()  # the published peak is the average of one hour
    assert abs(hourly.max() * 1000 - last["peak_mw"]) < 1 and hourly.idxmax() == last["peak_hour"]
    assert (hours["low_80_gw"] <= hours["forecast_gw"]).all() and (hours["forecast_gw"] <= hours["high_80_gw"]).all()
