# ATS CV Checker

Check how well your CV will do in an **Applicant Tracking System (ATS)** before you apply.
Give it your CV and the job description, and it gives you a score out of 100, the keywords
you're missing, and a short list of concrete fixes.

```
$ ats-check examples/sample_cv.txt --job examples/sample_job.txt

ATS CV SCORE
  88/100  Excellent match

Breakdown
  Keyword match              ████████████████░░░░  37.1 / 45
  Standard sections          ████████████████████  15.0 / 15
  Contact details            ████████████████████  10.0 / 10
  Impact (verbs & numbers)   ████████████████████  15.0 / 15
  ATS-friendly formatting    ███████████████░░░░░   7.5 / 10
  Job title match            █████████████░░░░░░░   3.3 / 5

Matched keywords (18)
  aws, ci/cd, communication, django, docker, fastapi, microservices, postgresql, python, rest, sql, backend engineer, kafka, payments platform, backend, engineer, payments, apis

Missing keywords (5)
  kubernetes, go, rabbitmq, senior backend, terraform

How to improve
  1. Add these required skills if you genuinely have them (in your skills section and in experience bullets): kubernetes.
  2. Work these job-description terms into your CV where they apply: go, rabbitmq, senior backend, terraform.
  3. Your CV is quite short. Add more detail on projects and achievements.
  4. Use the exact job title 'Senior Backend Engineer' somewhere in your CV, e.g. your summary or headline.
```

Try it on the included samples in [`examples/`](examples). Your CV never leaves your computer. The only network request is downloading the job ad when you give it a link.

## Features

- Reads **PDF, DOCX, TXT and Markdown** CVs and job descriptions
- Takes the job ad as a **link** too: paste the URL from Greenhouse, Lever, Workable, a company careers page and more
- Finds the **skills and repeated phrases** in the job description, and weights
  "Requirements" higher than "Nice to have"
- Understands common aliases: `JS` = `JavaScript`, `k8s` = `Kubernetes`, `Postgres` = `PostgreSQL`
- Checks **standard section headings**, **contact details**, **action verbs**,
  **quantified achievements**, **length**, **dates** and **layout problems** (tables, icons, scanned PDFs)
- Reports as **colour text, Markdown or JSON**
- `--min-score` flag so you can use it in scripts or CI
- Small, readable codebase with tests. Easy to extend.

## Install

Requires Python 3.10+.

```bash
git clone https://github.com/<your-username>/ats-cv-checker.git
cd ats-cv-checker
pip install .
```

For development:

```bash
pip install -e ".[dev]"
pytest
```

## Usage

```bash
# Check against a job ad link
ats-check cv.pdf --job "https://jobs.lever.co/company/1234-abcd"

# ...and save the job text it read, to double-check
ats-check cv.pdf --job "https://jobs.lever.co/company/1234-abcd" --save-job job.txt

# Or use a saved job ad file
ats-check cv.pdf --job job.txt

# Paste the job description straight in (finish with Ctrl-D / Ctrl-Z on Windows)
ats-check cv.docx --job -

# Tell it the job title if the first line of the job ad isn't the title
ats-check cv.pdf --job job.txt --title "Data Analyst"

# Save a Markdown report
ats-check cv.pdf --job job.txt --format markdown --output report.md

# JSON for other tools
ats-check cv.pdf --job job.txt --format json

# Fail (exit code 2) if the score is under 70
ats-check cv.pdf --job job.txt --min-score 70
```

### Job ad links

When `--job` is a link, the tool downloads the page and pulls out the job text. It uses the
structured job data most job boards publish for Google Jobs when it's there, otherwise the main
text of the page. Legal boilerplate (equal opportunity statements, salary notices, privacy text)
is dropped so it doesn't count as keywords.

Some sites block automated access or need a login, LinkedIn in particular. If a link doesn't
work you'll get a clear message: copy the job description into a `.txt` file, or use `--job -`
and paste it.

You can also run it without installing: `PYTHONPATH=src python -m ats_checker cv.pdf --job job.txt`.

### Use it from Python

```python
from ats_checker import score_cv
from ats_checker.readers import read_document

result = score_cv(read_document("cv.pdf"), read_document("job.txt"))
print(result.score, result.rating)
print(result.missing_keywords)
for tip in result.suggestions:
    print("-", tip)
```

## How the score works

| Category | Points | What it checks |
|---|---|---|
| Keyword match | 45 | Skills and repeated phrases from the job ad. Required skills count 3x, nice-to-haves 1.5x, other phrases about 1x. |
| Standard sections | 15 | Clear `Experience`, `Education` and `Skills` headings (a `Summary` is a bonus). |
| Contact details | 10 | Email, phone number and a LinkedIn/GitHub/portfolio link. |
| Impact | 15 | Bullets that start with action verbs and include numbers (%, $, counts). |
| ATS-friendly formatting | 10 | Sensible length, readable text, dates present, no table/column layouts. |
| Job title match | 5 | The job title appears in your CV. |

Ratings: **80+** excellent, **65+** good, **50+** fair, below 50 weak.

Real ATS products (Workday, Greenhouse, Lever, Taleo...) all differ and don't publish their
rules. This tool models the checks they commonly have in common, so treat the score as a guide
and always tailor your CV honestly. Only add skills you actually have.

## Project layout

```
src/ats_checker/
  readers.py    # PDF / DOCX / TXT text extraction
  web.py        # downloads job ads from a link
  text.py       # tokenising, synonyms, skills vocabulary, action verbs
  keywords.py   # pulls keywords from the job description
  scorer.py     # the six scoring categories and suggestions
  report.py     # text, Markdown and JSON output
  cli.py        # the ats-check command
tests/          # pytest suite with sample CVs and job ads
```

## Contributing

Contributions are welcome, especially new skills and synonyms in `text.py`, support for more
languages, and better section detection. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
