import io
import urllib.error
from pathlib import Path

import pytest

from ats_checker import web
from ats_checker.cli import main
from ats_checker.keywords import extract_keywords

FIX = Path(__file__).parent / "fixtures"


def test_is_url():
    assert web.is_url("https://boards.greenhouse.io/acme/jobs/1")
    assert not web.is_url("job.txt")


def test_json_ld_job_posting_is_preferred():
    text = web.extract_job_text((FIX / "job_jsonld.html").read_text())
    assert text.startswith("Senior Backend Engineer")
    assert "PostgreSQL" in text
    assert "Cookie policy" not in text and "Loading" not in text
    kws = {k.display: k for k in extract_keywords(text)}
    assert kws["python"].required and not kws["terraform"].required


def test_plain_html_falls_back_to_main_content():
    text = web.extract_job_text((FIX / "job_plain.html").read_text())
    assert "Google Analytics" in text
    assert "tracking" not in text and "Privacy" not in text and "color:red" not in text
    assert "- Strong copywriting and stakeholder management" in text


class _FakeResponse(io.BytesIO):
    def __init__(self, body: bytes, content_type="text/html; charset=utf-8"):
        super().__init__(body)
        from email.message import Message

        self.headers = Message()
        self.headers["Content-Type"] = content_type

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_fetch_job_text(monkeypatch):
    html = (FIX / "job_jsonld.html").read_bytes()
    monkeypatch.setattr(web.urllib.request, "urlopen", lambda req, timeout: _FakeResponse(html))
    assert "Kubernetes" in web.fetch_job_text("https://example.com/job")


def test_fetch_blocked_page(monkeypatch):
    def boom(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, None)

    monkeypatch.setattr(web.urllib.request, "urlopen", boom)
    with pytest.raises(web.JobFetchError, match="403"):
        web.fetch_job_text("https://example.com/job")


def test_fetch_page_without_text(monkeypatch):
    monkeypatch.setattr(web.urllib.request, "urlopen", lambda req, timeout: _FakeResponse(b"<div id=app></div>"))
    with pytest.raises(web.JobFetchError, match="JavaScript"):
        web.fetch_job_text("https://example.com/job")


def test_cli_with_url(monkeypatch, tmp_path, capsys):
    html = (FIX / "job_jsonld.html").read_bytes()
    monkeypatch.setattr(web.urllib.request, "urlopen", lambda req, timeout: _FakeResponse(html))
    saved = tmp_path / "job.txt"
    code = main([str(FIX / "cv_strong.txt"), "--job", "https://example.com/job", "--save-job", str(saved)])
    assert code == 0
    assert "ATS CV SCORE" in capsys.readouterr().out
    assert "PostgreSQL" in saved.read_text()
