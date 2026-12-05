"""Application services implementing the news lifecycle."""
from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from .exceptions import (
    ArticleNotFoundError,
    NewsModuleDatabaseError,
    SavedArticleNotFoundError,
)
from .models import NewsArticle, SavedNews
from .repository import NewsRepository


class NewsService:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]):
        self.session_factory = session_factory

    async def ingest_articles(self, articles: list[dict]) -> int:
        """Insert a validated batch atomically; expiry is deliberately separate."""
        try:
            async with self.session_factory() as session:
                async with session.begin():
                    inserted = 0
                    for article_data in articles:
                        if await NewsRepository.add_article_if_new(session, article_data):
                            inserted += 1
                    return inserted
        except SQLAlchemyError as exc:
            raise NewsModuleDatabaseError("Could not ingest news articles.") from exc

    async def cleanup_expired(self) -> int:
        try:
            async with self.session_factory() as session:
                async with session.begin():
                    return await NewsRepository.cleanup_expired(session)
        except SQLAlchemyError as exc:
            raise NewsModuleDatabaseError("Could not clean up expired news articles.") from exc

    async def get_latest_news(self) -> list[NewsArticle]:
        try:
            async with self.session_factory() as session:
                return await NewsRepository.get_latest_news(session)
        except SQLAlchemyError as exc:
            raise NewsModuleDatabaseError("Could not retrieve latest news.") from exc

    async def get_recent_news(self) -> list[NewsArticle]:
        try:
            async with self.session_factory() as session:
                return await NewsRepository.get_recent_news(session)
        except SQLAlchemyError as exc:
            raise NewsModuleDatabaseError("Could not retrieve recently fetched news.") from exc

    async def mark_as_read(self, article_id: UUID) -> None:
        try:
            async with self.session_factory() as session:
                async with session.begin():
                    updated = await NewsRepository.mark_as_read(session, article_id)
                    if not updated:
                        raise ArticleNotFoundError(
                            f"Article '{article_id}' was not found or has expired."
                        )
        except SQLAlchemyError as exc:
            raise NewsModuleDatabaseError("Could not mark the article as read.") from exc

    async def save_article(self, article_id: UUID) -> dict:
        try:
            async with self.session_factory() as session:
                async with session.begin():
                    saved = await NewsRepository.save_article(session, article_id)
                    if saved is None:
                        raise ArticleNotFoundError(
                            f"Article '{article_id}' was not found or has expired."
                        )
                    await session.flush()
                    return {
                        "id": saved.id,
                        "title": saved.title,
                        "summary": saved.summary,
                        "source": saved.source,
                        "original_url": saved.original_url,
                        "saved_at": saved.saved_at,
                    }
        except SQLAlchemyError as exc:
            raise NewsModuleDatabaseError("Could not save the article.") from exc

    async def get_saved_news(
        self,
        start_at: datetime | None = None,
        end_at: datetime | None = None,
    ) -> list[SavedNews]:
        try:
            async with self.session_factory() as session:
                return await NewsRepository.get_saved_news(session, start_at, end_at)
        except SQLAlchemyError as exc:
            raise NewsModuleDatabaseError("Could not retrieve saved news.") from exc

    async def delete_saved_article(self, saved_id: UUID) -> None:
        try:
            async with self.session_factory() as session:
                async with session.begin():
                    deleted = await NewsRepository.delete_saved_article(session, saved_id)
                    if not deleted:
                        raise SavedArticleNotFoundError(
                            f"Saved article '{saved_id}' was not found."
                        )
        except SQLAlchemyError as exc:
            raise NewsModuleDatabaseError("Could not delete the saved article.") from exc
