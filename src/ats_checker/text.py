"""Text normalisation, tokenising and a small skills vocabulary."""

from __future__ import annotations

import re

STOPWORDS = set("""
a about above across after again against all also am an and any are as at be because been before being
below between both but by can could did do does doing down during each either etc every few for from
further get gets had has have having he her here hers him his how i if in into is it its itself just
least less like may me might more most must my no nor not now of off on once one only or other our ours
out over own per plus same she should so some such than that the their them then there these they this
those through to too under until up upon us very via was we well were what when where which while who
whom why will with within without would you your yours yourself able across ability strong excellent
good great new key including include includes etc using use used work working works role team teams
company candidate candidates job position opportunity looking join ideal responsibilities requirements
required preferred qualifications experience years year plus minimum least knowledge understanding
skills skill environment day based help make ensure provide within across other others related various
want wants need needs build building built design designing own owning deploy improve improving keep
create creating develop developing manage managing deliver delivering drive driving
help helping lead leading write writing join apply applying application remote fast reliable best great hands-on etc. e.g. i.e.
want wants need needs will we're you'll you're what's it's they're must-have nice-to-have bonus
""".split())

# Canonical forms so "JS", "Javascript" and "javascript" count as the same skill.
SYNONYMS = {
    "js": "javascript", "ts": "typescript", "py": "python", "golang": "go",
    "node": "node.js", "nodejs": "node.js", "node js": "node.js",
    "reactjs": "react", "react.js": "react", "vuejs": "vue", "vue.js": "vue",
    "nextjs": "next.js", "postgres": "postgresql", "k8s": "kubernetes",
    "ml": "machine learning", "ai": "artificial intelligence", "nlp": "natural language processing",
    "ci cd": "ci/cd", "cicd": "ci/cd", "amazon web services": "aws", "google cloud": "gcp",
    "google cloud platform": "gcp", "microsoft azure": "azure", "ms excel": "excel",
    "microsoft excel": "excel", "powerbi": "power bi", "scikit learn": "scikit-learn", "sklearn": "scikit-learn",
    "rest api": "rest", "restful": "rest", "restful api": "rest", "rest apis": "rest",
    "oop": "object-oriented programming", "ux": "user experience", "ui": "user interface",
}

# Known hard skills and tools. Multi-word entries are matched as phrases.
SKILLS = {
    # languages
    "python", "java", "javascript", "typescript", "c", "c++", "c#", "go", "rust", "ruby", "php", "kotlin",
    "swift", "scala", "r", "matlab", "sql", "bash", "html", "css", "dart", "perl", "lua",
    # frameworks / libraries
    "react", "angular", "vue", "next.js", "node.js", "express", "django", "flask", "fastapi", "spring",
    "spring boot", ".net", "rails", "laravel", "flutter", "react native", "pandas", "numpy",
    "scikit-learn", "tensorflow", "pytorch", "keras", "spark", "hadoop", "airflow", "dbt", "graphql",
    "rest", "grpc", "tailwind", "bootstrap", "jquery", "redux", "selenium", "pytest", "jest", "cypress",
    # data / infra
    "postgresql", "mysql", "mongodb", "redis", "elasticsearch", "kafka", "rabbitmq", "snowflake",
    "bigquery", "redshift", "dynamodb", "sqlite", "oracle", "aws", "gcp", "azure", "docker",
    "kubernetes", "terraform", "ansible", "jenkins", "github actions", "gitlab", "ci/cd", "git", "linux",
    "nginx", "serverless", "lambda", "microservices", "devops", "mlops", "prometheus", "grafana",
    # data / analysis
    "excel", "tableau", "power bi", "looker", "statistics", "machine learning", "deep learning",
    "artificial intelligence", "natural language processing", "computer vision", "data analysis",
    "data visualization", "data engineering", "etl", "a/b testing", "llm", "generative ai",
    # practices
    "agile", "scrum", "kanban", "jira", "confluence", "tdd", "unit testing", "object-oriented programming",
    "system design", "api design", "security", "accessibility", "seo", "figma", "sketch",
    "user experience", "user interface", "product management", "project management", "stakeholder management",
    "salesforce", "hubspot", "sap", "crm", "erp", "google analytics", "copywriting", "budgeting",
    "forecasting", "financial modeling", "accounting", "recruiting", "negotiation", "customer success",
    # soft skills that ATS often screen for
    "communication", "leadership", "teamwork", "problem solving", "collaboration", "mentoring",
    "time management", "attention to detail", "critical thinking",
}

ACTION_VERBS = set("""
achieved accelerated architected automated boosted built championed coached collaborated conceived
created cut debugged decreased delivered designed developed directed drove enabled engineered
established expanded generated grew guided implemented improved increased initiated launched led
maintained managed mentored migrated modernized negotiated optimized orchestrated organized owned
pioneered planned produced programmed published raised redesigned reduced refactored resolved
revamped saved scaled secured shipped simplified spearheaded streamlined supervised trained
transformed tripled doubled upgraded won wrote analyzed analysed coordinated deployed integrated
""".split())

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9+#./-]*[a-z0-9+#]|[a-z0-9]")


def normalize(text: str) -> str:
    text = text.lower().replace("’", "'").replace("–", "-").replace("—", "-")
    return re.sub(r"\s+", " ", text)


def tokenize(text: str) -> list[str]:
    """Split text into lowercase tokens, keeping things like c++, c#, node.js and ci/cd intact."""
    return [canonical(t) for t in _TOKEN_RE.findall(normalize(text))]


def canonical(term: str) -> str:
    term = term.strip().lower()
    return SYNONYMS.get(term, term)


def stem(word: str) -> str:
    """Very small suffix stripper so 'developing' and 'developed' match 'develop'."""
    for suffix in ("ations", "ation", "ments", "ment", "ings", "ing", "ies", "ers", "er", "ed", "es", "s"):
        if len(word) > len(suffix) + 3 and word.endswith(suffix):
            base = word[: -len(suffix)]
            return base + "y" if suffix == "ies" else base
    return word


def find_phrase(phrase: str, normalized_text: str) -> bool:
    """True if `phrase` appears in the text as a whole word/phrase."""
    pattern = r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9+#])"
    return re.search(pattern, normalized_text) is not None


def expand_synonyms(normalized_text: str) -> str:
    """Append canonical forms of any synonyms found, so phrase search sees them."""
    extra = [canon for alias, canon in SYNONYMS.items() if find_phrase(alias, normalized_text)]
    return normalized_text + " " + " ".join(extra) if extra else normalized_text
