import json

import pandas as pd
from conftest import ROOT

APP = ROOT / "data" / "app"


def test_num_russian_format(helpers):
    num = helpers["num"]
    assert num(1.63) == "1,6"
    assert num(0.36, 2, True) == "+0,36"
    assert num(-3.4, 1, True) == "−3,4"  # настоящий минус, не дефис
    assert num(0.0, 1, True) == "+0,0"


def test_pval_formats(helpers):
    pval = helpers["pval"]
    assert pval(0.0) == "< 10⁻¹⁵"
    assert pval(0.0312) == "0,031"
    assert pval(3e-8) == "3·10⁻⁸"
    assert pval(2.5e-4).endswith("10⁻⁴")


def test_best_model_is_min_mean_backtest_mae():
    s = json.loads((APP / "summary.json").read_text(encoding="utf-8"))
    bt = pd.read_parquet(APP / "backtest.parquet").set_index("model")
    assert s["best_model"] == bt["среднее"].idxmin()
    assert abs(s["best_mae"] - bt["среднее"].min()) < 1e-3
    # среднее — честное среднее трёх окон проверки
    windows = [c for c in bt.columns if c != "среднее"]
    assert len(windows) == 3
    assert ((bt[windows].mean(axis=1) - bt["среднее"]).abs() < 2e-3).all()


def test_baselines_present_in_backtest():
    bt = pd.read_parquet(APP / "backtest.parquet").set_index("model")
    for m in ["Персистенция", "Климатология 10 лет", "Тренд с 1940", "Тренд с 1975"]:
        assert m in bt.index


def test_forecast_band_only_in_future():
    fc = pd.read_parquet(APP / "forecast_country.parquet")
    assert fc.loc[fc.year <= 2025, ["lo", "hi"]].isna().all().all()
    fut = fc[fc.year > 2025]
    assert (fut.lo < fut.hi).all()
    width = (fut.hi - fut.lo).to_numpy()
    assert width[-1] > width[0]


def test_city_pvalues_not_rounded_to_zero():
    cs = pd.read_parquet(APP / "city_stats.parquet")
    for c in ["p_t", "p_mw", "p_tau"]:
        assert (cs[c] > 0).all(), c  # точный 0 = потеря точности при округлении
