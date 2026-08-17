"""
utils.py
 
Pure helper functions that clean and normalize the messy text pulled
straight out of the HTML into the plain Python types the Book schema
expects. Kept dependency-free and side-effect-free so they are easy
to unit test in isolation.
"""
 
import re
 
VALID_RATINGS = {"One", "Two", "Three", "Four", "Five"}
 
_PRICE_PATTERN = re.compile(r"[\d]+\.?\d*")
 
 
class DataCleaningError(ValueError):
    """Raised when a piece of scraped text cannot be cleaned/parsed."""
 
 
def clean_price(raw_price: str) -> float:
    """Convert a raw price string like '£51.77' into a float 51.77.
 
    Strips currency symbols and whitespace, then parses the remaining
    numeric text. Raises DataCleaningError if no number can be found.
    """
    if raw_price is None:
        raise DataCleaningError("price text is missing")
 
    match = _PRICE_PATTERN.search(raw_price.strip())
    if not match:
        raise DataCleaningError(f"could not parse a price from: {raw_price!r}")
 
    try:
        return float(match.group())
    except ValueError as exc:
        raise DataCleaningError(f"invalid numeric price: {raw_price!r}") from exc
 
 
def clean_availability(raw_availability: str) -> bool:
    """Convert availability text into a boolean.
 
    'In stock (22 available)' -> True
    'Out of stock'            -> False
    Anything unrecognized defaults to False (treated as not confirmed
    in stock) rather than raising, since availability wording can vary
    slightly across pages.
    """
    if raw_availability is None:
        raise DataCleaningError("availability text is missing")
 
    text = raw_availability.strip().lower()
    return "in stock" in text
 
 
def normalize_rating(css_classes) -> str:
    """Extract the star rating word from a tag's CSS class list.
 
    The site encodes rating as a CSS class, e.g. class="star-rating Three".
    `css_classes` is expected to be an iterable of class name strings.
    Raises DataCleaningError if no valid rating word is present.
    """
    if not css_classes:
        raise DataCleaningError("no CSS classes provided for rating")
 
    for css_class in css_classes:
        if css_class in VALID_RATINGS:
            return css_class
 
    raise DataCleaningError(f"no valid rating found in classes: {css_classes!r}")
 
 
def clean_title(raw_title: str) -> str:
    """Strip and collapse whitespace in a book title."""
    if raw_title is None:
        raise DataCleaningError("title text is missing")
 
    cleaned = " ".join(raw_title.split())
    if not cleaned:
        raise DataCleaningError("title is empty after cleaning")
    return cleaned
 