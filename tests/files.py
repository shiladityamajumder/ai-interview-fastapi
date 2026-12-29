"""Small CV files made on the spot."""

import io

from docx import Document
from fpdf import FPDF

LINES = (
    "Asha Rao",
    "Backend engineer with six years of experience in payments",
    "Skills: Python, FastAPI, PostgreSQL, Redis and Docker",
    "2021 to 2026: Senior Engineer at Northwind, where I built the billing service",
    "2019: Bachelor of Engineering, Pune University",
)


def make_pdf(lines=LINES):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    for line in lines:
        pdf.cell(0, 8, line, new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


def make_docx():
    document = Document()
    document.add_paragraph(LINES[0])
    table = document.add_table(rows=len(LINES) - 1, cols=1)
    for row, line in zip(table.rows, LINES[1:], strict=True):
        row.cells[0].text = line
    file = io.BytesIO()
    document.save(file)
    return file.getvalue()
