"""Tests on made-up data: no TEPCO figure is stored here."""
import json

import pandas as pd
import pytest

import quality
import tepco
import weather

HEADER = "単位[MW平均],,,供給力\nDATE,TIME,エリア需要,太陽光発電実績,太陽光出力制御量,合計\n"


def made_up(start="2025-05-01", days=2):
    index = pd.date_range(start, periods=48 * days, freq="30min", name="start")
    return pd.DataFrame({"demand": 30_000.0, "solar": 0.0, "solar_curtailed": 0.0, "supply_total": 30_000.0}, index)


def problems(table, end="2025-05-03"):
    result = quality.report(table, pd.Timestamp(end))
    return set(result.loc[result["count"] > 0, "check"])


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "cp932"])
def test_reads_every_encoding(tmp_path, encoding):
    path = tmp_path / "eria_jukyu_202505_03.csv"
    path.write_bytes((HEADER + "2025/5/1,0:00,25000,0,0,25001\n2025/5/1,0:30,24500,0,0,24500\n").encode(encoding))
    table = tepco.read_month(path)
    assert table["demand"].tolist() == [25000, 24500]
    assert table.index[1] == pd.Timestamp("2025-05-01 00:30")


def test_a_renamed_column_stops_the_script(tmp_path):
    path = tmp_path / "x.csv"
    path.write_text(HEADER.replace("エリア需要", "需要") + "2025/5/1,0:00,1,0,0,1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="columns not found"):
        tepco.read_month(path)


def test_a_new_unit_stops_the_script(tmp_path):
    path = tmp_path / "x.csv"
    path.write_text(HEADER.replace("MW平均", "万kWh") + "2025/5/1,0:00,1,0,0,1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="unit"):
        tepco.read_month(path)


def test_a_corrected_file_keeps_the_old_version(tmp_path):
    answers = iter([b"first", b"first", b"corrected"])
    status = [tepco.download(tmp_path, tepco.FIRST_MONTH, fetch=lambda url: next(answers), pause=0)["status"][0]
              for _ in range(3)]
    assert status == ["new", "unchanged", "changed"]
    assert [p.read_bytes() for p in (tmp_path / "replaced").iterdir()] == [b"first"]


def test_clean_data_gives_no_problem():
    assert problems(made_up()) == set()


def test_each_problem_is_found():
    table = made_up()
    assert problems(table.drop(table.index[5])) == {"missing half-hours"}
    assert problems(table.iloc[:-1]) == {"missing half-hours"}
    assert problems(pd.concat([table, table.iloc[[5]]]).sort_index()) == {"duplicated half-hours"}
    for column, value, name in [("demand", 0, "impossible demand"), ("solar", -1, "negative solar"),
                                ("demand", None, "empty values: demand")]:
        broken = table.copy()
        broken.loc[broken.index[5], column] = value
        assert name in problems(broken)
    night = table.copy()
    night.loc[night.index[2], "solar"] = 40
    assert problems(night) == {"solar at night"}


def test_the_final_test_year_is_only_checked_for_its_format():
    table = made_up("2025-12-01")
    table.loc[table.index[2], "solar"] = 40  # would be a warning in the development period
    result = quality.report(pd.concat([made_up("2025-11-29"), table]), pd.Timestamp("2025-12-03"))
    assert set(result["period"]) == {"development", "final test"}
    assert (result.loc[result["period"] == "final test", "level"] == "error").all()
    assert result["count"].sum() == 0


def test_the_weather_run_is_published_before_nine_the_day_before():
    day = pd.Timestamp("2025-05-10")
    start_in_japan = weather.run_for(day) + pd.Timedelta(hours=9)
    assert start_in_japan == pd.Timestamp("2025-05-08 21:00")
    assert start_in_japan + pd.Timedelta(hours=6) < pd.Timestamp("2025-05-09 09:00")


def test_the_weather_covers_exactly_the_day_asked():
    times = pd.date_range("2025-05-08 21:00", periods=96, freq="h").strftime("%Y-%m-%dT%H:%M").tolist()
    place = {"hourly": {"time": times, **{name: [1.0] * 96 for name in weather.VARIABLES}}}
    table = weather.forecast_for(pd.Timestamp("2025-05-10"), fetch=lambda url: json.dumps([place] * 8))
    assert len(table) == 24 * 8
    assert set(table["time"].dt.date) == {pd.Timestamp("2025-05-10").date()}


def test_days_missing_at_the_start_of_a_period_are_found():
    table = pd.concat([made_up("2025-11-29"), made_up("2025-12-03")])  # 1 and 2 December are missing
    result = quality.report(table, pd.Timestamp("2025-12-05"))
    missing = result[(result["check"] == "missing half-hours") & (result["period"] == "final test")]
    assert missing["count"].item() == 96
