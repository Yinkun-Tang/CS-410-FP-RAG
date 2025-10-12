from __future__ import annotations

import datetime as dt
from typing import Dict, Optional, List

import requests
from bs4 import BeautifulSoup
from markdownify import markdownify as md

from .utils import sha256_text, extract_form_code_from_url


USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15"
)


def fetch_page_html(url: str, session: requests.Session) -> str:
    resp = session.get(url, headers={"User-Agent": USER_AGENT}, timeout=60)
    resp.raise_for_status()
    return resp.text


def extract_main_content_html(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")

    # Prefer role="main" or <main>
    main = soup.find(attrs={"role": "main"}) or soup.find("main")
    if main:
        return str(main)

    # Fallback to large content container patterns used by irs.gov
    for sel in [
        "div#main-content",
        "div.region-content",
        "article",
        "div.content",
    ]:
        node = soup.select_one(sel)
        if node:
            return str(node)

    # As a final fallback, return whole body
    body = soup.find("body")
    return str(body) if body else html


def remove_unwanted_tags(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    for t in soup.find_all(["script", "style", "noscript"]):
        t.decompose()
    return str(soup)


def html_to_markdown_preserve_tables(html: str) -> str:
    cleaned = remove_unwanted_tags(html)
    return md(
        cleaned,
        heading_style="ATX",
        # Choose an explicit conversion set to preserve structure including tables
        convert=[
            "a", "p", "span", "div", "table", "thead", "tbody", "tr", "th", "td",
            "ul", "ol", "li", "img", "h1", "h2", "h3", "h4", "h5", "h6",
            "code", "pre", "blockquote"
        ],
        escape_asterisks=False,
    ).strip()


def detect_language_from_url(url: str) -> str:
    slug = (url.rstrip("/").split("/"))[-1]
    if slug.endswith("sp"):
        return "es"
    if slug.endswith("kr"):
        return "ko"
    if slug.endswith("ru"):
        return "ru"
    if slug.endswith("vt"):
        return "vi"
    return "en"


def parse_headings(html: str) -> List[str]:
    soup = BeautifulSoup(html, "lxml")
    headings: List[str] = []
    for tag in ["h1", "h2", "h3"]:
        for h in soup.find_all(tag):
            text = h.get_text(" ", strip=True)
            if text:
                headings.append(f"{tag}:{text}")
    return headings


def find_pdf_url(html: str) -> Optional[str]:
    soup = BeautifulSoup(html, "lxml")
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if href.lower().endswith(".pdf"):
            return href
    return None


def parse_metadata(html: str, url: str, markdown: str) -> Dict[str, Optional[str]]:
    soup = BeautifulSoup(html, "lxml")
    title = (soup.find("title").get_text(strip=True) if soup.find("title") else None)

    # Attempt to extract a revision hint if present
    revision = None
    for selector in [
        "span.revisiondate",
        "div.revisiondate",
        "p:contains(Revision)",
        "p:contains(rev)",
    ]:
        node = soup.select_one(selector)
        if node:
            text = node.get_text(" ", strip=True)
            if text:
                revision = text
                break

    return {
        "title": title,
        "source_url": url,
        "form_code": extract_form_code_from_url(url),
        "language": detect_language_from_url(url),
        "retrieved_at": dt.datetime.utcnow().isoformat() + "Z",
        "revision_hint": revision,
        "pdf_url": find_pdf_url(html),
        "headings": parse_headings(html),
        "word_count": len(markdown.split()),
    }


def scrape_instruction_page(url: str, session: requests.Session) -> Dict:
    html = fetch_page_html(url, session)
    main_html = extract_main_content_html(html)
    markdown = html_to_markdown_preserve_tables(main_html)
    metadata = parse_metadata(html, url, markdown)

    record = {
        "type": "irs_instruction_page",
        "metadata": {
            **metadata,
            "content_sha256": sha256_text(markdown),
            "content_length": len(markdown),
        },
        "content_markdown": markdown,
        "raw_main_html": main_html,
    }
    return record
