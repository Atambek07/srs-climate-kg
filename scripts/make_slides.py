"""Слайды к защите: report/slides.pptx. Тёмная «кинематографичная» тема: полосы потепления как сквозной мотив,
3D-рендеры рельефа (scripts/render_3d.py), переход Morph 1985 → 2025, нативные графики PowerPoint.
Цифры — из data/app/*.json и parquet. Запуск: python scripts/make_slides.py"""
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
from lxml import etree
from PIL import Image, ImageDraw
from plotly.colors import sample_colorscale
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION, XL_MARKER_STYLE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
APP, SHOT, RENDER = ROOT / "data/app", ROOT / "screenshots", ROOT / "report/render"
OUT = Path(os.environ.get("REPORT_DIR", ROOT / "report"))  # тесты пишут во временную папку
S = json.loads((APP / "summary.json").read_text(encoding="utf-8"))
BT = pd.read_parquet(APP / "backtest.parquet").set_index("model")
FC = pd.read_parquet(APP / "forecast_country.parquet")
SRC = pd.read_parquet(APP / "sources_compare.parquet").set_index("city")
HYDRO = pd.read_csv(ROOT / "data/raw/ext/owid_hydro_share_kgz.csv").iloc[-1]
CA = pd.read_parquet(ROOT / "data/city_annual.parquet")
URL = (OUT / "app_url.txt").read_text().strip() if (OUT / "app_url.txt").exists() else ""
QR = OUT / "qr.png" if (OUT / "qr.png").exists() else ROOT / "report/qr.png"
CITIES = ["Бишкек", "Ош", "Джалал-Абад", "Талас", "Нарын", "Каракол", "Баткен"]

BG, CARD, LINE, TXT, MUTED, WARM, COLD, GREEN, GOLD = (
    "0b1020", "131a33", "263055", "eef1f8", "8f98b3", "ff6b4a", "4aa3ff", "7ccf8a", "ffd166")
HEAD, BODY = "Segoe UI Semibold", "Segoe UI"  # шрифты Windows: проектор на защите, скорее всего, с PowerPoint
NAT = CA.groupby("year").tmean.mean()
NAT = NAT - NAT.loc[1951:1980].mean()


def num(x, nd=1, sign=False):
    s = f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}"
    return s.replace(".", ",").replace("-", "−")


# ---------- картинки ----------
def stripes_png(path, w=3840, h=2160):
    lim = max(abs(np.nanpercentile(NAT, 3)), abs(np.nanpercentile(NAT, 97)))
    cols = sample_colorscale("RdBu_r", ((NAT.clip(-lim, lim) + lim) / (2 * lim)).tolist())
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    step = w / len(cols)
    for i, c in enumerate(cols):
        d.rectangle([round(i * step), 0, round((i + 1) * step), h], fill=tuple(int(float(v)) for v in c[4:-1].split(",")))
    img.save(path)
    return path


def shaded(src, path, until=.6, left=.94, floor=0.0):
    """Затемнение слева направо прямо в картинке: прозрачность в PowerPoint/LibreOffice рисуется по-разному,
    а запечённый градиент выглядит одинаково везде."""
    im = Image.open(src).convert("RGB")
    w, h = im.size
    x = np.linspace(0, 1, w)
    a = np.clip(left * (1 - x / until), floor, 1)[None, :, None]  # доля фона слева, 0 после until
    bg = np.array([int(BG[i:i + 2], 16) for i in (0, 2, 4)], dtype=float)
    out = np.asarray(im, dtype=float) * (1 - a) + bg * a
    Image.fromarray(out.clip(0, 255).astype("uint8")).save(path)
    return path


