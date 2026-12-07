from pathlib import Path

from ats_checker import score_cv

FIX = Path(__file__).parent / "fixtures"
JOB = (FIX / "job_backend.txt").read_text()


def test_strong_cv_scores_high():
    result = score_cv((FIX / "cv_strong.txt").read_text(), JOB)
    assert result.score >= 80
    assert "python" in result.matched_keywords
    assert result.missing_required == []


def test_weak_cv_scores_low_with_suggestions():
    result = score_cv((FIX / "cv_weak.txt").read_text(), JOB)
    assert result.score < 40
    assert "python" in result.missing_required
    assert any("Experience" in s for s in result.suggestions)


def test_strong_beats_weak():
    strong = score_cv((FIX / "cv_strong.txt").read_text(), JOB).score
    weak = score_cv((FIX / "cv_weak.txt").read_text(), JOB).score
    assert strong > weak


def test_adding_missing_skill_raises_score():
    cv = (FIX / "cv_strong.txt").read_text()
    before = score_cv(cv, JOB)
    after = score_cv(cv + "\nRabbitMQ, Go\n", JOB)
    assert after.score >= before.score
    assert "rabbitmq" in after.matched_keywords


def test_score_breakdown_adds_up():
    result = score_cv((FIX / "cv_strong.txt").read_text(), JOB)
    assert sum(c.weight for c in result.categories) == 100
    assert abs(sum(c.points for c in result.categories) - result.score) <= 0.5


def test_explicit_title():
    cv = (FIX / "cv_strong.txt").read_text()
    result = score_cv(cv, JOB, job_title="Data Scientist")
    title = next(c for c in result.categories if c.name == "job_title")
    assert title.score < 100


def test_to_dict_is_serialisable():
    import json

    json.dumps(score_cv((FIX / "cv_strong.txt").read_text(), JOB).to_dict())
