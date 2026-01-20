"""
Pydantic models for Audiobookshelf Custom Metadata Provider API
"""
from typing import Optional
from pydantic import BaseModel, Field


class AuthorModel(BaseModel):
    """Author model"""
    name: str


class SeriesModel(BaseModel):
    """Series model"""
    series: str
    sequence: Optional[str] = None


class BookMetadata(BaseModel):
    """
    Book metadata model for Audiobookshelf
    Conforms to custom-metadata-provider-specification.yaml
    """
    id: str = Field(..., description="Unique book identifier (Litres ID)")
    title: str = Field(..., description="Book title")
    subtitle: Optional[str] = Field(None, description="Subtitle")
    author: Optional[str] = Field(None, description="Author (string)")
    authors: list[AuthorModel] = Field(default_factory=list, description="List of authors")
    narrator: Optional[str] = Field(None, description="Narrator (string)")
    narrators: list[str] = Field(default_factory=list, description="List of narrators")
    series: list[SeriesModel] = Field(default_factory=list, description="Series")
    genres: list[str] = Field(default_factory=list, description="Genres/tags")
    publishedYear: Optional[str] = Field(None, description="Publication year")
    publishedDate: Optional[str] = Field(None, description="Publication date")
    publisher: Optional[str] = Field(None, description="Publisher")
    description: Optional[str] = Field(None, description="Description")
    isbn: Optional[str] = Field(None, description="ISBN")
    asin: Optional[str] = Field(None, description="ASIN")
    language: Optional[str] = Field(None, description="Language")
    explicit: bool = Field(False, description="Contains explicit content")
    cover: Optional[str] = Field(None, description="Cover URL")


class SearchResponse(BaseModel):
    """Search response"""
    matches: list[BookMetadata] = Field(default_factory=list)


class BookResponse(BaseModel):
    """Detailed book information response"""
    id: str
    title: str
    subtitle: Optional[str] = None
    author: Optional[str] = None
    authors: list[AuthorModel] = Field(default_factory=list)
    narrator: Optional[str] = None
    narrators: list[str] = Field(default_factory=list)
    series: list[SeriesModel] = Field(default_factory=list)
    genres: list[str] = Field(default_factory=list)
    publishedYear: Optional[str] = None
    publishedDate: Optional[str] = None
    publisher: Optional[str] = None
    description: Optional[str] = None
    isbn: Optional[str] = None
    asin: Optional[str] = None
    language: Optional[str] = None
    explicit: bool = False
    cover: Optional[str] = None
