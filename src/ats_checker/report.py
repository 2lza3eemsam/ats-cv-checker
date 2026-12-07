"""Format an ATSResult for the terminal, Markdown or JSON."""

from __future__ import annotations

import json

from .scorer import ATSResult

LABELS = {
    "keywords": "Keyword match",
    "sections": "Standard sections",
    "contact": "Contact details",
    "impact": "Impact (verbs & numbers)",
    "formatting": "ATS-friendly formatting",
    "job_title": "Job title match",
}


def _bar(score: float, width: int = 20) -> str:
    filled = round(score / 100 * width)
    return "█" * filled + "░" * (width - filled)


def to_text(result: ATSResult, color: bool = False) -> str:
    def c(code: str, s: str) -> str:
        return f"\033[{code}m{s}\033[0m" if color else s

    tone = "32" if result.score >= 65 else "33" if result.score >= 50 else "31"
    out = [
        "",
        c("1", "ATS CV SCORE"),
        f"  {c('1;' + tone, f'{result.score}/100')}  {result.rating}",
        "",
        c("1", "Breakdown"),
    ]
    for cat in result.categories:
        out.append(f"  {LABELS[cat.name]:<26} {_bar(cat.score)} {cat.points:5.1f} / {cat.weight}")
    out += ["", c("1", f"Matched keywords ({len(result.matched_keywords)})")]
    out.append("  " + (", ".join(result.matched_keywords) or "none"))
    out += ["", c("1", f"Missing keywords ({len(result.missing_keywords)})")]
    out.append("  " + (", ".join(result.missing_keywords) or "none"))
    if result.suggestions:
        out += ["", c("1", "How to improve")]
        out += [f"  {i}. {tip}" for i, tip in enumerate(result.suggestions, 1)]
    out.append("")
    return "\n".join(out)


def to_markdown(result: ATSResult) -> str:
    out = [f"# ATS CV score: {result.score}/100 ({result.rating})", "", "| Category | Score | Points |", "|---|---|---|"]
    for cat in result.categories:
        out.append(f"| {LABELS[cat.name]} | {cat.score:.0f}% | {cat.points:.1f} / {cat.weight} |")
    out += ["", "## Matched keywords", "", ", ".join(result.matched_keywords) or "_none_"]
    out += ["", "## Missing keywords", "", ", ".join(result.missing_keywords) or "_none_"]
    if result.suggestions:
        out += ["", "## How to improve", ""] + [f"{i}. {t}" for i, t in enumerate(result.suggestions, 1)]
    return "\n".join(out) + "\n"


def to_json(result: ATSResult) -> str:
    return json.dumps(result.to_dict(), indent=2, ensure_ascii=False)
