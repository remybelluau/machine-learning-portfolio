"""The cost of an error, on cases small enough to be checked by hand, and the reading of the price files."""
import pandas as pd
import pytest

import prices
from cost import cost

INDEX = pd.date_range("2025-01-01", periods=4, freq="30min")


def test_cost_by_hand():
    price = pd.DataFrame({"spot": 10.0, "shortage": 30.0, "surplus": [6.0, 6.0, 6.0, 14.0]}, INDEX)
    demand = pd.Series([100.0, 100, 100, 100], INDEX)
    forecast = pd.Series([98.0, 102, 100, 102], INDEX)
    # 2 MW during half an hour = 1,000 kWh. Missing: 1,000 x (30 - 10). Left over: 1,000 x (10 - 6), then a gain.
    assert cost(demand, forecast, price).tolist() == [20_000, 4_000, 0, -4_000]


def test_cost_is_the_difference_with_a_perfect_forecast():
    """Same result by counting every yen: purchases of the day before, then the settlement."""
    price = pd.DataFrame({"spot": [10.0, 12, 8, 9], "shortage": [30.0, 5, 9, 200], "surplus": [7.0, 5, 9, 1]}, INDEX)
    demand, forecast = pd.Series([100.0, 90, 80, 95], INDEX), pd.Series([90.0, 95, 70, 99], INDEX)
    bought, used = forecast * 500, demand * 500
    paid = bought * price["spot"] + (used - bought).clip(lower=0) * price["shortage"] - (bought - used).clip(lower=0) * price["surplus"]
    pd.testing.assert_series_equal(cost(demand, forecast, price), paid - used * price["spot"], check_names=False)


def imbalance_file(tokyo_surplus="13.70", tokyo_shortage="15.20") -> bytes:
    areas = ["北海道", "東北", "東京"]
    head = '"日付","時間帯コマ","時間帯_自","時間帯_至",' + ",".join(f'"{name}","変更S"' for name in areas * 2)
    values = ["1", "0", "2", "0", tokyo_surplus, "0", "3", "0", "4", "0", tokyo_shortage, "0"]
    group = ["H", "20250129", "17:07:22", "202412", "", "余剰インバランス料金単価", "", "", "", "", "",
             "不足インバランス料金単価", "", "", "", "", ""]
    lines = ['H,"インバランス料金単価（円/kWh）"', "H,x", ",".join(f'"{name}"' if number else name for number, name in enumerate(group)),
             "T," + head, 'D,"20241201","02","00:30","01:00",' + ",".join(f'"{value}"' for value in values)]
    return "\n".join(lines).encode("cp932")


def test_tokyo_columns_and_half_hour():
    table = prices.read_imbalance(imbalance_file())
    assert table.index[0] == pd.Timestamp("2024-12-01 00:30")
    assert table.iloc[0].to_dict() == {"surplus": 13.7, "shortage": 15.2}


def test_unknown_price_format_is_refused():
    with pytest.raises(ValueError):
        prices.read_imbalance(imbalance_file().replace("円/kWh".encode("cp932"), b"MW"))


def test_day_ahead_price():
    text = "受渡日,時刻コード,システムプライス(円/kWh),エリアプライス東京(円/kWh)\n2024/12/01,48,1.0,12.5\n"
    spot = prices.read_spot(text.encode("cp932"))
    assert spot.index[0] == pd.Timestamp("2024-12-01 23:30") and spot.iloc[0] == 12.5
