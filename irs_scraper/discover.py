from __future__ import annotations

import datetime as dt
import re
from typing import Iterable, List, Tuple

import requests
from bs4 import BeautifulSoup

INSTRUCTIONS_INDEX_URL = "https://www.irs.gov/instructions"


def fetch_listing_html(session: requests.Session) -> str:
    resp = session.get(INSTRUCTIONS_INDEX_URL, timeout=30)
    resp.raise_for_status()
    return resp.text


def is_instruction_link(href: str) -> bool:
    # Match HTML instruction pages, which are under /instructions/<slug>
    # We exclude direct PDF links (.pdf) here; the page itself will link the PDF.
    if not href:
        return False
    if not href.startswith("https://www.irs.gov/instructions/"):
        return False
    if href.endswith(".pdf"):
        return False
    # Avoid anchors duplicates
    href_no_anchor = href.split("#", 1)[0]
    # Simple sanity: ensure the tail path contains at least one alnum
    tail = href_no_anchor.rsplit("/", 1)[-1]
    return bool(re.search(r"[a-z0-9]", tail))


def parse_listing_for_instruction_urls(html: str) -> List[Tuple[str, str]]:
    """
    Return list of (title, url) for all HTML instruction pages in all languages found.
    We err on the side of inclusion (false positives OK per requirements).
    """
    soup = BeautifulSoup(html, "lxml")

    results: List[Tuple[str, str]] = []

    # The page uses a large HTML table. We'll select all anchors with /instructions/
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if is_instruction_link(href):
            title = a.get_text(strip=True) or href
            results.append((title, href))

    # De-duplicate by URL while keeping first title
    seen = set()
    deduped: List[Tuple[str, str]] = []
    for title, url in results:
        if url not in seen:
            seen.add(url)
            deduped.append((title, url))

    return deduped


def discover_all_instruction_urls(session: requests.Session | None = None) -> List[Tuple[str, str]]:
    own_session = False
    if session is None:
        session = requests.Session()
        own_session = True
    try:
        html = fetch_listing_html(session)
        return parse_listing_for_instruction_urls(html)
    finally:
        if own_session:
            session.close()
