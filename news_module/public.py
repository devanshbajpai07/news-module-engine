"""Public facade. All consumers should interact through this class."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import datetime
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from .contracts import (
    ArticleRejection,
    IngestionResult,
    NewsArticleData,
    NewsArticleInput,
    SavedNewsData,
)
from .exceptions import (
    InvalidArticleError,
    NewsModuleConfigurationError,
)
from .news_service import NewsService
from .urls import canonicalize_url


class NewsModule:
    """Reusable news persistence and lifecycle interface."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]):
        if not callable(session_factory):
            raise NewsModuleConfigurationError("session_factory must be callable.")
        self._service = NewsService(session_factory)

    async def ingest_articles(
        self,
        articles: Iterable[NewsArticleInput | Mapping[str, object]],
    ) -> IngestionResult:
        """Validate each item, insert valid items, and report batch counts.

        Invalid items are rejected individually. A database failure rolls back
        the complete valid portion of the batch.
        """
        if isinstance(articles, (str, bytes, Mapping)):
            raise InvalidArticleError("articles must be an iterable of article inputs, not a single value.")
        try:
            received_items = list(articles)
        except TypeError as exc:
            raise InvalidArticleError("articles must be an iterable of article inputs.") from exc

        valid_payloads: list[dict] = []
        rejections: list[ArticleRejection] = []

        for index, item in enumerate(received_items):
            try:
                article = (
                    item if isinstance(item, NewsArticleInput)
                    else NewsArticleInput.model_validate(item)
                )
                payload = article.model_dump()
                payload["canonical_url"] = canonicalize_url(article.original_url)
                valid_payloads.append(payload)
            except (ValidationError, ValueError, TypeError):
                # Do not leak raw input or credentials in rejection details.
                rejections.append(
                    ArticleRejection(index=index, reason="Invalid article input.")
                )

        inserted = await self._service.ingest_articles(valid_payloads)
        duplicates = len(valid_payloads) - inserted

        return IngestionResult(
            received=len(received_items),
            inserted=inserted,
            duplicates=duplicates,
            rejected=len(rejections),
            rejections=rejections,
        )

    async def cleanup_expired(self) -> int:
        """Delete temporary articles whose first discovery was >=24h ago."""
        return await self._service.cleanup_expired()

    async def get_latest_news(self) -> list[NewsArticleData]:
        return [
            NewsArticleData.model_validate(item)
            for item in await self._service.get_latest_news()
        ]

    async def get_recent_news(self) -> list[NewsArticleData]:
        return [
            NewsArticleData.model_validate(item)
            for item in await self._service.get_recent_news()
        ]

    async def mark_as_read(self, article_id: UUID) -> None:
        await self._service.mark_as_read(article_id)

    async def save_article(self, article_id: UUID) -> SavedNewsData:
        item = await self._service.save_article(article_id)
        return SavedNewsData.model_validate(item)

    async def get_saved_news(
        self,
        start_at: datetime | None = None,
        end_at: datetime | None = None,
    ) -> list[SavedNewsData]:
        for label, value in (("start_at", start_at), ("end_at", end_at)):
            if value is not None and (value.tzinfo is None or value.utcoffset() is None):
                raise ValueError(f"{label} must be timezone-aware.")
        if start_at is not None and end_at is not None and start_at >= end_at:
            raise ValueError("start_at must be earlier than end_at.")

        items = await self._service.get_saved_news(start_at, end_at)
        return [SavedNewsData.model_validate(item) for item in items]

    async def delete_saved_article(self, saved_id: UUID) -> None:
        await self._service.delete_saved_article(saved_id)
