"""Оформление отчётов по ГОСТ 7.32-2017 (python-docx), общие функции для отчёта СРС (из лабораторных Lab_7…Lab_10).

Те же правила, что в Lab_6/make_report.py: TNR 14, интервал 1,5, отступ 1,25,
поля 30/15/20/20 мм, нумерация страниц внизу по центру, титульный лист без номера.
"""
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

C, R, L = WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.LEFT
# титул — по образцу кафедры (22.12.2026)
TITLE_HEAD = ["Министерство науки, высшего образования и инноваций", "Кыргызской Республики", "",
              "Кыргызский государственный технический университет", "им. И. Раззакова", "",
              "Институт информационных технологий", "",
              "Кафедра «Программное обеспечение компьютерных систем»", "",
              "Направление: 710400 «Программная инженерия»"]
STUDENT = "ПИ(б)-4-25 Абдисаламов Атамбек"
TEACHER = ["Ст.преп.каф.", "Мукашова Жаркынай"]
CITY = "Бишкек"
YEAR = "2026"


class Report:
    def __init__(self, topic, discipline):
        self.topic, self.discipline, self.fig, self.tab = topic, discipline, 0, 0
        d = self.doc = Document()
        st = d.styles["Normal"]
        st.font.name, st.font.size = "Times New Roman", Pt(14)
        st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
        pf = st.paragraph_format
        pf.line_spacing, pf.first_line_indent = 1.5, Cm(1.25)
        pf.space_before = pf.space_after = Pt(0)
        pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        s = d.sections[0]
        s.page_height, s.page_width = Cm(29.7), Cm(21.0)
        s.left_margin, s.right_margin = Cm(3), Cm(1.5)
        s.top_margin = s.bottom_margin = Cm(2)
        self._title()
        self._toc()

    # --- примитивы ---
    def para(self, text="", align=None, bold=False, indent=True, size=None, after=0):
        p = self.doc.add_paragraph()
        if align is not None:
            p.alignment = align
        if not indent:
            p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_after = Pt(after)
        if text:
            r = p.add_run(text)
            r.bold = bold
            if size:
                r.font.size = Pt(size)
        return p

    def heading(self, text):
        p = self.para(text.upper(), C, bold=True, indent=False, after=12)
        p.paragraph_format.keep_with_next = True

    def sub(self, text):
        p = self.para(text, L, bold=True, after=6)
        p.paragraph_format.keep_with_next = True

    def items(self, lines):
        for t in lines:
            self.para(f"– {t}")

    def steps(self, lines):
        for i, t in enumerate(lines, 1):
            self.para(f"{i}) {t}")

    def next_fig(self):
        return self.fig + 1

    def figure(self, path, caption, width_cm=15.5):
        self.fig += 1
        p = self.para(align=C, indent=False)
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.line_spacing = 1.0
        p.add_run().add_picture(str(path), width=Cm(width_cm))
        self.para(f"Рисунок {self.fig} – {caption}", C, indent=False, after=12)
        return self.fig

    def code(self, text):
        for line in text.rstrip("\n").split("\n"):
            p = self.para(indent=False)
            p.alignment = L
            p.paragraph_format.line_spacing = 1.0
            r = p.add_run(line.replace("\t", "    ") if line else " ")
            r.font.name, r.font.size = "Courier New", Pt(11)
        self.para()

    def table(self, rows, widths=None):
        t = self.doc.add_table(rows=len(rows), cols=len(rows[0]))
        t.style = "Table Grid"
        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                cell = t.cell(i, j)
                cell.text = str(val)
                pp = cell.paragraphs[0]
                pp.paragraph_format.first_line_indent = Cm(0)
                pp.paragraph_format.line_spacing = 1.0
                pp.alignment = C
                for r in pp.runs:
                    r.font.size = Pt(12)
                    r.bold = i == 0
        self.para()

    def _title(self):
        def p(*a, **k):  # титул — одинарный интервал, чтобы уместился на одном листе
            q = self.para(*a, **k)
            q.paragraph_format.line_spacing = 1.15
            return q
        for line in TITLE_HEAD:
            p(line, C, indent=False)
        p(f"Дисциплина: «{self.discipline}»", C, indent=False)
        for _ in range(3):
            p(indent=False)
        p("ОТЧЕТ", C, bold=True, indent=False, size=18)
        p("по самостоятельной работе студента", C, bold=True, indent=False)
        p(f"«{self.topic}»", C, indent=False)
        for _ in range(4):
            p(indent=False)
        for line in ["Выполнил: студент группы", STUDENT, "Проверил: " + TEACHER[0], TEACHER[1]]:
            q = p(line, L, indent=False)
            q.paragraph_format.left_indent = Cm(9)  # блок справа, как в образце
        for _ in range(11):
            p(indent=False)
        p(f"{CITY} – {YEAR}", C, indent=False)
        body = self.doc.add_section(WD_SECTION.NEW_PAGE)
        body.footer.is_linked_to_previous = False
        fp = body.footer.paragraphs[0]
        fp.alignment = C
        fp.paragraph_format.first_line_indent = Cm(0)
        run = fp.add_run()
        for tag, txt in (("begin", None), (None, "PAGE"), ("end", None)):
            if tag:
                el = OxmlElement("w:fldChar")
                el.set(qn("w:fldCharType"), tag)
            else:
                el = OxmlElement("w:instrText")
                el.set(qn("xml:space"), "preserve")
                el.text = txt
            run._r.append(el)
        run.font.size = Pt(12)

    def _toc(self):
        """Содержание — поле Word: обновляется при открытии (F9 или запрос Word об обновлении полей)."""
        self.heading("Содержание")
        run = self.doc.add_paragraph().add_run()
        for tag, txt in (("begin", None), (None, 'TOC \\o "1-2" \\h \\z \\u'), ("separate", None),
                         (None, None), ("end", None)):
            if tag:
                el = OxmlElement("w:fldChar")
                el.set(qn("w:fldCharType"), tag)
            elif txt:
                el = OxmlElement("w:instrText")
                el.set(qn("xml:space"), "preserve")
                el.text = txt
            else:
                el = OxmlElement("w:t")
                el.text = "Обновите содержание: правый клик → «Обновить поле»."
            run._r.append(el)
        upd = OxmlElement("w:updateFields")
        upd.set(qn("w:val"), "true")
        self.doc.settings.element.append(upd)

    def h1(self, text):
        """Заголовок раздела в стиле Heading 1 — попадает в содержание; оформление по ГОСТ."""
        p = self.doc.add_paragraph(style="Heading 1")
        self._gost_heading(p, text.upper() if not text[0].isdigit() else text, C if not text[0].isdigit() else L)
        p.paragraph_format.page_break_before = True

    def h2(self, text):
        p = self.doc.add_paragraph(style="Heading 2")
        self._gost_heading(p, text, L)

    def _gost_heading(self, p, text, align):
        pf = p.paragraph_format
        pf.alignment, pf.first_line_indent = align, (Cm(0) if align == C else Cm(1.25))
        pf.space_before, pf.space_after, pf.line_spacing, pf.keep_with_next = Pt(12), Pt(12), 1.5, True
        r = p.add_run(text)
        r.bold, r.font.size, r.font.name = True, Pt(14), "Times New Roman"
        r.font.color.rgb = RGBColor(0, 0, 0)  # стиль Heading в Word по умолчанию синий
        r._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")

    def table_titled(self, caption, rows):
        self.tab += 1
        self.para(f"Таблица {self.tab} – {caption}", indent=False, after=0).paragraph_format.keep_with_next = True
        self.table(rows)
        return self.tab

    def save(self, path):
        self.doc.save(path)
        print(f"saved {path} ({self.fig} рисунков, {self.tab} таблиц)")
