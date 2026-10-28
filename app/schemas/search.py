"""Request/response schemas for POST /verses/search."""
from pydantic import Field

from app.schemas.base import CamelModel
from app.schemas.verse import VerseOut


class SearchRequest(CamelModel):
    text: str = Field(min_length=1, max_length=500)  # free text, or a chip's feeling word


class SearchResponse(CamelModel):
    feeling_label: str
    verses: list[VerseOut]
