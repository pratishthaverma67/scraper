"""
models.py
 
Defines the Pydantic schema used to validate every scraped book record
before it is allowed into the final JSON output.
"""
 
from typing import Literal
 
from pydantic import BaseModel, Field, HttpUrl, field_validator
 
VALID_RATINGS = ("One", "Two", "Three", "Four", "Five")
 
 
class Book(BaseModel):
    """A single, validated book record.
 
    Any book that fails to satisfy these constraints is rejected by
    Pydantic with a ValidationError, which the scraper catches, logs,
    and skips -- it never allows a bad record into the final dataset.
    """
 
    title: str = Field(..., min_length=1, description="Full book title")
    price: float = Field(..., gt=0, description="Price in GBP as a positive number")
    rating: Literal["One", "Two", "Three", "Four", "Five"]
    availability: bool = Field(..., description="True if the book is in stock")
    url: HttpUrl = Field(..., description="Absolute URL to the book's detail page")
 
    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str) -> str:
        """Reject titles that are empty or only whitespace."""
        stripped = value.strip()
        if not stripped:
            raise ValueError("title must not be blank")
        return stripped
 
    def to_json_dict(self) -> dict:
        """Return a plain, JSON-serializable dict (HttpUrl -> str)."""
        return {
            "title": self.title,
            "price": self.price,
            "rating": self.rating,
            "availability": self.availability,
            "url": str(self.url),
        }
 