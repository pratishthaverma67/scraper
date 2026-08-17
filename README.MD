Book Scraper

A small, polite web scraper that turns three pages of messy HTML from Books to Scrape into clean, schema-validated JSON.

1. Project Overview

The scraper visits the first three listing pages of the Books to Scrape practice site (a site built specifically for scraping practice), extracts ~60 book records, cleans the raw text into proper types (numbers, booleans, normalized strings), validates every record against a strict schema, and writes only the valid records to output/books.json.

It's built to be explainable in an interview: every step (fetch, parse, clean, validate, save) is a separate, testable function, and every failure mode is handled explicitly instead of being swallowed.

2. Features
Web scraping with requests + BeautifulSoup4
Data cleaning (price → float, availability → bool, rating → normalized word)
Schema validation with Pydantic
Robust error handling at every boundary (network, HTML, cleaning, validation)
Structured logging via Python's logging module
robots.txt compliance check before any scraping begins
Polite, configurable delay between requests
Request timeouts on every HTTP call
Clean, UTF-8 JSON output
Automated tests with pytest (no live network calls required)
3. Installation

Create and activate a virtual environment:

bash
python -m venv venv

Windows:

bash
venv\Scripts\activate

macOS / Linux:

bash
source venv/bin/activate

Install dependencies:

bash
pip install -r requirements.txt
4. Running the Scraper
bash
python scraper.py

This will:

Check https://books.toscrape.com/robots.txt and only proceed if scraping is permitted.
Fetch 3 listing pages (following the site's own "next page" links).
Extract, clean, and validate every book on those pages.
Write the valid records to output/books.json.
Log a final summary: how many records were scraped, how many were valid, and whether the expected count (60) was met.

You can change how many pages are scraped or how long the delay between requests is by editing PAGES_TO_SCRAPE and REQUEST_DELAY_SECONDS at the top of scraper.py.

5. Running Tests
bash
pytest

The test suite covers price cleaning, availability cleaning, rating normalization, schema validation (including rejected records), and the parse → clean → validate pipeline against a small local HTML fixture. It does not require a live connection to the target site, so it runs fast and works offline/in CI.

6. Output

Validated records are written to output/books.json as a UTF-8, pretty-printed JSON array, e.g.:

json
[
  {
    "title": "A Light in the Attic",
    "price": 51.77,
    "rating": "Three",
    "availability": true,
    "url": "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html"
  }
]
7. Design Decisions
Requests — the site is static HTML with no JavaScript rendering required, so a full browser automation tool (e.g. Selenium) would be unnecessary overhead. requests is lightweight and sufficient.
BeautifulSoup — a simple, well-known HTML parser that pairs naturally with requests for this kind of scraping task.
Pydantic — enforces the data contract (types, positive price, valid rating, valid URL) declaratively, and gives clear, structured error messages when a record doesn't conform, rather than trusting scraped data blindly.
Logging — using logging instead of print() gives leveled, timestamped output (INFO for progress, WARNING for skipped records, ERROR for failed requests), which is far more useful for diagnosing a scrape run than plain print statements.
Delays — a configurable time.sleep() between requests keeps the scraper from hammering the server with back-to-back requests.
Timeouts — every requests.get() call has an explicit timeout so the program can never hang indefinitely on a stalled connection.
8. Responsible Scraping

This scraper is intentionally polite:

It reads and respects robots.txt before making any scraping requests, using urllib.robotparser. If robots.txt disallows the required paths, or can't be read at all, the scraper refuses to proceed rather than assuming it's allowed.
It identifies itself with a clear, custom User-Agent (PratishthaBookScraper/1.0) instead of pretending to be a browser.
It waits between requests (default 1 second) instead of firing them back-to-back.
It only requests the minimum number of pages needed (3), rather than crawling the entire site.
It never retries aggressively on failure — a failed page is logged and skipped, not hammered with retries.
Project Structure
text
book-scraper/
│
├── scraper.py          # main scrape -> clean -> validate -> save pipeline
├── models.py            # Pydantic Book schema
├── utils.py              # pure data-cleaning helper functions
├── requirements.txt
├── README.md
├── output/
│   └── books.json        # generated after running scraper.py
└── tests/
    └── test_scraper.py   # pytest suite (no live network required)
A Note on Record Counts

The scraper never fabricates data. If a page fails to load, or some books fail validation, the final books.json will legitimately contain fewer than 60 records — and the log output will say exactly why (how many pages were fetched, how many records were scraped, how many passed/failed validation). This is by design: honest partial data beats silently padded fake data.