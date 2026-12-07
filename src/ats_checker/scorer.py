"""Score a CV against a job description the way a typical ATS screen would."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

from .keywords import Keyword, cv_contains, cv_stem_set, extract_keywords
from .text import ACTION_VERBS, STOPWORDS, expand_synonyms, normalize, stem, tokenize

WEIGHTS = {
    "keywords": 45,
    "sections": 15,
    "contact": 10,
    "impact": 15,
    "formatting": 10,
    "job_title": 5,
}

SECTION_PATTERNS = {
    "summary": r"(professional )?(summary|profile|objective|about me)",
    "experience": r"(work |professional )?(experience|employment( history)?|work history|career history)",
    "education": r"education|academic background|qualifications",
    "skills": r"(technical |core |key )?skills|competencies|technologies|tech stack",
}
OPTIONAL_SECTIONS = {"summary"}

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_RE = re.compile(r"(\+?\d[\d\s().-]{7,}\d)")
LINK_RE = re.compile(r"(linkedin\.com/|github\.com/|https?://|www\.)", re.I)
BULLET_RE = re.compile(r"^\s*([•●▪◦‣\-*–·]|\d+[.)])\s+")
NUMBER_RE = re.compile(r"(\d+(\.\d+)?\s*%|[$€£]\s?\d|\b\d{2,}\b|\b\d+x\b|\b\d+(k|m|bn)\b)", re.I)
DATE_RE = re.compile(
    r"\b(19|20)\d{2}\b|\b(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+(19|20)\d{2}\b", re.I
)


@dataclass
class CategoryResult:
    name: str
    score: float  # 0-100 within the category
    weight: int
    details: dict = field(default_factory=dict)

    @property
    def points(self) -> float:
        return self.score * self.weight / 100


@dataclass
class ATSResult:
    score: int
    rating: str
    categories: list[CategoryResult]
    matched_keywords: list[str]
    missing_keywords: list[str]
    missing_required: list[str]
    suggestions: list[str]

    def to_dict(self) -> dict:
        data = asdict(self)
        for cat, raw in zip(self.categories, data["categories"]):
            raw["points"] = round(cat.points, 1)
        return data


def _rating(score: int) -> str:
    if score >= 80:
        return "Excellent match"
    if score >= 65:
        return "Good match"
    if score >= 50:
        return "Fair match"
    return "Weak match"


def _keyword_category(keywords: list[Keyword], cv_text: str) -> tuple[CategoryResult, list[str], list[str], list[str]]:
    norm = expand_synonyms(normalize(cv_text))
    stems = cv_stem_set(cv_text)
    matched, missing, missing_required = [], [], []
    total = got = 0.0
    for kw in keywords:
        total += kw.weight
        if cv_contains(kw, cv_text, norm, stems):
            got += kw.weight
            matched.append(kw.display)
        else:
            missing.append(kw.display)
            if kw.required and kw.kind == "skill":
                missing_required.append(kw.display)
    score = 100 * got / total if total else 100.0
    details = {"matched": len(matched), "total": len(keywords)}
    return CategoryResult("keywords", score, WEIGHTS["keywords"], details), matched, missing, missing_required


def _heading_lines(cv_text: str) -> list[str]:
    lines = []
    for line in cv_text.splitlines():
        stripped = line.strip().strip(":").strip()
        if 0 < len(stripped) <= 40 and len(stripped.split()) <= 5:
            lines.append(stripped.lower())
    return lines


def _sections_category(cv_text: str) -> CategoryResult:
    headings = _heading_lines(cv_text)
    found = {
        name: any(re.fullmatch(rf"[^a-z]*({pattern})[^a-z]*", h) for h in headings)
        for name, pattern in SECTION_PATTERNS.items()
    }
    required = [n for n in SECTION_PATTERNS if n not in OPTIONAL_SECTIONS]
    score = 100 * sum(found[n] for n in required) / len(required)
    if found["summary"]:
        score = min(100, score + 10)
    return CategoryResult("sections", score, WEIGHTS["sections"], {"found": found})


def _contact_category(cv_text: str) -> CategoryResult:
    head = cv_text[:1500]
    found = {
        "email": bool(EMAIL_RE.search(cv_text)),
        "phone": bool(PHONE_RE.search(head)),
        "link": bool(LINK_RE.search(cv_text)),
    }
    score = 45 * found["email"] + 35 * found["phone"] + 20 * found["link"]
    return CategoryResult("contact", score, WEIGHTS["contact"], {"found": found})


def _impact_category(cv_text: str) -> CategoryResult:
    lines = [l.strip() for l in cv_text.splitlines() if l.strip()]
    bullets = [BULLET_RE.sub("", l) for l in lines if BULLET_RE.match(l)]
    if len(bullets) < 3:  # some PDFs lose bullet glyphs; fall back to sentence-like lines
        bullets = [l for l in lines if len(l.split()) >= 6]
    if not bullets:
        return CategoryResult("impact", 0, WEIGHTS["impact"], {"bullets": 0})
    first_words = [re.sub(r"[^a-z]", "", b.split()[0].lower()) for b in bullets]
    action = sum(1 for w in first_words if w in ACTION_VERBS)
    quantified = sum(1 for b in bullets if NUMBER_RE.search(b))
    action_ratio = action / len(bullets)
    quant_ratio = quantified / len(bullets)
    # Full marks at roughly half the bullets starting with a verb and a third having numbers.
    score = 50 * min(1, action_ratio / 0.5) + 50 * min(1, quant_ratio / 0.33)
    return CategoryResult(
        "impact", score, WEIGHTS["impact"],
        {"bullets": len(bullets), "action_verb_bullets": action, "quantified_bullets": quantified},
    )


def _formatting_category(cv_text: str) -> CategoryResult:
    words = len(cv_text.split())
    issues = []
    score = 100.0
    if words < 150:
        issues.append("very_little_text")
        score -= 60
    elif words < 300:
        issues.append("short")
        score -= 25
    elif words > 1100:
        issues.append("long")
        score -= 20
    odd = sum(1 for ch in cv_text if ord(ch) > 0x2FFF or ch == "�")
    if words and odd / max(1, len(cv_text)) > 0.01:
        issues.append("unreadable_characters")
        score -= 25
    if not DATE_RE.search(cv_text):
        issues.append("no_dates")
        score -= 20
    long_lines = [l for l in cv_text.splitlines() if l.count("|") >= 3 or l.count("\t") >= 3]
    if len(long_lines) >= 3:
        issues.append("tables_or_columns")
        score -= 15
    return CategoryResult("formatting", max(0, score), WEIGHTS["formatting"], {"words": words, "issues": issues})


def _guess_job_title(job_text: str) -> str:
    for line in job_text.splitlines():
        line = line.strip().strip("#*").strip()
        if line:
            line = re.sub(r"^(job title|position|role)\s*[:\-]\s*", "", line, flags=re.I)
            return line[:80]
    return ""


def _title_category(job_title: str, cv_text: str) -> CategoryResult:
    words = [stem(w) for w in tokenize(job_title) if w not in STOPWORDS and len(w) > 1]
    if not words:
        return CategoryResult("job_title", 100, WEIGHTS["job_title"], {"title": job_title, "skipped": True})
    cv_stems = cv_stem_set(cv_text)
    hits = sum(1 for w in words if w in cv_stems)
    exact = normalize(job_title) in normalize(cv_text)
    score = 100 if exact else 100 * hits / len(words)
    return CategoryResult("job_title", score, WEIGHTS["job_title"], {"title": job_title, "exact": exact})


def _suggestions(cats: dict[str, CategoryResult], missing_required: list[str], missing: list[str]) -> list[str]:
    tips = []
    if missing_required:
        tips.append(
            "Add these required skills if you genuinely have them (in your skills section and in "
            f"experience bullets): {', '.join(missing_required[:10])}."
        )
    other = [m for m in missing if m not in missing_required]
    if other:
        tips.append(f"Work these job-description terms into your CV where they apply: {', '.join(other[:10])}.")
    found = cats["sections"].details["found"]
    for name in ("experience", "education", "skills"):
        if not found[name]:
            tips.append(f"Add a clearly labelled '{name.title()}' heading. ATS parsers look for standard section names.")
    if not found["summary"]:
        tips.append("Add a short 'Summary' at the top that mirrors the job title and 2-3 key requirements.")
    c = cats["contact"].details["found"]
    if not c["email"]:
        tips.append("Add an email address near the top of your CV.")
    if not c["phone"]:
        tips.append("Add a phone number near the top of your CV.")
    if not c["link"]:
        tips.append("Add a LinkedIn, GitHub or portfolio link.")
    imp = cats["impact"].details
    if imp.get("bullets", 0) and imp.get("action_verb_bullets", 0) / imp["bullets"] < 0.5:
        tips.append("Start more bullet points with strong action verbs (built, led, reduced, launched...).")
    if imp.get("bullets", 0) and imp.get("quantified_bullets", 0) / imp["bullets"] < 0.33:
        tips.append("Quantify results: add numbers, percentages, money saved or time cut to your bullets.")
    if not imp.get("bullets"):
        tips.append("Describe your experience as bullet points of achievements.")
    issues = cats["formatting"].details["issues"]
    messages = {
        "very_little_text": "Very little text was found. If your CV is a scanned image or designed in a graphics tool, export a text-based PDF or DOCX.",
        "short": "Your CV is quite short. Add more detail on projects and achievements.",
        "long": "Your CV is long. Aim for 1-2 pages focused on what matters for this job.",
        "unreadable_characters": "Some characters couldn't be read. Avoid icons, unusual fonts and special symbols.",
        "no_dates": "Add dates (e.g. 'Jan 2022 - Present') to your experience and education.",
        "tables_or_columns": "Tables or multi-column layouts were detected. A single-column layout parses more reliably.",
    }
    tips += [messages[i] for i in issues]
    title = cats["job_title"].details
    if not title.get("skipped") and not title.get("exact"):
        tips.append(f"Use the exact job title '{title['title']}' somewhere in your CV, e.g. your summary or headline.")
    return tips


def score_cv(cv_text: str, job_text: str, job_title: str | None = None) -> ATSResult:
    """Score `cv_text` against `job_text`. Returns an ATSResult with a 0-100 score."""
    keywords = extract_keywords(job_text)
    kw_cat, matched, missing, missing_required = _keyword_category(keywords, cv_text)
    cats = {
        "keywords": kw_cat,
        "sections": _sections_category(cv_text),
        "contact": _contact_category(cv_text),
        "impact": _impact_category(cv_text),
        "formatting": _formatting_category(cv_text),
        "job_title": _title_category(job_title if job_title is not None else _guess_job_title(job_text), cv_text),
    }
    total = round(sum(c.points for c in cats.values()))
    return ATSResult(
        score=total,
        rating=_rating(total),
        categories=list(cats.values()),
        matched_keywords=matched,
        missing_keywords=missing,
        missing_required=missing_required,
        suggestions=_suggestions(cats, missing_required, missing),
    )
