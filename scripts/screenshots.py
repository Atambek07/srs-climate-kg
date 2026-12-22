"""Скриншоты всех страниц запущенного приложения в screenshots/ (для отчёта).
Использование: streamlit run streamlit_app.py --server.port 8517, затем
python scripts/screenshots.py [http://localhost:8517] [путь к chrome]
Размер окна: SIZE=laptop (по умолчанию) или SIZE=mobile → screenshots/<SIZE>/"""
import os
import sys
from pathlib import Path

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8517"
CHROME = sys.argv[2] if len(sys.argv) > 2 else "/usr/bin/google-chrome"
SIZE = os.environ.get("SIZE", "laptop")
OUT = Path(__file__).resolve().parents[1] / "screenshots" / SIZE
PAGES = [("01_glavnaya", ""), ("02_karta", "map"), ("03_moy_gorod", "city"), ("04_bylo_i_stalo", "compare"),
         ("05_polosy", "stripes"), ("06_prognoz", "forecast"), ("07_klastery", "clusters"), ("08_o_proekte", "about")]
W, H = {"laptop": (1440, 900), "mobile": (390, 844)}[SIZE]


def settle(page, extra=2500):
    page.wait_for_load_state("networkidle")
    page.wait_for_selector('[data-testid="stMain"]')
    # пока Streamlit считает страницу, виден индикатор Running
    page.wait_for_function("!document.querySelector('[data-testid=\"stStatusWidget\"]')", timeout=60000)
    # карта plotly geo грузит подложку с CDN: ждём, пока появятся ячейки
    try:
        page.wait_for_function("[...document.querySelectorAll('.js-plotly-plot')].every("
                               "g => !(g._fullLayout && g._fullLayout.geo) || g.querySelector('.geolayer path'))",
                               timeout=30000)
    except PlaywrightTimeout:
        print("ВНИМАНИЕ: карта не отрисовалась за 30 с:", page.url)
    page.wait_for_timeout(extra)


def shot(page, name):
    # у Streamlit прокручивается не body, а stMain: растягиваем окно под высоту контента
    h = page.evaluate("document.querySelector('[data-testid=\"stMain\"]').scrollHeight")
    page.set_viewport_size({"width": W, "height": max(H, h)})
    page.wait_for_timeout(2500)
    page.screenshot(path=OUT / f"{name}.png")
    page.set_viewport_size({"width": W, "height": H})
    print("ok", name, h)


OUT.mkdir(parents=True, exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox"])
    page = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=1.5)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    for name, path in PAGES:
        page.goto(f"{URL}/{path}")
        settle(page, 5000 if path == "compare" else 2500)
        exc = page.locator('[data-testid="stException"]')
        if exc.count():
            print("ОШИБКА на странице", path, exc.first.inner_text()[:500])
        shot(page, name)
    # анимация карты: включаем переключатель и снимаем первый кадр с кнопкой ▶
    page.goto(f"{URL}/map")
    settle(page)
    page.get_by_text("Анимация 1981 → 2025").click()
    settle(page)
    shot(page, "02b_karta_animaciya")
    b.close()
    if errors:
        print("JS-ошибки:", errors[:5])
