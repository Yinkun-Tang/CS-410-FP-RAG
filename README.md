# IRS Instructions Scraper

This project scrapes HTML instruction pages from `irs.gov/instructions` and saves structured JSON Lines with preserved Markdown content and metadata.

## Setup

```bash
cd "$(pwd)/Users/aditagarwal/Desktop/College/Fall 2025 Classes/CS 410/Final Project/tax_rag"
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Commands

- Discover all instruction page URLs and save to `data/raw/irs_instructions/discovered_urls.json`:

```bash
python -m irs_scraper.cli discover --out data/raw/irs_instructions --cache
```

- Scrape a single page (e.g., Form 56 instructions):

```bash
python -m irs_scraper.cli scrape-one --url https://www.irs.gov/instructions/i56 --out data/raw/irs_instructions --cache
```

- Scrape all pages:

```bash
python -m irs_scraper.cli scrape-all --out data/raw/irs_instructions --cache
```

Outputs include per-page JSONL files, an aggregate `all_instructions.jsonl`, and a `manifest.csv` with metadata.
