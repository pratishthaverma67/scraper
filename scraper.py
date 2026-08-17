"""
scraper.py
 
A small, polite web scraper for https://books.toscrape.com/.
 
It scrapes a configurable number of listing pages (default 3), cleans
the raw HTML text into structured data, validates every record against
the Book Pydantic schema, and writes the valid records to
output/books.json.
 
Run directly:
 
    python scraper.py
 
See README.md for full usage and design notes.
"""
 
from __future__ import annotations
 
import json
import logging
import time
import urllib.robotparser
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin
 
import requests
from bs4 import BeautifulSoup
from pydantic import ValidationError
 
from models import Book
from utils import (
    DataCleaningError,
    clean_availability,
    clean_price,
    clean_title,
    normalize_rating,
)
 
# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------
 
BASE_URL = "https://books.toscrape.com/"
ROBOTS_URL = urljoin(BASE_URL, "robots.txt")
 
PAGES_TO_SCRAPE = 3           # how many listing pages to visit
REQUEST_DELAY_SECONDS = 1.0   # polite delay between requests (configurable)
REQUEST_TIMEOUT_SECONDS = 10  # every request must have a timeout
 
USER_AGENT = "PratishthaBookScraper/1.0 (+contact: student-project@example.com)"
 
OUTPUT_PATH = Path(__file__).parent / "output" / "books.json"
 
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("book_scraper")
 
 
@dataclass
class ScrapeStats:
    """Tracks counts so we can honestly report what actually happened."""
 
    pages_attempted: int = 0
    pages_fetched: int = 0
    records_scraped: int = 0
    records_valid: int = 0
    records_invalid: int = 0
 
 
def check_robots_txt(base_url: str, user_agent: str) -> bool:
    """Fetch and consult robots.txt before scraping anything.
 
    Returns True if the site permits fetching the catalogue paths we
    need, False otherwise. Fails safe: if robots.txt cannot be read,
    we do NOT assume permission -- we log a warning and refuse to scrape.
    """
    logger.info("Checking robots.txt at %s", ROBOTS_URL)
    parser = urllib.robotparser.RobotFileParser()
    parser.set_url(ROBOTS_URL)
 
    try:
        parser.read()
    except Exception as exc:  # noqa: BLE001 - robots.txt fetch can fail many ways
        logger.warning("Could not read robots.txt (%s); refusing to scrape.", exc)
        return False
 
    allowed = parser.can_fetch(user_agent, base_url)
    catalogue_allowed = parser.can_fetch(user_agent, urljoin(base_url, "catalogue/"))
 
    if allowed and catalogue_allowed:
        logger.info("robots.txt permits scraping for User-Agent '%s'.", user_agent)
        return True
 
    logger.warning("robots.txt disallows scraping the required paths.")
    return False
 
 
def build_session(user_agent: str) -> requests.Session:
    """Create a requests Session with a clear, identifying User-Agent."""
    session = requests.Session()
    session.headers.update({"User-Agent": user_agent})
    return session
 
 
def fetch_page(session: requests.Session, url: str) -> requests.Response | None:
    """Fetch a single page with a timeout and full error handling.
 
    Returns the Response on success, or None on any failure. Never
    raises -- callers can rely on a None return to mean "skip this page".
    """
    try:
        logger.info("Fetching %s", url)
        response = session.get(url, timeout=REQUEST_TIMEOUT_SECONDS)
        response.raise_for_status()
        logger.info("Fetched %s successfully (status %s)", url, response.status_code)
        return response
    except requests.exceptions.Timeout:
        logger.error("Request timed out for %s", url)
    except requests.exceptions.ConnectionError as exc:
        logger.error("Connection error for %s: %s", url, exc)
    except requests.exceptions.HTTPError as exc:
        logger.error("HTTP error for %s: %s", url, exc)
    except requests.exceptions.RequestException as exc:
        logger.error("Request failed for %s: %s", url, exc)
    return None
 
 
def parse_book_list_page(html: str, page_url: str) -> list[dict]:
    """Parse one listing page into a list of raw (uncleaned) book dicts.
 
    Each dict has the raw text pulled straight from the HTML, keyed by
    the same field names the Book schema expects. Cleaning happens
    separately so parsing failures on one book don't affect others.
    """
    soup = BeautifulSoup(html, "html.parser")
    raw_books: list[dict] = []
 
    for article in soup.select("article.product_pod"):
        try:
            title_tag = article.select_one("h3 a")
            price_tag = article.select_one("p.price_color")
            availability_tag = article.select_one("p.availability")
            rating_tag = article.select_one("p.star-rating")
 
            if not (title_tag and price_tag and availability_tag and rating_tag):
                logger.warning("Skipping a book with missing HTML elements on %s", page_url)
                continue
 
            raw_books.append(
                {
                    "title": title_tag.get("title", title_tag.text),
                    "price": price_tag.text,
                    "availability": availability_tag.text,
                    "rating_classes": rating_tag.get("class", []),
                    "url": urljoin(page_url, title_tag.get("href", "")),
                }
            )
        except Exception as exc:  # noqa: BLE001 - one malformed book must not stop the page
            logger.warning("Skipping a malformed book entry on %s: %s", page_url, exc)
            continue
 
    return raw_books
 
 
