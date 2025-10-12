from __future__ import annotations

import datetime as dt
from typing import Dict, Optional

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


def html_to_markdown_preserve_tables(html: str) -> str:
    # markdownify preserves tables when table_converter is default; ensure headings and links kept.
    # Use bullets for lists and keep code blocks as-is.
    return md(
        html,
        heading_style="ATX",
        strip=['script', 'style', 'noscript'],
        convert=['a', 'p', 'span', 'div', 'table', 'thead', 'tbody', 'tr', 'th', 'td', 'ul', 'ol', 'li', 'img', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6'],
        escape_asterisks=False,
    ).strip()


def parse_metadata(html: str, url: str) -> Dict[str, Optional[str]]:
    soup = BeautifulSoup(html, "lxml")
    title = (soup.find("title").get_text(strip=True) if soup.find("title") else None)

    # Attempt to extract revision date/version if present in the page, sometimes within headers
    revision = None
    for selector in [
        "span.revisiondate",
        "div.revisiondate",
        "p:contains('Revision')",
        "p:contains('rev')",
    ]:
        node = soup.select_one(selector)
        if node:
            text = node.get_text(" ", strip=True)
            if text:
                revision = text
                break

    meta = {
        "title": title,
        "source_url": url,
        "form_code": extract_form_code_from_url(url),
        "language": detect_language_from_url(url),
        "retrieved_at": dt.datetime.utcnow().isoformat() + "Z",
        "revision_hint": revision,
    }
    return meta


def detect_language_from_url(url: str) -> str:
    # IRS instructions URLs for languages often include language code like iw7sp (Spanish) or Chinese pages; we mark unknown as "en" default
    # Simple heuristic: if trailing slug ends with known code fragments
    slug = (url.rstrip("/").split("/"))[-1]
    if slug.endswith("sp"):
        return "es"
    if slug.endswith("kr"):
        return "ko"
    if slug.endswith("ru"):
        return "ru"
    if slug.endswith("vt"):
        return "vi"
    # Default
    return "en"


def scrape_instruction_page(url: str, session: requests.Session) -> Dict:
    html = fetch_page_html(url, session)
    main_html = extract_main_content_html(html)
    markdown = html_to_markdown_preserve_tables(main_html)
    metadata = parse_metadata(html, url)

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
