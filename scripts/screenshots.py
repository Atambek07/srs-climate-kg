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
PAGES = [("01_glavnaya", ""), ("02_3d", "3d"), ("03_karta", "map"), ("04_moy_gorod", "city"),
         ("05_bylo_i_stalo", "compare"), ("06_gory_i_sneg", "mountains"), ("07_polosy", "stripes"),
         ("08_prognoz", "forecast"), ("09_klastery", "clusters"), ("10_pochemu_vazhno", "why"),
         ("11_metody", "methods"), ("12_o_proekte", "about")]
W, H = {"laptop": (1440, 900), "mobile": (390, 844)}[SIZE]


def settle(page, extra=2500):
    try:  # у 3D-обзора подложка догружает тайлы, сеть не затихает — это не ошибка
        page.wait_for_load_state("networkidle", timeout=15000)
    except PlaywrightTimeout:
        pass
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
    # на телефоне — мобильный User-Agent: приложение по нему уменьшает высоту карт
    ua = {"user_agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
                        "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"} if SIZE == "mobile" else {}
    page = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=1.5, **ua)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    for name, path in PAGES:
        page.goto(f"{URL}/{path}")
        try:
            settle(page, 5000 if path in ("compare", "3d") else 2500)
        except PlaywrightTimeout:  # первая загрузка после простоя сервера иногда не успевает — одна повторная попытка
            page.reload()
            settle(page, 5000 if path in ("compare", "3d") else 2500)
        exc = page.locator('[data-testid="stException"]')
        if exc.count():
            print("ОШИБКА на странице", path, exc.first.inner_text()[:500])
        shot(page, name)
    # анимация карты: включаем переключатель и снимаем первый кадр с кнопкой ▶
    page.goto(f"{URL}/map")
    settle(page)
    page.get_by_text("Анимация 1981 → 2025").click()
    settle(page)
    shot(page, "03b_karta_animaciya")
    b.close()
    if errors:
        print("JS-ошибки:", errors[:5])
