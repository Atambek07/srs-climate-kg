"""Отчёт и слайды собираются из текущих данных без ошибок."""
import subprocess
import sys

from conftest import ROOT
from docx import Document
from pptx import Presentation


def run(script):
    subprocess.run([sys.executable, str(ROOT / "scripts" / script)], check=True, cwd=ROOT, capture_output=True)


def test_report_builds():
    run("make_report.py")
    doc = Document(ROOT / "report" / "Otchet_SRS.docx")
    text = "\n".join(p.text for p in doc.paragraphs)
    parts = ["ВВЕДЕНИЕ", "1 Данные", "3 Результаты", "5 Ограничения", "ЗАКЛЮЧЕНИЕ", "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ"]
    for part in parts:
        assert part in text, part
    assert len(doc.inline_shapes) >= 5


def test_slides_build():
    run("make_slides.py")
    assert len(Presentation(ROOT / "report" / "slides.pptx").slides) >= 8
