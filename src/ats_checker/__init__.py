"""ATS CV Checker: score how well a CV matches a job description."""

from .scorer import ATSResult, score_cv

__all__ = ["ATSResult", "score_cv"]
__version__ = "0.2.0"
