"""Данные для сайта-презентации: presentation/data.js (window.DATA) и presentation/qr.png.
Сайт открывается двойным кликом по presentation/index.html без интернета и сервера.
Запуск: python scripts/make_web_deck.py"""
import json
import math
import os
import shutil
from pathlib import Path

import pandas as pd
from plotly.colors import sample_colorscale

ROOT = Path(__file__).resolve().parents[1]
D, APP = ROOT / "data", ROOT / "data/app"
OUT = Path(os.environ.get("PRESENTATION_DIR", ROOT / "presentation"))  # тесты пишут во временную папку
LON0, LAT0 = 74.8, 41.3  # центр страны: проекция «градусы × cos(широты)», для 3D хватает
K = math.cos(math.radians(LAT0))


def xy(lon, lat):
    return [round((lon - LON0) * K, 4), round(lat - LAT0, 4)]


def rings(geom):
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    return [[xy(*p) for p in poly[0]] for poly in polys]  # только внешние контуры


def rgb(c):
    return [int(float(v)) for v in c[c.index("(") + 1:-1].split(",")]


def build():
    S = json.loads((APP / "summary.json").read_text(encoding="utf-8"))
    cs = pd.read_parquet(APP / "cell_stats.parquet").set_index("cell")
    cy = pd.read_parquet(APP / "cell_year.parquet").pivot(index="cell", columns="year", values="t_anom")
    geo = json.loads((D / "cells.geojson").read_text(encoding="utf-8"))
    border = json.loads((D / "kg_border.geojson").read_text(encoding="utf-8"))
    cities = pd.read_csv(D / "cities.csv")
    ca = pd.read_parquet(D / "city_annual.parquet")
    nat = ca.groupby("year").tmean.mean()
    nat = nat - nat.loc[1951:1980].mean()
    bt = pd.read_parquet(APP / "backtest.parquet").set_index("model")
    fc = pd.read_parquet(APP / "forecast_country.parquet").set_index("year")
    src = pd.read_parquet(APP / "sources_compare.parquet").set_index("city")
    iso = pd.read_parquet(APP / "isotherm.parquet")
    hydro = pd.read_csv(D / "raw/ext/owid_hydro_share_kgz.csv").iloc[-1]
    order = ["Бишкек", "Ош", "Джалал-Абад", "Талас", "Нарын", "Каракол", "Баткен"]
    best = S["best_model"]
    data = dict(
        S=S,
        years=[int(y) for y in cy.columns],
        cells=[dict(id=f["id"], rings=rings(f["geometry"]), elev=float(cs.loc[f["id"], "elev"]),
                    trend=round(float(cs.loc[f["id"], "tr_tmean"]), 3), sig=bool(cs.loc[f["id"], "p_tmean"] < .05),
                    anom=[round(float(v), 2) for v in cy.loc[f["id"]]]) for f in geo["features"]],
        border=[r for f in border["features"] for r in rings(f["geometry"])],
        cities=[dict(name=r.city, xy=xy(r.lon, r.lat)) for r in cities.itertuples()],
        nat=dict(years=[int(y) for y in nat.index], anom=[round(float(v), 3) for v in nat]),
        backtest=[dict(model=m, mae=round(float(bt.loc[m, "среднее"]), 3), best=m == best,
                       base=m in ("Персистенция", "Климатология 10 лет", "Тренд с 1940", "Тренд с 1975"))
                  for m in bt["среднее"].sort_values().index],
        forecast=dict(years=list(range(2026, 2051)), mean=[round(float(fc.loc[y, best]), 3) for y in range(2026, 2051)],
                      lo=[round(float(fc.loc[y, "lo"]), 3) for y in range(2026, 2051)],
                      hi=[round(float(fc.loc[y, "hi"]), 3) for y in range(2026, 2051)]),
        sources=[dict(city=c, era5=round(float(src.loc[c, "trend_era5"]), 3),
                      merra=round(float(src.loc[c, "trend_merra"]), 3)) for c in order],
        iso=dict(years=[int(y) for y in iso.year], h0=[round(float(v)) for v in iso.h0]),
        hydro=dict(share=round(float(hydro.Hydropower)), year=int(hydro.Year)),
        scale=[rgb(c) for c in sample_colorscale("RdBu_r", [i / 20 for i in range(21)])],
        url=(ROOT / "report/app_url.txt").read_text().strip() if (ROOT / "report/app_url.txt").exists() else "",
    )
    OUT.mkdir(exist_ok=True)
    (OUT / "data.js").write_text("window.DATA = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n",
                                 encoding="utf-8")
    if (ROOT / "report/qr.png").exists():
        shutil.copy(ROOT / "report/qr.png", OUT / "qr.png")
    print("ok", OUT / "data.js", (OUT / "data.js").stat().st_size // 1024, "КБ,", len(data["cells"]), "ячеек")


if __name__ == "__main__":
    build()
