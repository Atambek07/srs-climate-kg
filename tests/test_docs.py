"""Отчёт и слайды собираются из текущих данных без ошибок."""
import os
import subprocess
import sys

from conftest import ROOT
from docx import Document
from pptx import Presentation


def run(script, out):
    env = os.environ | {"REPORT_DIR": str(out)}  # не трогаем отслеживаемые report/*.docx, *.pptx
    subprocess.run([sys.executable, str(ROOT / "scripts" / script)], check=True, cwd=ROOT, capture_output=True, env=env)


def test_report_builds(tmp_path):
    run("make_report.py", tmp_path)
    doc = Document(tmp_path / "Otchet_SRS.docx")
    text = "\n".join(p.text for p in doc.paragraphs)
    parts = ["ВВЕДЕНИЕ", "1 Данные", "3 Результаты", "5 Ограничения", "ЗАКЛЮЧЕНИЕ", "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ"]
    for part in parts:
        assert part in text, part
    assert len(doc.inline_shapes) >= 5


def test_slides_build(tmp_path):
    run("make_report.py", tmp_path)  # слайды берут схему конвейера, которую рисует отчёт
    run("make_slides.py", tmp_path)
    assert len(Presentation(tmp_path / "slides.pptx").slides) >= 8