def phone_png(src, path):
    """Скриншот телефона в рамке-«смартфоне»."""
    shot = Image.open(src)
    shot = shot.crop((0, 0, shot.width, min(shot.height, int(shot.width * 2.05))))
    pad, r = 28, 90
    frame = Image.new("RGBA", (shot.width + 2 * pad, shot.height + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(frame)
    d.rounded_rectangle([0, 0, frame.width - 1, frame.height - 1], r, fill=(30, 36, 58, 255), outline=(70, 80, 110, 255),
                        width=4)
    mask = Image.new("L", shot.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, shot.width - 1, shot.height - 1], r - pad, fill=255)
    frame.paste(shot, (pad, pad), mask)
    frame.save(path)
    return path


# ---------- примитивы слайдов ----------
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
W, H = prs.slide_width, prs.slide_height
N_MAIN = 13


def rgb(h):
    return RGBColor.from_string(h)


def slide(n=None, title=None, kicker=None):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb(BG)
    if n:
        text(s, 12.0, 7.0, 1.1, .35, f"{n:02d} / {N_MAIN}", 11, MUTED, align=PP_ALIGN.RIGHT)
        s.shapes.add_picture(str(STRIPES), 0, H - Emu(Inches(.06)), W, Inches(.06))  # тонкая полоса потепления внизу
    if kicker:
        text(s, .7, .45, 11, .4, kicker.upper(), 12, WARM, HEAD, spacing=2)
    if title:
        text(s, .7, .8, 11.9, 1.0, title, 34, TXT, HEAD)
    return s


def text(s, x, y, w, h, t, size=18, color=TXT, font=BODY, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, spacing=0,
         name=None, line=1.1):
    box = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        box.name = name
    tf = box.text_frame
    tf.word_wrap, tf.vertical_anchor = True, anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, part in enumerate(t.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment, p.line_spacing = align, line
        r = p.add_run()
        r.text = part
        r.font.size, r.font.name, r.font.color.rgb = Pt(size), font, rgb(color)
        if spacing:
            r.font._element.set("spc", str(spacing * 100))
    return box


def rect(s, x, y, w, h, fill=CARD, line=LINE, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=.08, alpha=None):
    r = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    r.fill.solid()
    r.fill.fore_color.rgb = rgb(fill)
    if alpha is not None:  # прозрачность заливки
        sf = r.fill._xPr.find(".//{http://schemas.openxmlformats.org/drawingml/2006/main}srgbClr")
        etree.SubElement(sf, "{http://schemas.openxmlformats.org/drawingml/2006/main}alpha").set("val", str(int(alpha * 1000)))
    if line:
        r.line.color.rgb, r.line.width = rgb(line), Pt(1)
    else:
        r.line.fill.background()
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        r.adjustments[0] = radius
    r.shadow.inherit = False
    return r


def stat(s, x, y, w, value, label, color=WARM, size=54):
    text(s, x, y, w, 1.0, value, size, color, HEAD)
    text(s, x, y + size / 60 + .25, w, 1.2, label, 15, MUTED, line=1.2)


def picture(s, path, x, y, w=None, h=None, name=None):
    kw = {k: Inches(v) for k, v in (("width", w), ("height", h)) if v}
    pic = s.shapes.add_picture(str(path), Inches(x), Inches(y), **kw)
    if name:
        pic.name = name
    return pic


def transition(s, morph=False):
    """Переход: Morph (PowerPoint 2019+/365; в старых версиях — плавное затухание) или затухание."""
    P = "http://schemas.openxmlformats.org/presentationml/2006/main"
    if morph:
        xml = (f'<mc:AlternateContent xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
               f'xmlns:p="{P}"><mc:Choice xmlns:p159="http://schemas.microsoft.com/office/powerpoint/2015/09/main" '
               f'Requires="p159"><p:transition spd="slow" xmlns:p14="http://schemas.microsoft.com/office/powerpoint/2010/main" '
               f'p14:dur="2200"><p159:morph option="byObject"/></p:transition></mc:Choice>'
               f'<mc:Fallback><p:transition spd="slow"><p:fade/></p:transition></mc:Fallback></mc:AlternateContent>')
    else:
        xml = f'<p:transition xmlns:p="{P}" spd="med"><p:fade/></p:transition>'
    el = etree.fromstring(xml)
    clr = s._element.find(f"{{{P}}}clrMapOvr")
    (clr.addnext(el) if clr is not None else s._element.insert(1, el))


def style_chart(ch, size=13):
    ch.font.size, ch.font.name, ch.font.color.rgb = Pt(size), BODY, rgb(MUTED)
    for ax in (ch.category_axis, ch.value_axis):
        ax.format.line.color.rgb = rgb(LINE)
        ax.tick_labels.font.color.rgb = rgb(MUTED)
    ch.value_axis.has_major_gridlines = True
    ch.value_axis.major_gridlines.format.line.color.rgb = rgb("1c2444")


# ---------- сборка ----------
def main():
    global STRIPES
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = OUT / "_slides"
    tmp.mkdir(exist_ok=True)
    STRIPES = stripes_png(tmp / "stripes.png")
    best = S["best_model"]

    # 1. Титул: полосы потепления на весь экран
    s = slide()
    picture(s, shaded(STRIPES, tmp / "title.png", until=1.6, left=.95, floor=.45), 0, 0, 13.333, 7.5)
    text(s, .8, .8, 8, .4, "СРС · НАУЧНЫЕ ВЫЧИСЛЕНИЯ С ИСПОЛЬЗОВАНИЕМ ПО", 12, WARM, HEAD, spacing=2)
    text(s, .8, 1.6, 8.6, 2.6, "Кыргызстан\nтеплеет", 72, TXT, HEAD, line=.95)
    text(s, .8, 4.15, 7.8, 1.2, "Где, насколько и что дальше — по открытым данным\nреанализа 1940–2025 и машинному обучению",
         19, "c9d0e3", line=1.25)
    text(s, .8, 6.3, 8, .8, "Абдисаламов Атамбек · ПИ(б)-4-25 · КГТУ им. И. Раззакова, 2026", 14, MUTED)
    if QR.exists():  # на QR уже есть подпись адреса
        rect(s, 10.35, 4.3, 2.35, 2.55, "ffffff", None, radius=.06)
        picture(s, QR, 10.45, 4.38, w=2.15)
        text(s, 10.35, 6.95, 2.35, .4, "наведите камеру", 12, TXT, align=PP_ALIGN.CENTER)

    # 2. Крючок: одна цифра
    s = slide(2)
    transition(s)
    text(s, 0, 1.3, 13.333, 2.6, f"{num(S['warming_cities'], 1, True)} °C", 150, WARM, HEAD, PP_ALIGN.CENTER)
    text(s, 1.2, 4.3, 10.9, 1.3, "настолько последнее десятилетие (2016–2025) теплее нормы 1951–1980\n"
         "в семи областных центрах Кыргызстана", 22, TXT, align=PP_ALIGN.CENTER, line=1.25)
    text(s, 1.2, 5.75, 10.9, .5, f"самый тёплый год — {S['hottest_year']}: {num(S['hottest_anom'], 1, True)} °C · реанализ ERA5",
         15, MUTED, align=PP_ALIGN.CENTER)

    # 3. Почему это важно
    s = slide(3, "Почему это касается каждого", "проблема")
    transition(s)
    items = [(f"~{HYDRO.Hydropower:.0f}%", f"электроэнергии страны дают ГЭС —\nвыработка зависит от стока рек\n"
              f"(Our World in Data / Ember, {int(HYDRO.Year)})", GOLD),
             (f"{num(S['snow_change_pct'], 0)}%", "снегопада в областных центрах:\n2016–2025 против 1951–1980\n(ERA5)", COLD),
             (f"−{num(-S['spring_change'], 0)} дней", "раньше наступает весна —\nпереход через +5 °C\n(ERA5, 7 центров)", GREEN)]
    for i, (v, t, c) in enumerate(items):
        x = .7 + i * 4.1
        rect(s, x, 2.2, 3.8, 3.9)
        rect(s, x, 2.2, .09, 3.9, c, None, MSO_SHAPE.RECTANGLE)
        stat(s, x + .4, 2.6, 3.3, v, t, c, 42)
    text(s, .7, 6.4, 12, .5, "Данные открыты, но лежат в сырых таблицах на английском. Мы сделали их понятными.", 16, MUTED)

    # 4. 3D: где теплеет быстрее
    s = slide(4)
    transition(s)
    picture(s, shaded(RENDER / "trend_hero.png", tmp / "hero.png", until=.55), 0, 0, 13.333, 7.5)
    text(s, .7, .55, 6, .4, "3D-ОБЗОР · СЕТКА MERRA-2, 1981–2025", 12, WARM, HEAD, spacing=2)
    text(s, .7, .95, 6.2, 1.6, "Где теплеет\nбыстрее", 46, TXT, HEAD, line=.95)
    text(s, .7, 2.75, 5.2, 1.8, "Высота столбика — высота местности,\nцвет — скорость потепления.\n"
         "Юго-запад (Баткен, Ош) теплеет быстрее,\nвосток и высокогорье — медленнее.", 15, "c9d0e3", line=1.3)
    bar = rect(s, .7, 5.35, 3.6, .14, COLD, None, MSO_SHAPE.RECTANGLE)  # легенда: синий → красный
    bar.fill.gradient()
    bar.fill.gradient_angle = 0
    for st, c in zip(bar.fill.gradient_stops, ("2166ac", "b2182b"), strict=True):
        st.color.rgb = rgb(c)
    text(s, .7, 5.55, 3.6, .4, "−0,5          °C за 10 лет          +0,5", 12, MUTED)
    text(s, .7, 6.15, 5.6, .6, f"Связь с высотой слабая (r = {num(S['elev_r'], 2)}); при учёте координат значима долгота.",
         13, MUTED)

    # 5–6. Morph: 1985 → 2025
    for year, render, lab in ((1985, "anom_1985", "обычный год"), (2025, "anom_2025", "рекордный год")):
        s = slide(5 if year == 1985 else 6)
        transition(s, morph=year == 2025)
        picture(s, shaded(RENDER / f"{render}.png", tmp / f"{render}.png", until=.5), 0, 0, 13.333, 7.5, name="!!map")
        text(s, .7, .55, 6, .4, "АНОМАЛИЯ ГОДА К НОРМЕ 1981–2010", 12, WARM, HEAD, spacing=2)
        text(s, .6, .85, 6, 2.0, str(year), 120, TXT, HEAD, name="!!year")
        m = S["hottest_anom"] if year == 2025 else float(NAT.loc[1985])
        text(s, .7, 2.95, 5.5, 1.2, f"{lab}\nсредняя аномалия 7 центров: {num(m, 1, True)} °C", 18, "c9d0e3", name="!!label",
             line=1.3)
        text(s, .7, 6.2, 6, .5, "Синий — холоднее нормы, красный — теплее · шкала ±2,5 °C", 13, MUTED)

    # 7. Конвейер
    s = slide(7, "От сырых данных до приложения", "как устроено")
    transition(s)
    steps = [("Источники", "MERRA-2: 80 ячеек, 1981–2025\nERA5: 7 городов, 1940–2025\nграницы geoBoundaries", COLD),
             ("Загрузка", "кеш и докачка,\nлимиты бесплатного API", MUTED),
             ("Проверка", "инварианты данных:\nнашли и исправили\n«снег больше осадков»", GOLD),
             ("Анализ", "7 методов курса,\nскользящая проверка,\n2 реанализа + станция", GREEN),
             ("Приложение", "12 страниц, телефон\nи ноутбук, офлайн,\n27 автотестов", WARM)]
    for i, (t, d, c) in enumerate(steps):
        x = .7 + i * 2.5
        rect(s, x, 2.3, 2.2, 3.1)
        text(s, x + .25, 2.55, 1.8, .4, f"0{i + 1}", 14, c, HEAD)
        text(s, x + .25, 2.95, 1.9, .5, t, 21, TXT, HEAD)
        text(s, x + .25, 3.55, 1.85, 1.8, d, 13, MUTED, line=1.25)
        if i < 4:
            a = s.shapes.add_shape(MSO_SHAPE.CHEVRON, Inches(x + 2.24), Inches(3.7), Inches(.22), Inches(.32))
            a.fill.solid()
            a.fill.fore_color.rgb = rgb(LINE)
            a.line.fill.background()
    text(s, .7, 5.9, 12, .9, "Сетку ERA5 через бесплатный API не скачать: одна точка за 86 лет ≈ 1100 запросов при лимите "
         "10 000 в сутки.\nПоэтому два разных реанализа — и они проверяют друг друга.", 14, MUTED, line=1.3)

    # 8. Методы
    s = slide(8, "Семь методов курса — семь вопросов к данным", "методы")
    transition(s)
    tiles = [("Описательная статистика", "нормы, разброс, годовой ход"),
             ("Проверка гипотез", "t-тест Уэлча: потепление значимо во всех 7 городах"),
             ("Корреляция", f"высота и тренд: r = {num(S['elev_r'], 2)} — связь слабая"),
             ("Временные ряды", f"тренд {num(S['trend_1975'], 2, True)} °C/10 лет; Манн–Кендалл с поправкой"),
             ("Регрессия", "значима долгота: восток теплеет медленнее"),
             ("Кластеризация", f"KMeans, K = {S['K']}: климатические зоны"),
             ("Машинное обучение", "ARIMA, лес, бустинг против простых моделей")]
    for i, (t, d) in enumerate(tiles):
        col, row = i % 4, i // 4
        x, y = .7 + col * 3.07, 2.0 + row * 2.3
        rect(s, x, y, 2.85, 2.05)
        text(s, x + .25, y + .2, .8, .5, str(i + 1), 26, WARM, HEAD)
        text(s, x + .25, y + .7, 2.4, .6, t, 15, TXT, HEAD, anchor=MSO_ANCHOR.BOTTOM)
        text(s, x + .25, y + 1.38, 2.4, .65, d, 12, MUTED, line=1.15)
    rect(s, .7 + 3 * 3.07, 4.3, 2.85, 2.05, "1d1530", WARM)
    text(s, .95 + 3 * 3.07, 4.5, 2.4, 1.8, "+ надёжность:\nERA5 против MERRA-2,\nстанция Бишкек,\nсуша планеты", 14, TXT, HEAD,
         line=1.25)

    # 9. Скользящая проверка — нативный график
    s = slide(9, "Простой тренд оказался точнее ML", "честная проверка")
    transition(s)
    bt = BT["среднее"].sort_values(ascending=False)
    cd = CategoryChartData()
    cd.categories = list(bt.index)
    cd.add_series("MAE", [round(v, 3) for v in bt.values])
    ch = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(.5), Inches(1.9), Inches(7.6), Inches(5.0), cd).chart
    style_chart(ch, 13)
    ch.has_legend, ch.has_title = False, False
    pl = ch.plots[0]
    pl.gap_width, pl.has_data_labels = 45, True
    pl.data_labels.number_format, pl.data_labels.number_format_is_linked = "0.00", False
    pl.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    pl.data_labels.font.color.rgb, pl.data_labels.font.size = rgb(TXT), Pt(13)
    ch.value_axis.visible = False
    ch.value_axis.has_major_gridlines = False
    ser = pl.series[0]
    for i, m in enumerate(bt.index):
        pt = ser.points[i]
        pt.format.fill.solid()
        pt.format.fill.fore_color.rgb = rgb(WARM if m == best else ("3a4566" if m in ("Персистенция", "Климатология 10 лет",
                                                                                         "Тренд с 1940") else "5b6aa0"))
    text(s, 8.6, 2.0, 4.1, .5, "Средняя ошибка (MAE, °C)", 13, MUTED)
    stat(s, 8.6, 2.45, 4.1, f"{num(S['best_mae'], 2)} °C", f"{best.lower()} — лучшая модель\nпо трём окнам проверки", WARM, 48)
    text(s, 8.6, 4.55, 4.1, 2.3, "Модель училась до 1990, 2000 и 2010 гг. и предсказывала следующие годы, которых не видела.\n\n"
         "45–85 годовых точек мало для сложных моделей, а деревья не экстраполируют рост.", 14, "c9d0e3", line=1.3)

    # 10. Прогноз — нативный график
    s = slide(10, f"К 2035 году — около {num(S['fc2035'], 1, True)} °C", "прогноз")
    transition(s)
    yrs = list(range(1940, 2051))
    fact = NAT.reindex(yrs)
    roll = NAT.rolling(10, center=True, min_periods=5).mean().reindex(yrs)
    f = FC.set_index("year").reindex(yrs)
    fut = lambda col: [None if (y <= 2025 or pd.isna(v)) else round(float(v), 3) for y, v in zip(yrs, f[col], strict=True)]  # noqa: E731
    cd = CategoryChartData()
    cd.categories = [str(y) if y % 10 == 0 else "" for y in yrs]
    cd.add_series("факт", [None if pd.isna(v) else round(float(v), 3) for v in fact])
    cd.add_series("среднее за 10 лет", [None if pd.isna(v) else round(float(v), 3) for v in roll])
    cd.add_series("прогноз", fut(best))
    cd.add_series("95% интервал, верх", fut("hi"))
    cd.add_series("95% интервал, низ", fut("lo"))
    ch = s.shapes.add_chart(XL_CHART_TYPE.LINE, Inches(.5), Inches(1.9), Inches(8.6), Inches(5.0), cd).chart
    style_chart(ch, 12)
    ch.has_title = False
    ch.has_legend, ch.legend.position, ch.legend.include_in_layout = True, XL_LEGEND_POSITION.BOTTOM, False
    ch.legend.font.color.rgb = rgb(MUTED)
    ch.category_axis.tick_labels.font.size = Pt(11)
    for ser, (c, wpt, dash) in zip(ch.plots[0].series, [("5b6aa0", 1.25, None), (TXT, 2.75, None), (WARM, 3.5, None),
                                                       (WARM, 1.25, "dash"), (WARM, 1.25, "dash")], strict=True):
        ser.smooth = False
        ser.format.line.color.rgb, ser.format.line.width = rgb(c), Pt(wpt)
        if dash:
            ser.format.line.dash_style = 4  # штрих
        ser.marker.style = XL_MARKER_STYLE.NONE
    stat(s, 9.5, 2.0, 3.4, f"{num(S['fc2035'], 1, True)} °C", f"в 2035 г. к норме 1951–1980\n95%: {num(S['fc2035_lo'], 1, True)}…"
         f"{num(S['fc2035_hi'], 1, True)} °C", WARM, 46)
    stat(s, 9.5, 4.0, 3.4, f"{num(S['fc2050'], 1, True)} °C", f"в 2050 г.\n95%: {num(S['fc2050_lo'], 1, True)}…"
         f"{num(S['fc2050_hi'], 1, True)} °C — интервал\nрастёт с горизонтом", TXT, 40)
    text(s, 9.5, 6.25, 3.5, .7, f"Без рекордного 2025 г. прогноз на 2035 — {num(S['fc2035_no2025'], 1, True)} °C", 12, MUTED)

    # 11. Честность: два реанализа
    s = slide(11, "Насколько верить данным", "надёжность")
    transition(s)
    cd = CategoryChartData()
    cd.categories = CITIES
    cd.add_series("ERA5", [round(SRC.loc[c, "trend_era5"], 3) for c in CITIES])
    cd.add_series("MERRA-2", [round(SRC.loc[c, "trend_merra"], 3) for c in CITIES])
    ch = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(.5), Inches(1.9), Inches(8.0), Inches(4.7), cd).chart
    style_chart(ch, 12)
    ch.has_title = False
    ch.has_legend, ch.legend.position, ch.legend.include_in_layout = True, XL_LEGEND_POSITION.TOP, False
    ch.legend.font.color.rgb = rgb(TXT)
    ch.value_axis.tick_labels.number_format, ch.value_axis.tick_labels.number_format_is_linked = "0.0", False
    ch.plots[0].gap_width, ch.plots[0].overlap = 60, -10
    for ser, c in zip(ch.plots[0].series, (WARM, COLD), strict=True):
        ser.format.fill.solid()
        ser.format.fill.fore_color.rgb = rgb(c)
    text(s, .7, 6.65, 8, .4, "Тренд, °C за 10 лет, 1981–2025: точка города (ERA5) и ячейка сетки (MERRA-2)", 12, MUTED)
    stat(s, 9.0, 2.0, 3.9, f"r = {num(S['src_r'], 2)}", "годовые аномалии двух реанализов\nсогласованы", GREEN, 44)
    stat(s, 9.0, 3.75, 3.9, f"r = {num(S['station_r'], 2)}", f"ERA5 и станция Бишкек\n({S['station_years']} полных лет)", GREEN, 44)
    text(s, 9.0, 5.5, 3.9, 1.4, f"Но скорость потепления разная: {num(S['src_trend_era5'], 2)} у ERA5 и "
         f"{num(S['src_trend_merra'], 2)} у MERRA-2. Это главное ограничение работы.", 14, "c9d0e3", line=1.3)

    # 12. Горы и снег — боковой 3D-ракурс
    s = slide(12)
    transition(s)
    picture(s, shaded(RENDER / "trend_side.png", tmp / "side.png", until=.5), 0, 0, 13.333, 7.5)
    text(s, .7, .55, 6, .4, "ГОРЫ И СНЕГ", 12, WARM, HEAD, spacing=2)
    for i, (v, t, c) in enumerate([(f"+{S['iso_now'] - S['iso_then']} м", "поднялась среднегодовая изотерма 0 °C", WARM),
                                   (f"{num(S['frost_change'], 0, True)}", "морозных дней в году", COLD),
                                   (f"{num(S['snow_share_then'])} → {num(S['snow_share_now'])}%", "доля снега в осадках", COLD)]):
        stat(s, .7, 1.1 + i * 1.85, 5.5, v, t, c, 46)
    text(s, .7, 6.55, 5.8, .6, "Для ледников важнее летняя температура — прямых выводов о них не делаем.", 12, MUTED)

    # 13. Попробуйте сами
    s = slide(13)
    transition(s)
    text(s, .8, 1.0, 6.5, .4, "ПРИЛОЖЕНИЕ", 12, WARM, HEAD, spacing=2)
    text(s, .8, 1.45, 6.6, 2.2, "Попробуйте\nсами", 64, TXT, HEAD, line=.95)
    text(s, .8, 3.7, 5.8, 1.6, "Ваш город, карта по годам, 3D-рельеф, прогноз — 12 страниц, на телефоне и ноутбуке.", 18,
         "c9d0e3", line=1.3)
    if URL:
        text(s, .8, 5.1, 6, .6, URL.removeprefix("https://"), 22, WARM, HEAD)
    if QR.exists():
        rect(s, .8, 5.75, 1.25, 1.25, "ffffff", None, radius=.08)
        picture(s, QR, .85, 5.8, w=1.15)
        text(s, 2.25, 6.05, 4, .8, "наведите камеру телефона", 14, MUTED)
    mob = SHOT / "mobile" / "01_glavnaya.png"
    if mob.exists():
        picture(s, phone_png(mob, tmp / "phone.png"), 8.6, .4, h=6.75)

    # 14–17. Запасные: скриншоты (план Б без интернета)
    for name, cap in [("01_glavnaya.png", "главная"), ("02_3d.png", "3D-обзор"), ("04_moy_gorod.png", "мой город"),
                      ("08_prognoz.png", "прогноз")]:
        src = SHOT / "laptop" / name
        if not src.exists():
            continue
        s = slide()
        text(s, .6, .25, 12, .4, f"ЗАПАСНОЙ СЛАЙД · {cap.upper()}", 12, MUTED, HEAD, spacing=2)
        im = Image.open(src)
        im.crop((0, 0, im.width, int(im.width * .56))).save(tmp / f"b_{name}")
        p = picture(s, tmp / f"b_{name}", .6, .8, h=6.45)
        if p.width > W - Inches(1.2):
            p.width = W - Inches(1.2)
            p.height = Emu(int(p.width * p.image.size[1] / p.image.size[0]))

    prs.save(OUT / "slides.pptx")
    for f in tmp.iterdir():
        f.unlink()
    tmp.rmdir()
    print("ok", OUT / "slides.pptx", len(prs.slides), "слайдов")


if __name__ == "__main__":
    main()
