"""3D-рендеры рельефа Кыргызстана для слайдов: report/render/*.png (3840×2160).
Тот же рельеф, что на странице «3D-обзор»: высота столбика — высота ячейки MERRA-2, цвет — тренд или аномалия года.
Нужен интернет (deck.gl и подложка CARTO грузятся с CDN) и системный Chrome. Запуск: python scripts/render_3d.py"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pydeck as pdk
from PIL import Image
from playwright.sync_api import sync_playwright
from plotly.colors import sample_colorscale

ROOT = Path(__file__).resolve().parents[1]
D, OUT = ROOT / "data", ROOT / "report" / "render"
CHROME = sys.argv[1] if len(sys.argv) > 1 else "/usr/bin/google-chrome"
NOLABELS = "https://basemaps.cartocdn.com/gl/dark-matter-nolabels-gl-style/style.json"
GEO = json.loads((D / "cells.geojson").read_text(encoding="utf-8"))
BORDER = json.loads((D / "kg_border.geojson").read_text(encoding="utf-8"))
CS = pd.read_parquet(D / "app" / "cell_stats.parquet").set_index("cell")
CY = pd.read_parquet(D / "app" / "cell_year.parquet")


def rgb(c):
    return [int(float(v)) for v in c[c.index("(") + 1:-1].split(",")]


def border_paths():
    paths = []
    for f in BORDER["features"]:
        g = f["geometry"]
        for poly in ([g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]):
            paths += [{"path": ring} for ring in poly]
    return paths


def deck(values, rng, view):
    scaled = ((values.clip(*rng) - rng[0]) / (rng[1] - rng[0])).tolist()
    cols = dict(zip(values.index, sample_colorscale("RdBu_r", scaled), strict=True))
    feats = [dict(f, properties=dict(color=rgb(cols[f["id"]]), elev=float(CS.loc[f["id"], "elev"])))
             for f in GEO["features"]]
    return pdk.Deck(
        layers=[pdk.Layer("GeoJsonLayer", {"type": "FeatureCollection", "features": feats}, extruded=True,
                          get_fill_color="properties.color", get_elevation="properties.elev", elevation_scale=22,
                          get_line_color=[11, 16, 32], line_width_min_pixels=1),
                pdk.Layer("PathLayer", border_paths(), get_path="path", get_color=[255, 255, 255, 200],
                          width_min_pixels=3)],
        initial_view_state=pdk.ViewState(**view), map_style=NOLABELS)


# одинаковая камера у кадров 1985 и 2025 — между ними в PowerPoint работает переход Morph
# страна — в правой части кадра: слева на слайдах текст
HERO = dict(latitude=40.9, longitude=71.3, zoom=6.05, pitch=52, bearing=-14)
SIDE = dict(latitude=41.15, longitude=72.2, zoom=5.95, pitch=64, bearing=24)
anom = lambda y: CY[CY.year == y].set_index("cell").t_anom  # noqa: E731
SHOTS = {
    "trend_hero": (CS.tr_tmean, (-.5, .5), HERO),
    "trend_side": (CS.tr_tmean, (-.5, .5), SIDE),
    "anom_1985": (anom(1985), (-2.5, 2.5), HERO),
    "anom_2025": (anom(2025), (-2.5, 2.5), HERO),
}


def tint(path, bg=(11, 16, 32)):
    """Почти чёрный фон подложки → тёмно-синий фон слайдов; линии границ и рельеф не меняются."""
    a = np.asarray(Image.open(path).convert("RGB")).astype(float)
    k = np.clip((a.max(axis=2, keepdims=True) - 14) / 50, 0, 1)  # 0 — фон, 1 — всё, что ярче
    Image.fromarray((a * k + (np.array(bg) + (a - 14).clip(0)) * (1 - k)).clip(0, 255).astype("uint8")).save(path)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, headless=True,
                              args=["--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        page = b.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=2)
        for name, (values, rng, view) in SHOTS.items():
            html = OUT / f"_{name}.html"
            deck(values, rng, view).to_html(str(html), open_browser=False, notebook_display=False)
            for attempt in range(3):  # без кеша подложка иногда не успевает: белый фон → повтор
                page.goto(html.as_uri())
                try:
                    page.wait_for_load_state("networkidle", timeout=40000)
                except Exception as e:  # noqa: BLE001 — кадр без подложки лучше, чем никакого
                    print("подложка не догрузилась:", name, e)
                page.wait_for_timeout(4000 + 4000 * attempt)  # WebGL дорисовывает рельеф
                page.screenshot(path=OUT / f"{name}.png")
                corner = np.asarray(Image.open(OUT / f"{name}.png").convert("L"))[:200, :200].mean()
                if corner < 100:
                    break
                print("белый фон, повтор:", name)
            tint(OUT / f"{name}.png")
            html.unlink()
            print("ok", name)
        b.close()


if __name__ == "__main__":
    main()
