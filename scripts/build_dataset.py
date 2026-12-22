"""Сырые ответы POWER/ERA5 → data/grid_monthly.parquet, grid_annual.parquet,
cells.geojson (ячейки, обрезанные по границе), kg_border.geojson, kg_regions.geojson,
cities.csv, city_monthly.parquet, city_annual.parquet."""
import calendar
import json
from pathlib import Path

import numpy as np
import pandas as pd
from shapely.geometry import box, mapping, shape
from shapely.geometry.polygon import orient

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data/raw", ROOT / "data"
DLAT, DLON = 0.5, 0.625
MIN_SHARE = 0.25  # ячейка берётся, если ≥25% её площади внутри страны
VARS = {"T2M": "tmean", "T2M_MAX": "tmax", "T2M_MIN": "tmin",
        "PRECTOTCORR": "precip", "PRECSNOLAND": "snow"}
CITIES = {"Бишкек": (42.87, 74.59, "Чуйская"), "Ош": (40.53, 72.80, "Ошская"),
          "Нарын": (41.43, 75.99, "Нарынская"), "Каракол": (42.49, 78.39, "Иссык-Кульская"),
          "Джалал-Абад": (40.93, 73.00, "Джалал-Абадская"), "Талас": (42.52, 72.24, "Таласская"),
          "Баткен": (40.06, 70.82, "Баткенская")}


def rnd(geom, nd=3):
    """Округление координат GeoJSON — файл в разы легче, точности хватает для карты.
    Внешние контуры — по часовой стрелке: так их ждёт d3 (plotly geo), иначе заливка выворачивается."""
    if geom.geom_type == "Polygon":
        geom = orient(geom, -1.0)
    elif geom.geom_type == "MultiPolygon":
        geom = type(geom)([orient(p, -1.0) for p in geom.geoms])
    g = mapping(geom)
    def r(c):
        return [round(c[0], nd), round(c[1], nd)] if isinstance(c[0], float) else [r(x) for x in c]
    g["coordinates"] = r(g["coordinates"])
    return g


def build_grid():
    border = shape(json.load(open(RAW / "kgz_ADM0.geojson"))["features"][0]["geometry"])
    rows, elev = {}, {}
    for p, col in VARS.items():
        for f in (RAW / f"power_{p}_{b}.json" for b in ("west", "east")):
            for feat in json.load(open(f))["features"]:
                lon, lat, z = feat["geometry"]["coordinates"]
                elev[(lat, lon)] = z
                for k, v in feat["properties"]["parameter"][p].items():
                    if k[4:] == "13" or v is None or v <= -999:
                        continue
                    rows.setdefault((lat, lon, int(k[:4]), int(k[4:])), {})[col] = v
    df = pd.DataFrame([{"lat": a, "lon": b, "year": y, "month": m, **v}
                       for (a, b, y, m), v in rows.items()])
    # отбор ячеек и их геометрия
    cells, feats = [], []
    for (lat, lon) in sorted(elev):
        cell = box(lon - DLON / 2, lat - DLAT / 2, lon + DLON / 2, lat + DLAT / 2)
        part = cell.intersection(border)
        if part.area / cell.area < MIN_SHARE:
            continue
        cid = f"{lat:.2f}_{lon:.3f}"
        cells.append({"cell": cid, "lat": lat, "lon": lon, "elev": round(elev[(lat, lon)])})
        feats.append({"type": "Feature", "id": cid, "properties": {"cell": cid},
                      "geometry": rnd(part.simplify(0.01))})
    cells = pd.DataFrame(cells)
    json.dump({"type": "FeatureCollection", "features": feats}, open(OUT / "cells.geojson", "w"))
    df = df.merge(cells, on=["lat", "lon"])
    days = np.array([calendar.monthrange(y, m)[1] for y, m in zip(df.year, df.month, strict=True)])
    for c in ("precip", "snow"):  # мм/сутки → мм за месяц
        df[c] = (df[c] * days).round(1)
    df = df[["cell", "lat", "lon", "elev", "year", "month", "tmean", "tmax", "tmin", "precip", "snow"]]
    df.sort_values(["cell", "year", "month"]).to_parquet(OUT / "grid_monthly.parquet", index=False)
    ann = (df.groupby(["cell", "lat", "lon", "elev", "year"])
             .agg(tmean=("tmean", "mean"), tmax=("tmax", "mean"), tmin=("tmin", "mean"),
                  precip=("precip", "sum"), snow=("snow", "sum"), n=("month", "size"))
             .reset_index())
    assert (ann.n == 12).all(), "есть неполные годы"
    ann.drop(columns="n").round(2).to_parquet(OUT / "grid_annual.parquet", index=False)
    print(f"сетка: {len(cells)} ячеек, {df.year.min()}–{df.year.max()}, {len(df)} строк")
    for src, dst in (("kgz_ADM0", "kg_border"), ("kgz_ADM1", "kg_regions")):
        gj = json.load(open(RAW / f"{src}.geojson"))
        for f in gj["features"]:
            f["geometry"] = rnd(shape(f["geometry"]).simplify(0.005))
            f["properties"] = {"name": f["properties"].get("shapeName")}
        json.dump(gj, open(OUT / f"{dst}.geojson", "w"), ensure_ascii=False)
    return cells


def build_cities(cells):
    rows = []
    for name, (lat, lon, region) in CITIES.items():
        f = RAW / f"era5_city_{name}.json"
        near = cells.iloc[((cells.lat - lat) ** 2 + (cells.lon - lon) ** 2).idxmin()].cell
        rows.append(dict(city=name, lat=lat, lon=lon, region=region, cell=near, era5=f.exists()))
    pd.DataFrame(rows).to_csv(OUT / "cities.csv", index=False)
    frames, daily = [], []
    for name in CITIES:
        f = RAW / f"era5_city_{name}.json"
        if not f.exists():
            print("нет ERA5 для", name)
            continue
        d = json.load(open(f))
        x = pd.DataFrame(d["daily"]).rename(columns={"temperature_2m_mean": "tmean",
                         "precipitation_sum": "precip", "snowfall_sum": "snow"})
        x["time"] = pd.to_datetime(x.time)
        # см снега → мм водного эквивалента (Open-Meteo: 7 см ≈ 10 мм); сухой снег легче, поэтому
        # фиксированный коэффициент иногда даёт снег больше всех осадков — водный эквивалент не может их превышать
        x["snow"] = np.minimum(x.snow * 10 / 7, x.precip)
        m = (x.groupby([x.time.dt.year.rename("year"), x.time.dt.month.rename("month")])
               .agg(tmean=("tmean", "mean"), precip=("precip", "sum"), snow=("snow", "sum"))
               .reset_index())
        daily.append(x.assign(city=name)[["city", "time", "tmean", "precip", "snow"]])
        m.insert(0, "city", name)
        m["elev"] = d["elevation"]
        frames.append(m)
    # суточные ряды — для климатических дней
    pd.concat(daily).round({"tmean": 1, "precip": 1, "snow": 1}).to_parquet(OUT / "city_daily.parquet", index=False)
    cm = pd.concat(frames).round(2)
    cm.to_parquet(OUT / "city_monthly.parquet", index=False)
    ca = cm.groupby(["city", "year"]).agg(tmean=("tmean", "mean"), precip=("precip", "sum"),
                                           snow=("snow", "sum"), elev=("elev", "first")).reset_index()
    ca.round(2).to_parquet(OUT / "city_annual.parquet", index=False)
    print("города ERA5:", sorted(cm.city.unique()))


if __name__ == "__main__":
    build_cities(build_grid())
    from validate_data import validate
    validate(OUT)
