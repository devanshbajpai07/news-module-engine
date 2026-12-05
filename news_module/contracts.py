"""Stable Pydantic contracts exposed by news_module."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .urls import validate_article_url


class NewsArticleInput(BaseModel):
    """An article submitted by a collector or another consumer."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=500)
    summary: str = Field(min_length=1)
    source: str = Field(min_length=1, max_length=150)
    original_url: str = Field(min_length=1)

    @field_validator("title", "summary", "source")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank.")
        return value

    @field_validator("original_url")
    @classmethod
    def validate_original_url(cls, value: str) -> str:
        validate_article_url(value)
        return value


class ArticleRejection(BaseModel):
    """Non-sensitive validation failure for one batch item."""

    index: int = Field(ge=0)
    reason: str


class IngestionResult(BaseModel):
    """Counts and validation details for a completed ingestion batch."""

    received: int = Field(ge=0)
    inserted: int = Field(ge=0)
    duplicates: int = Field(ge=0)
    rejected: int = Field(ge=0)
    rejections: list[ArticleRejection] = Field(default_factory=list)

    @model_validator(mode="after")
    def counts_are_consistent(self) -> "IngestionResult":
        if self.received != self.inserted + self.duplicates + self.rejected:
            raise ValueError("received must equal inserted + duplicates + rejected.")
        if self.rejected != len(self.rejections):
            raise ValueError("rejected must equal the number of rejection details.")
        return self


class NewsArticleData(BaseModel):
    """Public representation of an active news article."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    summary: str
    source: str
    original_url: str
    first_fetched_at: datetime
    is_read: bool


class SavedNewsData(BaseModel):
    """Public representation of a saved article snapshot."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    summary: str
    source: str
    original_url: str
    saved_at: datetime
