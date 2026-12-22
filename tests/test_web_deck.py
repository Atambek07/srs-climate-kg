"""Сайт-презентация: data.js собирается из текущих данных и совпадает с закоммиченным, все файлы на месте."""
import json
import os
import subprocess
import sys

from conftest import ROOT

DECK = ROOT / "presentation"


def load(path):
    return json.loads(path.read_text(encoding="utf-8").removeprefix("window.DATA = ").rstrip().rstrip(";"))


def test_deck_files_present():
    html = (DECK / "index.html").read_text(encoding="utf-8")
    for f in ["deck.css", "deck.js", "data.js", "vendor/three.min.js", "qr.png"]:
        assert (DECK / f).exists(), f
        assert f in html or f == "qr.png", f
    assert html.count('class="slide') == 14


def test_data_js_in_sync(tmp_path):
    env = os.environ | {"PRESENTATION_DIR": str(tmp_path)}
    script = str(ROOT / "scripts" / "make_web_deck.py")
    subprocess.run([sys.executable, script], check=True, env=env, capture_output=True)
    fresh, committed = load(tmp_path / "data.js"), load(DECK / "data.js")
    assert fresh == committed, "presentation/data.js устарел: запустите make deck"
    assert len(fresh["cells"]) == 80 and len(fresh["years"]) == 45
    assert fresh["S"] == json.loads((ROOT / "data/app/summary.json").read_text(encoding="utf-8"))
