"""Pull the keywords an ATS would screen for out of a job description."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from .text import SKILLS, STOPWORDS, expand_synonyms, find_phrase, normalize, stem, tokenize

# Short skill names that are also ordinary words or letters. They only count when
# written the way a skill is written (case-sensitive) and not as part of "C-level" etc.
AMBIGUOUS = {"c": "C", "r": "R", "go": "Go"}

PREFERRED_HEADING = re.compile(
    r"^\s*(nice[\s-]to[\s-]have|preferred|bonus|desirable|pluses|good to have|would be a plus)\b", re.I
)
REQUIRED_HEADING = re.compile(
    r"^\s*(requirements|required|must[\s-]have|qualifications|what you('ll)? (need|bring)|skills|responsibilities|about you)\b",
    re.I,
)


@dataclass(frozen=True)
class Keyword:
    term: str  # what we match on (a skill name, or stemmed words)
    kind: str  # "skill" or "term"
    weight: float
    required: bool
    label: str = ""  # readable form shown to the user

    @property
    def display(self) -> str:
        return self.label or self.term


def _ambiguous_present(name: str, original: str) -> bool:
    pattern = r"(?<![A-Za-z0-9])" + re.escape(AMBIGUOUS[name]) + r"(?![A-Za-z0-9+#'\-])"
    return re.search(pattern, original) is not None


def has_skill(skill: str, original: str, normalized_expanded: str) -> bool:
    if skill in AMBIGUOUS:
        return _ambiguous_present(skill, original)
    return find_phrase(skill, normalized_expanded)


def _split_required_preferred(job_text: str) -> tuple[str, str]:
    required, preferred, mode = [], [], "required"
    for line in job_text.splitlines():
        if PREFERRED_HEADING.match(line):
            mode = "preferred"
        elif REQUIRED_HEADING.match(line):
            mode = "required"
        (preferred if mode == "preferred" else required).append(line)
    return "\n".join(required), "\n".join(preferred)


def _candidate_terms(text: str) -> tuple[Counter, dict[str, str]]:
    """Count stemmed words and two-word phrases; also remember a readable form of each."""
    def useful(t: str) -> bool:
        return t not in STOPWORDS and len(t) > 2 and not t.isdigit()

    all_tokens = tokenize(text)
    tokens = [t for t in all_tokens if useful(t)]
    counts: Counter = Counter()
    surfaces: dict[str, Counter] = {}
    grams = [(stem(t), t) for t in tokens]
    # Two-word phrases such as "data pipelines" or "customer onboarding" (only words that
    # are really next to each other, so stopwords in between don't glue unrelated words).
    grams += [
        (f"{stem(a)} {stem(b)}", f"{a} {b}")
        for a, b in zip(all_tokens, all_tokens[1:])
        if useful(a) and useful(b)
    ]
    for key, surface in grams:
        counts[key] += 1
        surfaces.setdefault(key, Counter())[surface] += 1
    return counts, {k: v.most_common(1)[0][0] for k, v in surfaces.items()}


def extract_keywords(job_text: str, max_terms: int = 20) -> list[Keyword]:
    required_text, preferred_text = _split_required_preferred(job_text)
    keywords: dict[str, Keyword] = {}

    for section_text, required in ((required_text, True), (preferred_text, False)):
        norm = expand_synonyms(normalize(section_text))
        for skill in SKILLS:
            if skill in keywords:
                continue
            if has_skill(skill, section_text, norm):
                keywords[skill] = Keyword(skill, "skill", 3.0 if required else 1.5, required)

    # Other repeated terms ("stakeholders", "data pipelines") that aren't in the skills list.
    skill_stems = {stem(w) for s in keywords for w in s.split()}
    counts, surfaces = _candidate_terms(job_text)
    bigrams = [(t, n) for t, n in counts.most_common() if " " in t and n >= 2]
    unigrams = [(t, n) for t, n in counts.most_common() if " " not in t and n >= 2]
    picked = 0
    chosen_bigrams: dict[str, int] = {}
    # Phrases first ("email marketing"), then single words that also appear on their own.
    for term, n in bigrams + unigrams:
        if picked >= max_terms:
            break
        words = term.split()
        if any(w in skill_stems for w in words):
            continue
        if len(words) == 1 and any(term in b.split() and n <= bn for b, bn in chosen_bigrams.items()):
            continue
        if len(words) > 1:
            chosen_bigrams[term] = n
        weight = 1.0 + (0.5 if len(words) > 1 else 0) + min(n - 2, 3) * 0.25
        keywords[term] = Keyword(term, "term", weight, True, surfaces[term])
        picked += 1

    return sorted(keywords.values(), key=lambda k: (-k.weight, k.term))


def cv_contains(keyword: Keyword, cv_original: str, cv_norm_expanded: str, cv_stems: set[str]) -> bool:
    if keyword.kind == "skill":
        return has_skill(keyword.term, cv_original, cv_norm_expanded)
    words = keyword.term.split()
    if len(words) == 1:
        return words[0] in cv_stems
    return keyword.term in cv_stems  # bigram stems are stored in the same set


def cv_stem_set(cv_text: str) -> set[str]:
    tokens = [t for t in tokenize(cv_text) if t not in STOPWORDS]
    stems = [stem(t) for t in tokens]
    return set(stems) | {f"{a} {b}" for a, b in zip(stems, stems[1:])}
