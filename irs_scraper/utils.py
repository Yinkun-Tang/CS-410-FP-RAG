import hashlib
import re
from typing import Optional


def slugify(text: str) -> str:
    text = text.strip().lower()
    text = re.sub(r"[^a-z0-9\-\_]+", "-", text)
    text = re.sub(r"-+", "-", text)
    return text.strip("-")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def extract_form_code_from_url(url: str) -> Optional[str]:
    # e.g., https://www.irs.gov/instructions/i56 -> i56
    m = re.search(r"/instructions/([a-z0-9\-]+)$", url)
    return m.group(1) if m else None
