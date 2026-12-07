from pathlib import Path

from ats_checker.keywords import extract_keywords, has_skill
from ats_checker.text import normalize

FIX = Path(__file__).parent / "fixtures"


def _kw(name):
    return {k.display: k for k in extract_keywords((FIX / name).read_text())}


def test_required_skills_found_and_weighted():
    kws = _kw("job_backend.txt")
    for skill in ("python", "postgresql", "docker", "kubernetes", "aws"):
        assert kws[skill].required and kws[skill].weight == 3.0


def test_nice_to_have_skills_are_optional():
    kws = _kw("job_backend.txt")
    assert not kws["terraform"].required
    assert kws["terraform"].weight < kws["python"].weight


def test_repeated_phrases_become_keywords():
    kws = _kw("job_marketing.txt")
    assert "digital marketing" in kws
    assert "email marketing" in kws


def test_ambiguous_short_skills():
    assert has_skill("go", "Experience with Go or Rust", normalize("experience with go or rust"))
    assert not has_skill("go", "ready to go the extra mile", normalize("ready to go the extra mile"))
    assert not has_skill("c", "C-level stakeholders", normalize("c-level stakeholders"))
    assert has_skill("c", "Languages: C, Python", normalize("languages: c, python"))