def get_next_page_url(html: str, current_url: str) -> str | None:
    """Return the absolute URL of the 'next' page, or None if there isn't one."""
    soup = BeautifulSoup(html, "html.parser")
    next_link = soup.select_one("li.next a")
    if next_link and next_link.get("href"):
        return urljoin(current_url, next_link["href"])
    return None
 
 
def clean_and_validate(raw_book: dict) -> Book | None:
    """Clean one raw book dict and validate it against the Book schema.
 
    Returns a validated Book on success, or None if cleaning or schema
    validation fails. Every failure is logged; nothing raises upward.
    """
    try:
        cleaned = {
            "title": clean_title(raw_book["title"]),
            "price": clean_price(raw_book["price"]),
            "availability": clean_availability(raw_book["availability"]),
            "rating": normalize_rating(raw_book["rating_classes"]),
            "url": raw_book["url"],
        }
    except DataCleaningError as exc:
        logger.warning("Data cleaning error for %r: %s", raw_book.get("title"), exc)
        return None
    except KeyError as exc:
        logger.warning("Missing expected field %s in raw book %r", exc, raw_book)
        return None
 
    try:
        return Book(**cleaned)
    except ValidationError as exc:
        logger.warning("Validation error for book %r: %s", cleaned.get("title"), exc)
        return None
 
 
def scrape(pages_to_scrape: int = PAGES_TO_SCRAPE) -> tuple[list[Book], ScrapeStats]:
    """Run the full scrape: robots check -> fetch -> parse -> clean -> validate.
 
    Returns the list of validated Book objects and a ScrapeStats summary.
    """
    stats = ScrapeStats()
    valid_books: list[Book] = []
 
    if not check_robots_txt(BASE_URL, USER_AGENT):
        logger.error("robots.txt does not permit scraping; aborting.")
        return valid_books, stats
 
    session = build_session(USER_AGENT)
    logger.info("Starting scrape of up to %d page(s)", pages_to_scrape)
 
    current_url = BASE_URL
    for page_number in range(1, pages_to_scrape + 1):
        if current_url is None:
            logger.warning("No further pages available; stopping at page %d", page_number - 1)
            break
 
        stats.pages_attempted += 1
        logger.info("Fetching page %d: %s", page_number, current_url)
        response = fetch_page(session, current_url)
 
        if response is None:
            logger.error("Skipping page %d due to fetch failure", page_number)
            # Still respect the delay before trying the next page.
            time.sleep(REQUEST_DELAY_SECONDS)
            continue
 
        stats.pages_fetched += 1
        raw_books = parse_book_list_page(response.text, response.url)
        logger.info("Extracted %d books from page %d", len(raw_books), page_number)
        stats.records_scraped += len(raw_books)
 
        for raw_book in raw_books:
            book = clean_and_validate(raw_book)
            if book is None:
                stats.records_invalid += 1
                continue
            stats.records_valid += 1
            valid_books.append(book)
 
        next_url = get_next_page_url(response.text, response.url)
        current_url = next_url
 
        # Be polite: wait before the next request, unless we're already done.
        if page_number < pages_to_scrape and current_url is not None:
            time.sleep(REQUEST_DELAY_SECONDS)
 
    return valid_books, stats
 
 
def save_books(books: list[Book], output_path: Path = OUTPUT_PATH) -> None:
    """Write validated books to JSON, UTF-8 encoded, pretty-printed."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    data = [book.to_json_dict() for book in books]
    with output_path.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
    logger.info("Wrote %d validated book(s) to %s", len(books), output_path)
 
 
def report(stats: ScrapeStats, expected: int = 60) -> None:
    """Log an honest summary comparing what we got to what was expected."""
    logger.info("Scraping completed")
    logger.info("Pages attempted: %d, pages fetched: %d", stats.pages_attempted, stats.pages_fetched)
    logger.info("Total records scraped: %d", stats.records_scraped)
    logger.info("Total records invalid: %d", stats.records_invalid)
    logger.info("Total valid books: %d", stats.records_valid)
 
    if stats.records_valid < expected:
        shortfall = expected - stats.records_valid
        logger.warning(
            "Collected %d valid book(s), which is %d short of the expected %d. "
            "This can happen if a page failed to fetch, contained fewer books "
            "than usual, or some records failed validation. No records were "
            "fabricated to make up the difference.",
            stats.records_valid,
            shortfall,
            expected,
        )
    else:
        logger.info("Expected record count of %d met or exceeded.", expected)
 
 
def main() -> None:
    books, stats = scrape(PAGES_TO_SCRAPE)
    save_books(books)
    report(stats, expected=60)
 
 
if __name__ == "__main__":
    main()
 