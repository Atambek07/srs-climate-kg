"""Каждая страница приложения выполняется без исключений.
AppTest не умеет переключать страницы-функции st.navigation, поэтому запускаем код приложения
до навигации и вызываем функцию страницы напрямую."""
import re

import pytest
from conftest import ROOT
from streamlit.testing.v1 import AppTest

PAGES = re.findall(r"st\.Page\((\w+),", (ROOT / "streamlit_app.py").read_text(encoding="utf-8"))


def page_script(app_src, page):
    body = app_src.split("pg = st.navigation(")[0]
    body = body.replace("Path(__file__).parent", f"Path({str(ROOT)!r})")
    return f"{body}\n{page}()\n"


def test_pages_found():
    assert "home" in PAGES and len(PAGES) >= 8


@pytest.mark.parametrize("page", PAGES)
def test_page_runs(app_src, page):
    at = AppTest.from_string(page_script(app_src, page), default_timeout=120).run()
    assert not at.exception, [e.value for e in at.exception]


def test_full_app_starts():
    at = AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=120).run()
    assert not at.exception
