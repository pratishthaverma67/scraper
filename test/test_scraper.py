"""
tests/test_scraper.py
 
Unit tests for the data cleaning functions, the Pydantic schema, and
the parsing/validation glue in scraper.py. These tests do NOT hit the
live website -- they use small, hand-crafted HTML snippets so the test
suite is fast and doesn't depend on network access.
"""
 
import sys
from pathlib import Path
 
import pytest
from pydantic import ValidationError
 
sys.path.insert(0, str(Path(__file__).parent.parent))
 
from models import Book  # noqa: E402
from scraper import clean_and_validate, parse_book_list_page  # noqa: E402
from utils import (  # noqa: E402
    DataCleaningError,
    clean_availability,
    clean_price,
    clean_title,
    normalize_rating,
)
 
# --------------------------------------------------------------------------
# Price cleaning
# --------------------------------------------------------------------------
 
 
def test_clean_price_strips_currency_symbol():
    assert clean_price("£51.77") == 51.77
 
 
def test_clean_price_handles_whitespace():
    assert clean_price("  £13.99  ") == 13.99
 
 
def test_clean_price_raises_on_garbage():
    with pytest.raises(DataCleaningError):
        clean_price("not a price")
 
 
def test_clean_price_raises_on_none():
    with pytest.raises(DataCleaningError):
        clean_price(None)
 
 
# --------------------------------------------------------------------------
# Availability cleaning
# --------------------------------------------------------------------------
 
 
def test_clean_availability_in_stock_is_true():
    assert clean_availability("In stock (22 available)") is True
 
 
def test_clean_availability_out_of_stock_is_false():
    assert clean_availability("Out of stock") is False
 
 
def test_clean_availability_is_case_insensitive():
    assert clean_availability("  IN STOCK (3 available)  ") is True
 
 
# --------------------------------------------------------------------------
# Rating normalization
# --------------------------------------------------------------------------
 
 
def test_normalize_rating_extracts_valid_word():
    assert normalize_rating(["star-rating", "Three"]) == "Three"
 
 
def test_normalize_rating_raises_when_missing():
    with pytest.raises(DataCleaningError):
        normalize_rating(["star-rating"])
 
 
def test_normalize_rating_raises_on_empty():
    with pytest.raises(DataCleaningError):
        normalize_rating([])
 
 
# --------------------------------------------------------------------------
# Title cleaning
# --------------------------------------------------------------------------
 
 
def test_clean_title_collapses_whitespace():
    assert clean_title("  A   Light  in\nthe Attic ") == "A Light in the Attic"
 
 
def test_clean_title_raises_on_blank():
    with pytest.raises(DataCleaningError):
        clean_title("   ")
 
 
# --------------------------------------------------------------------------
# Schema validation (Book model)
# --------------------------------------------------------------------------
 
 
def test_book_accepts_valid_data():
    book = Book(
        title="A Light in the Attic",
        price=51.77,
        rating="Three",
        availability=True,
        url="https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html",
    )
    assert book.price == 51.77
    assert book.rating == "Three"
 
 
def test_book_rejects_negative_price():
    with pytest.raises(ValidationError):
        Book(
            title="Bad Book",
            price=-5.0,
            rating="Three",
            availability=True,
            url="https://books.toscrape.com/catalogue/bad-book/index.html",
        )
 
 
def test_book_rejects_invalid_rating():
    with pytest.raises(ValidationError):
        Book(
            title="Bad Book",
            price=10.0,
            rating="Six",
            availability=True,
            url="https://books.toscrape.com/catalogue/bad-book/index.html",
        )
 
 
def test_book_rejects_invalid_url():
    with pytest.raises(ValidationError):
        Book(
            title="Bad Book",
            price=10.0,
            rating="Three",
            availability=True,
            url="not-a-url",
        )
 
 
def test_book_rejects_blank_title():
    with pytest.raises(ValidationError):
        Book(
            title="   ",
            price=10.0,
            rating="Three",
            availability=True,
            url="https://books.toscrape.com/catalogue/bad-book/index.html",
        )
 
 
# --------------------------------------------------------------------------
# Invalid record handling (clean_and_validate never raises)
# --------------------------------------------------------------------------
 
 
def test_clean_and_validate_returns_book_for_good_data():
    raw = {
        "title": "A Light in the Attic",
        "price": "£51.77",
        "availability": "In stock (22 available)",
        "rating_classes": ["star-rating", "Three"],
        "url": "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html",
    }
    book = clean_and_validate(raw)
    assert isinstance(book, Book)
    assert book.price == 51.77
 
 
def test_clean_and_validate_returns_none_for_bad_price():
    raw = {
        "title": "Broken Price Book",
        "price": "free",
        "availability": "In stock (1 available)",
        "rating_classes": ["star-rating", "Two"],
        "url": "https://books.toscrape.com/catalogue/broken/index.html",
    }
    assert clean_and_validate(raw) is None
 
 
def test_clean_and_validate_returns_none_for_missing_field():
    raw = {
        "title": "Missing Fields Book",
        "price": "£9.99",
        "availability": "In stock (1 available)",
        # rating_classes missing entirely
        "url": "https://books.toscrape.com/catalogue/missing/index.html",
    }
    assert clean_and_validate(raw) is None
 
 
def test_clean_and_validate_returns_none_for_bad_url():
    raw = {
        "title": "Bad URL Book",
        "price": "£9.99",
        "availability": "In stock (1 available)",
        "rating_classes": ["star-rating", "Four"],
        "url": "not-a-real-url",
    }
    assert clean_and_validate(raw) is None
 
 
# --------------------------------------------------------------------------
# HTML parsing (using a small local HTML fixture, no network involved)
# --------------------------------------------------------------------------
 
SAMPLE_LISTING_HTML = """
<html><body>
<article class="product_pod">
    <p class="star-rating Three"></p>
    <h3><a href="catalogue/a-light-in-the-attic_1000/index.html"
           title="A Light in the Attic">A Light in ...</a></h3>
    <div class="product_price">
        <p class="price_color">£51.77</p>
        <p class="availability">In stock (22 available)</p>
    </div>
</article>
<article class="product_pod">
    <p class="star-rating One"></p>
    <h3><a href="catalogue/soumission_998/index.html" title="Soumission">Soumission</a></h3>
    <div class="product_price">
        <p class="price_color">£50.10</p>
        <p class="availability">Out of stock</p>
    </div>
</article>
<article class="product_pod">
    <!-- malformed: missing price -->
    <p class="star-rating Two"></p>
    <h3><a href="catalogue/broken_1/index.html" title="Broken Book">Broken Book</a></h3>
    <div class="product_price">
        <p class="availability">In stock (1 available)</p>
    </div>
</article>
</body></html>
"""
 
 
def test_parse_book_list_page_extracts_well_formed_books():
    raw_books = parse_book_list_page(SAMPLE_LISTING_HTML, "https://books.toscrape.com/index.html")
    # Two well-formed books, one malformed (missing price) skipped.
    assert len(raw_books) == 2
    assert raw_books[0]["title"] == "A Light in the Attic"
    assert raw_books[0]["url"].startswith("https://books.toscrape.com/catalogue/")
 
 
def test_parse_and_validate_pipeline_on_sample_html():
    raw_books = parse_book_list_page(SAMPLE_LISTING_HTML, "https://books.toscrape.com/index.html")
    validated = [b for b in (clean_and_validate(r) for r in raw_books) if b is not None]
    assert len(validated) == 2
    assert validated[0].availability is True
    assert validated[1].availability is False
 