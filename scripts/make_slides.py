"""Слайды к защите: report/slides.pptx — 8 основных по сценарию docs/PRESENTATION.md §4 и 4 запасных
со скриншотами (план Б без интернета). Цифры — из data/app/summary.json. Запуск: python scripts/make_slides.py"""
import json
import os
from pathlib import Path

import pandas as pd
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
APP, SHOT = ROOT / "data/app", ROOT / "screenshots/laptop"
OUT = Path(os.environ.get("REPORT_DIR", ROOT / "report"))  # тесты пишут во временную папку
S = json.loads((APP / "summary.json").read_text(encoding="utf-8"))
BT = pd.read_parquet(APP / "backtest.parquet").set_index("model")
HYDRO = pd.read_csv(ROOT / "data/raw/ext/owid_hydro_share_kgz.csv").iloc[-1]
BG, CARD, TXT, MUTED, WARM, COLD = "0b1020", "121933", "e8ecf4", "8a93ab", "ff6b4a", "4aa3ff"
URL = (OUT / "app_url.txt").read_text().strip() if (OUT / "app_url.txt").exists() else ""
QR = OUT / "qr.png"


def num(x, nd=1, sign=False):
    s = f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}"
    return s.replace(".", ",").replace("-", "−")


prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
W, H = prs.slide_width, prs.slide_height


def slide():
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = RGBColor.from_string(BG)
    return s


