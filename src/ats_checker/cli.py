"""Command line interface: ats-check CV --job JOB [options]"""

from __future__ import annotations

import argparse
import sys

from . import __version__
from .readers import UnsupportedFileError, read_document
from .report import to_json, to_markdown, to_text
from .scorer import score_cv
from .web import JobFetchError, fetch_job_text, is_url


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="ats-check",
        description="Check the ATS score of a CV against a job description.",
    )
    p.add_argument("cv", help="CV file (.pdf, .docx, .txt or .md)")
    p.add_argument("-j", "--job", required=True, help="job ad: a link (https://...), a file (.pdf/.docx/.txt/.md), or '-' to paste it")
    p.add_argument("--save-job", metavar="FILE", help="save the job text that was read (handy for checking a link worked)")
    p.add_argument("-t", "--title", help="job title (default: first line of the job description)")
    p.add_argument("-f", "--format", choices=["text", "json", "markdown"], default="text")
    p.add_argument("-o", "--output", help="write the report to this file instead of the screen")
    p.add_argument("--min-score", type=int, help="exit with code 2 if the score is below this (useful in CI)")
    p.add_argument("--no-color", action="store_true", help="disable coloured output")
    p.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        cv_text = read_document(args.cv)
        if args.job == "-":
            job_text = sys.stdin.read()
        elif is_url(args.job):
            print(f"Fetching job ad from {args.job} ...", file=sys.stderr)
            job_text = fetch_job_text(args.job)
        else:
            job_text = read_document(args.job)
    except (FileNotFoundError, UnsupportedFileError, JobFetchError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if not job_text.strip():
        print("error: the job description is empty", file=sys.stderr)
        return 1

    if args.save_job:
        with open(args.save_job, "w", encoding="utf-8") as fh:
            fh.write(job_text)

    result = score_cv(cv_text, job_text, job_title=args.title)

    if args.format == "json":
        report = to_json(result)
    elif args.format == "markdown":
        report = to_markdown(result)
    else:
        use_color = not args.no_color and not args.output and sys.stdout.isatty()
        report = to_text(result, color=use_color)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(report)
        print(f"Score {result.score}/100. Report written to {args.output}")
    else:
        print(report)

    if args.min_score is not None and result.score < args.min_score:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
