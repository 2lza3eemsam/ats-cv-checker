"""Fetch a job advert from a URL and turn it into plain text.

Most job boards (Greenhouse, Lever, Workable, Indeed, LinkedIn public pages, company career sites)
embed the advert as schema.org JobPosting JSON-LD for Google Jobs. We use that when it exists,
because it is clean, and fall back to the visible text of the page otherwise.
"""

from __future__ import annotations

import gzip
import json
import re
import urllib.error
import urllib.request
import zlib
from html import unescape
from html.parser import HTMLParser

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36 ats-cv-checker"
)
SKIP_TAGS = {"script", "style", "noscript", "svg", "nav", "footer", "header", "form", "button", "iframe", "template"}
BLOCK_TAGS = {
    "p", "div", "br", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article",
    "tr", "table", "dd", "dt", "blockquote", "main",
}


class JobFetchError(RuntimeError):
    pass


def is_url(value: str) -> bool:
    return bool(re.match(r"^https?://", value.strip(), re.I))


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in SKIP_TAGS:
            self._skip += 1
        elif tag == "title":
            self._in_title = True
        elif tag in BLOCK_TAGS and not self._skip:
            self.parts.append("\n- " if tag == "li" else "\n")

    def handle_endtag(self, tag):
        if tag in SKIP_TAGS and self._skip:
            self._skip -= 1
        elif tag == "title":
            self._in_title = False
        elif tag in BLOCK_TAGS and not self._skip:
            self.parts.append("\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self._skip:
            self.parts.append(data)

    def text(self) -> str:
        raw = "".join(self.parts)
        lines = [re.sub(r"[ \t\xa0]+", " ", l).strip() for l in raw.splitlines()]
        out, blank = [], False
        for line in lines:
            if line in ("", "-"):
                if not blank and out:
                    out.append("")
                blank = True
            else:
                out.append(line)
                blank = False
        return "\n".join(out).strip()


def html_to_text(html: str) -> str:
    parser = _TextExtractor()
    parser.feed(html)
    parser.close()
    return parser.text()


def _iter_json_ld(html: str):
    for match in re.finditer(
        r"<script[^>]+type=[\"']application/ld\+json[\"'][^>]*>(.*?)</script>", html, re.I | re.S
    ):
        try:
            data = json.loads(match.group(1).strip())
        except json.JSONDecodeError:
            continue
        stack = [data]
        while stack:
            item = stack.pop()
            if isinstance(item, list):
                stack.extend(item)
            elif isinstance(item, dict):
                yield item
                stack.extend(v for k, v in item.items() if k in ("@graph", "mainEntity", "itemListElement"))


def job_from_json_ld(html: str) -> str | None:
    """Return 'title + description' from a schema.org JobPosting, if the page has one."""
    for item in _iter_json_ld(html):
        kind = item.get("@type")
        kinds = kind if isinstance(kind, list) else [kind]
        if "JobPosting" not in kinds or not item.get("description"):
            continue
        parts = [unescape(str(item.get("title", ""))).strip()]
        description = unescape(str(item["description"]))
        parts.append(html_to_text(description) if "<" in description else description.strip())
        for key in ("qualifications", "skills", "responsibilities", "experienceRequirements"):
            value = item.get(key)
            if isinstance(value, str) and value.strip():
                parts.append(html_to_text(unescape(value)))
        return "\n\n".join(p for p in parts if p)
    return None


def _main_content(html: str) -> str:
    """Prefer <main> or <article> when the page has one, to skip menus and cookie banners."""
    for tag in ("main", "article"):
        m = re.search(rf"<{tag}\b[^>]*>(.*)</{tag}>", html, re.I | re.S)
        if m and len(html_to_text(m.group(1)).split()) > 80:
            return m.group(1)
    return html


# Legal and HR boilerplate that appears on most job pages but says nothing about the job.
# Leaving it in would make words like "veterans" or "status" look like keywords.
BOILERPLATE = re.compile(
    r"equal (employment )?opportunity|affirmative action|regardless of (race|age|sex)|protected veteran|"
    r"reasonable accommodation|privacy (policy|notice)|cookie|salary range|base salary|pay range|"
    r"indicates a required field|apply for this job|e-?verify|right to work|recruitment agenc|"
    r"we do not accept unsolicited|background check",
    re.I,
)


def strip_boilerplate(text: str) -> str:
    paragraphs = re.split(r"\n\s*\n", text)
    kept = [p for p in paragraphs if not BOILERPLATE.search(p)]
    return "\n\n".join(kept).strip()


def _page_title(html: str) -> str:
    """The job title: the first <h1> if there is one, otherwise the <title> tag."""
    m = re.search(r"<h1\b[^>]*>(.*?)</h1>", html, re.I | re.S)
    if m:
        title = html_to_text(m.group(1))
        if title:
            return title
    parser = _TextExtractor()
    parser.feed(html)
    return re.sub(r"^job application for\s+", "", unescape(parser.title).strip(), flags=re.I)


def extract_job_text(html: str) -> str:
    structured = job_from_json_ld(html)
    if structured and len(structured.split()) > 30:
        return strip_boilerplate(structured)
    title = _page_title(html)
    body = strip_boilerplate(html_to_text(_main_content(html)))
    if title:
        body = body.replace(title, "", 1).lstrip() if body.startswith(title) else body
        body = f"{title}\n\n{body}"
    return body


def _decode(body: bytes, encoding: str, charset: str | None) -> str:
    if encoding == "gzip":
        body = gzip.decompress(body)
    elif encoding == "deflate":
        body = zlib.decompress(body)
    return body.decode(charset or "utf-8", errors="replace")


def fetch_job_text(url: str, timeout: float = 20.0) -> str:
    """Download a job advert page and return its text."""
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:
            raw = resp.read()
            content_type = resp.headers.get_content_type()
            text = _decode(raw, resp.headers.get("Content-Encoding", ""), resp.headers.get_content_charset())
    except urllib.error.HTTPError as exc:
        hint = " The site may block automated access or need you to log in." if exc.code in (401, 403, 429, 999) else ""
        raise JobFetchError(f"Couldn't load the job ad (HTTP {exc.code}).{hint} Save the text to a .txt file instead.") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise JobFetchError(f"Couldn't reach {url}: {getattr(exc, 'reason', exc)}") from exc

    job_text = text if content_type == "text/plain" else extract_job_text(text)
    if len(job_text.split()) < 40:
        raise JobFetchError(
            "The page didn't contain enough readable text. It may load the job with JavaScript or need a "
            "login (common on LinkedIn). Copy the job description into a .txt file, or use '--job -' and paste it."
        )
    return job_text