def text(s, x, y, w, h, t, size=20, color=TXT, bold=False):
    tf = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)).text_frame
    tf.word_wrap = True
    for i, line in enumerate(t.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = line
        p.font.size, p.font.bold = Pt(size), bold
        p.font.color.rgb = RGBColor.from_string(color)
        p.space_after = Pt(size * .35)
    return tf


def card(s, x, y, w, h, value, label, color=WARM):
    shp = s.shapes.add_shape(5, Inches(x), Inches(y), Inches(w), Inches(h))  # скруглённый прямоугольник
    shp.fill.solid()
    shp.fill.fore_color.rgb = RGBColor.from_string(CARD)
    shp.line.color.rgb = RGBColor.from_string("263055")
    text(s, x + .2, y + .15, w - .4, .9, value, 34, color, True)
    text(s, x + .2, y + 1.05, w - .4, h - 1.1, label, 14, MUTED)


def title(s, t, sub=""):
    text(s, .6, .4, 12, .9, t, 34, TXT, True)
    if sub:
        text(s, .6, 1.2, 12, .6, sub, 16, MUTED)


def picture(s, path, x, y, w=None, h=None):
    kw = {k: Inches(v) for k, v in (("width", w), ("height", h)) if v}
    return s.shapes.add_picture(str(path), Inches(x), Inches(y), **kw)


def first_screen(path, ratio=.56):
    im = Image.open(path)
    out = OUT / f"slide_{path.name}"
    im.crop((0, 0, im.width, min(im.height, int(im.width * ratio)))).save(out)
    return out


def qr_or_url(s, x, y, size):
    if QR.exists():
        picture(s, QR, x, y, h=size)
    elif URL:
        text(s, x, y, size * 1.5, 1, URL, 20, WARM, True)


# 1. Титул
s = slide()
text(s, .6, 1.4, 8.5, 2.2, "Потепление климата\nв Кыргызстане", 48, TXT, True)
text(s, .6, 3.7, 8.5, 1.4, "Анализ и прогнозирование по открытым данным\nс применением методов машинного обучения", 20, MUTED)
text(s, .6, 5.6, 8.5, 1.2, "Абдисаламов Атамбек Тагайбеков Байтур, ПИ(б)-4-25\n"
     "СРС «Научные вычисления с использованием ПО», 2026", 16, MUTED)
qr_or_url(s, 9.6, 1.6, 3.2)

# 2. Проблема
s = slide()
title(s, "Проблема", "Кыргызстан — горная страна: вода, энергия и сельское хозяйство зависят от снега и ледников")
card(s, .6, 2.2, 3.8, 2.2, f"{num(S['warming_cities'], 1, True)} °C",
     "2016–2025 теплее нормы 1951–1980\nв 7 областных центрах (ERA5)")
card(s, 4.75, 2.2, 3.8, 2.2, f"{num(S['snow_change_pct'], 0)}%", "снегопада в областных центрах\n(2016–2025 против 1951–1980)", COLD)
card(s, 8.9, 2.2, 3.8, 2.2, f"~{HYDRO.Hydropower:.0f}%",
     f"электроэнергии страны дают ГЭС\n(Our World in Data / Ember, {int(HYDRO.Year)})", "ffd166")
text(s, .6, 5.0, 12, 1.5, "Данные о климате открыты, но лежат в сырых таблицах на английском.\n"
     "Человек не видит, насколько потеплело именно в его городе.", 20)

# 3. Цель и задачи
s = slide()
title(s, "Цель и задачи")
text(s, .6, 1.4, 12, 1.2, "Измерить по открытым данным, где и насколько теплеет Кыргызстан, проверить надёжность "
     "выводов и сделать проверенный прогноз до 2050 года — в приложении, которое открывается с телефона.", 22)
text(s, .6, 3.0, 12, 4, "• собрать ряды: сетка 80 ячеек (1981–2025) и 7 областных центров (1940–2025)\n"
     "• применить 7 методов курса: статистика, гипотезы, корреляция, ряды, регрессия, кластеры, ML\n"
     "• сравнить модели прогноза с базовыми по скользящей проверке\n"
     "• проверить данные: два реанализа и метеостанция\n"
     "• сделать адаптивное веб-приложение из 12 страниц", 20)

# 4. Данные и конвейер
s = slide()
title(s, "Данные и конвейер", "Два разных реанализа + проверка станцией и мировой сушей")
picture(s, OUT / "pipeline.png", .6, 2.0, w=12.1)
text(s, .6, 5.4, 12, 1.8, "NASA POWER (MERRA-2): сетка 0,5° × 0,625°, 80 ячеек, 1981–2025 · Open-Meteo (ERA5): 7 городов, "
     "1940–2025\nСетка ERA5 через бесплатный API не помещается в лимит: одна точка за 86 лет ≈ 1100 запросов при 10 000 "
     "в сутки", 16, MUTED)

# 5. Методы
s = slide()
title(s, "Методы")
rows = [("Статистика и гипотезы", "t-тест Уэлча 1951–1980 против 1991–2020: значимо во всех 7 городах"),
        ("Временные ряды", f"тренд с 1975 г.: {num(S['trend_1975'], 2, True)} °C/10 лет; Манн–Кендалл с поправкой "
                           "на автокорреляцию"),
        ("Корреляция и регрессия", f"высота и тренд: r = {num(S['elev_r'], 2)}; при учёте координат значима долгота"),
        ("Кластеризация", f"KMeans, K = {S['K']} по силуэту: 4 климатические зоны"),
        ("Машинное обучение", "ARIMA, Random Forest, бустинг, гибрид против персистенции, климатологии, тренда"),
        ("Надёжность", f"ERA5 и MERRA-2: r = {num(S['src_r'], 2)}; станция Бишкек и ERA5: r = {num(S['station_r'], 2)}")]
for i, (a, b) in enumerate(rows):
    text(s, .6, 1.5 + i * .9, 3.8, .8, a, 20, WARM, True)
    text(s, 4.5, 1.5 + i * .9, 8.3, .8, b, 18)

# 6. Точность прогноза
s = slide()
title(s, "Скользящая проверка: тренд точнее ML",
      "Обучение до 1990, 2000, 2010 → прогноз на следующие 10–15 лет, которых модель не видела")
cols = ["среднее", *[c for c in BT.columns if c != "среднее"]]
tbl = s.shapes.add_table(len(BT) + 1, len(cols) + 1, Inches(.6), Inches(2.1), Inches(8.2), Inches(4.6)).table
tbl.columns[0].width = Inches(2.6)
for j in range(1, len(cols) + 1):
    tbl.columns[j].width = Inches(5.6 / len(cols))
for j, c in enumerate(["модель", *cols]):
    tbl.cell(0, j).text = c
for i, m in enumerate(BT.index, 1):
    tbl.cell(i, 0).text = m
    for j, c in enumerate(cols, 1):
        tbl.cell(i, j).text = num(BT.loc[m, c], 2)
for row in tbl.rows:
    for cell in row.cells:
        cell.fill.solid()
        cell.fill.fore_color.rgb = RGBColor.from_string(CARD)
        for p in cell.text_frame.paragraphs:
            p.font.size, p.font.color.rgb = Pt(14), RGBColor.from_string(TXT)
card(s, 9.2, 2.1, 3.5, 2.2, f"{num(S['best_mae'], 2)} °C", f"средняя ошибка лучшей модели\n({S['best_model'].lower()})")
text(s, 9.2, 4.6, 3.6, 2.4, "Мало точек (45–85 лет), деревья не экстраполируют рост. ML полезен для колебаний, "
     "а не для тренда.", 15, MUTED)

# 7. Выводы
s = slide()
title(s, "Выводы")
facts = [(f"{num(S['warming_cities'], 1, True)} °C", "2016–2025 к норме 1951–1980"),
         (f"{num(S['trend_1975'], 2)} / {num(S['trend_grid'], 2)}", "°C/10 лет: города (ERA5) / страна (MERRA-2)"),
         (f"+{S['iso_now'] - S['iso_then']} м", "подъём изотермы 0 °C"),
         (f"на {num(-S['spring_change'], 0)} дней", "раньше наступает весна"),
         (f"{num(S['fc2035'], 1, True)} °C", f"к 2035 г. (95%: {num(S['fc2035_lo'], 1, True)}…{num(S['fc2035_hi'], 1, True)})")]
for i, (v, t) in enumerate(facts):
    card(s, .6 + (i % 3) * 4.15, 1.5 + (i // 3) * 2.6, 3.9, 2.3, v, t, WARM if i != 3 else "7ccf8a")
text(s, 8.9, 4.2, 3.9, 2.4, "Главное ограничение: реанализы по-разному оценивают скорость потепления "
     f"({num(S['src_trend_era5'], 2)} у ERA5 и {num(S['src_trend_merra'], 2)} у MERRA-2 в тех же точках).", 16, MUTED)

# 8. Попробуйте сами
s = slide()
text(s, .6, 2.2, 7, 1.5, "Попробуйте сами", 48, TXT, True)
if QR.exists():  # без QR текст про камеру вводил бы в заблуждение
    text(s, .6, 3.6, 7, 2, "Наведите камеру телефона на QR-код:\nваш город, карты, 3D и прогноз.", 22, MUTED)
if URL:
    text(s, .6, 5.3, 7, .8, URL, 22, WARM, True)
qr_or_url(s, 7.9, .9, 5.6)

# 9–12. Запасные: скриншоты (план Б без интернета)
for name, cap in [("01_glavnaya.png", "Запасной слайд: главная"), ("02_3d.png", "Запасной слайд: 3D-обзор"),
                  ("04_moy_gorod.png", "Запасной слайд: мой город"), ("08_prognoz.png", "Запасной слайд: прогноз")]:
    if (SHOT / name).exists():
        s = slide()
        text(s, .6, .25, 12, .6, cap, 18, MUTED)
        pic = picture(s, first_screen(SHOT / name), .6, .9, h=6.4)
        if pic.width > W - Inches(1.2):
            pic.width = W - Inches(1.2)
            pic.height = Emu(int(pic.width * pic.image.size[1] / pic.image.size[0]))

prs.save(OUT / "slides.pptx")
print("ok", OUT / "slides.pptx", len(prs.slides), "слайдов")
