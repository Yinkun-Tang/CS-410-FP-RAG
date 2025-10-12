from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path
from typing import List, Tuple

import requests
import requests_cache
from tqdm import tqdm

from .discover import discover_all_instruction_urls
from .scrape_page import scrape_instruction_page


DEFAULT_DATA_DIR = Path("data/raw/irs_instructions")


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def write_jsonl(records, outfile: Path) -> None:
    with outfile.open("w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def write_manifest(rows: List[dict], outfile: Path) -> None:
    if not rows:
        return
    fieldnames = sorted(rows[0].keys())
    with outfile.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def run_discover(session: requests.Session) -> List[Tuple[str, str]]:
    return discover_all_instruction_urls(session)


def run_scrape(urls: List[Tuple[str, str]], out_dir: Path, session: requests.Session) -> None:
    ensure_dir(out_dir)
    records = []
    manifest_rows = []

    for title, url in tqdm(urls, desc="Scraping instruction pages"):
        try:
            rec = scrape_instruction_page(url, session)
            records.append(rec)

            md = rec["content_markdown"]
            meta = rec["metadata"]

            # one file per page: use slug as identifier
            slug = url.rstrip("/").split("/")[-1]
            jsonl_path = out_dir / f"{slug}.jsonl"
            write_jsonl([rec], jsonl_path)

            manifest_rows.append({
                "url": url,
                "slug": slug,
                "title": meta.get("title"),
                "language": meta.get("language"),
                "content_sha256": meta.get("content_sha256"),
                "content_length": meta.get("content_length"),
                "retrieved_at": meta.get("retrieved_at"),
            })
        except Exception as e:
            # Log error and continue
            manifest_rows.append({
                "url": url,
                "slug": url.rstrip("/").split("/")[-1],
                "error": str(e),
            })

    # Aggregate JSONL of all pages as well
    aggregate_path = out_dir / "all_instructions.jsonl"
    write_jsonl(records, aggregate_path)

    # Write manifest
    manifest_path = out_dir / "manifest.csv"
    write_manifest(manifest_rows, manifest_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="IRS Instructions scraper")
    parser.add_argument("command", choices=["discover", "scrape-one", "scrape-all"], help="Action to perform")
    parser.add_argument("--url", dest="url", help="Single page URL when using scrape-one")
    parser.add_argument("--out", dest="out_dir", default=str(DEFAULT_DATA_DIR), help="Output directory")
    parser.add_argument("--cache", dest="use_cache", action="store_true", help="Use requests-cache")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)

    if args.use_cache:
        requests_cache.install_cache(".cache/irs_cache")

    with requests.Session() as session:
        if args.command == "discover":
            urls = run_discover(session)
            ensure_dir(out_dir)
            # Save discovered URLs
            out_file = out_dir / "discovered_urls.json"
            with out_file.open("w", encoding="utf-8") as f:
                json.dump(urls, f, ensure_ascii=False, indent=2)
            print(f"Discovered {len(urls)} instruction pages. Saved to {out_file}")
        elif args.command == "scrape-one":
            if not args.url:
                raise SystemExit("--url is required for scrape-one")
            run_scrape([(args.url, args.url)], out_dir, session)
        elif args.command == "scrape-all":
            urls = run_discover(session)
            run_scrape(urls, out_dir, session)


if __name__ == "__main__":
    main()
