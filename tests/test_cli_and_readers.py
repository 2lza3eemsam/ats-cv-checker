import json
from pathlib import Path

import pytest

from ats_checker.cli import main
from ats_checker.readers import UnsupportedFileError, read_document

FIX = Path(__file__).parent / "fixtures"


def test_docx_reader(tmp_path):
    docx = pytest.importorskip("docx")
    doc = docx.Document()
    doc.add_paragraph("Experience")
    doc.add_paragraph("Built Python services")
    table = doc.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "Skills"
    table.rows[0].cells[1].text = "Docker"
    path = tmp_path / "cv.docx"
    doc.save(path)
    text = read_document(path)
    assert "Built Python services" in text and "Docker" in text


def test_pdf_reader(tmp_path):
    canvas = pytest.importorskip("reportlab.pdfgen.canvas")
    path = tmp_path / "cv.pdf"
    c = canvas.Canvas(str(path))
    c.drawString(72, 720, "Senior Backend Engineer with Python and AWS")
    c.save()
    assert "Python and AWS" in read_document(path)


def test_unsupported_extension(tmp_path):
    path = tmp_path / "cv.xyz"
    path.write_text("hi")
    with pytest.raises(UnsupportedFileError):
        read_document(path)


def test_cli_json(capsys):
    code = main([str(FIX / "cv_strong.txt"), "--job", str(FIX / "job_backend.txt"), "--format", "json"])
    assert code == 0
    data = json.loads(capsys.readouterr().out)
    assert data["score"] >= 80 and "categories" in data


def test_cli_min_score_fails(capsys):
    code = main([str(FIX / "cv_weak.txt"), "-j", str(FIX / "job_backend.txt"), "--min-score", "70"])
    assert code == 2


def test_cli_markdown_to_file(tmp_path, capsys):
    out = tmp_path / "report.md"
    main([str(FIX / "cv_strong.txt"), "-j", str(FIX / "job_backend.txt"), "-f", "markdown", "-o", str(out)])
    assert out.read_text().startswith("# ATS CV score:")


def test_cli_missing_file(capsys):
    assert main(["nope.pdf", "-j", str(FIX / "job_backend.txt")]) == 1
