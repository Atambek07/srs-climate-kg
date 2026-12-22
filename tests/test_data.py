import json
import sys

import pandas as pd
from conftest import ROOT

sys.path.insert(0, str(ROOT / "scripts"))
from validate_data import problems  # noqa: E402

APP = ROOT / "data" / "app"


def test_source_data_invariants():
    assert problems() == []


def test_app_data_files_exist():
    for f in ["summary.json", "methods.json", "clusters.json", "cell_stats.parquet", "cell_year.parquet",
              "city_stats.parquet", "forecast_country.parquet", "backtest.parquet", "sources_compare.parquet",
              "isotherm.parquet", "city_days.parquet", "corr.parquet"]:
        assert (APP / f).exists(), f


def test_summary_numbers_are_sane():
    s = json.loads((APP / "summary.json").read_text(encoding="utf-8"))
    assert 0 < s["warming_cities"] < 5
    assert s["fc2035_lo"] < s["fc2035"] < s["fc2035_hi"]
    assert s["fc2050_lo"] < s["fc2050"] < s["fc2050_hi"]
    # интервал расширяется с горизонтом
    assert s["fc2050_hi"] - s["fc2050_lo"] > s["fc2035_hi"] - s["fc2035_lo"]
    assert 0 <= s["grid_sig_share_fdr"] <= s["grid_sig_share"] <= 100
    assert 0 < s["snow_share_now"] < s["snow_share_then"] < 100


def test_cells_geojson_matches_grid():
    geo = json.loads((ROOT / "data" / "cells.geojson").read_text(encoding="utf-8"))
    cells = {f["id"] if "id" in f else f["properties"]["cell"] for f in geo["features"]}
    grid = set(pd.read_parquet(APP / "cell_stats.parquet").cell)
    assert cells == grid
