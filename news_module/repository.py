"""Database queries. This module is internal; consumers use NewsModule."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from .models import NewsArticle, SavedNews


class NewsRepository:
    @staticmethod
    async def add_article_if_new(session: AsyncSession, article_data: dict) -> bool:
        statement = (
            insert(NewsArticle)
            .values(**article_data)
            .on_conflict_do_nothing(index_elements=[NewsArticle.canonical_url])
            .returning(NewsArticle.id)
        )
        result = await session.execute(statement)
        return result.scalar_one_or_none() is not None

    @staticmethod
    async def get_latest_news(session: AsyncSession) -> list[NewsArticle]:
        cutoff = func.now() - text("INTERVAL '24 hours'")
        statement = (
            select(NewsArticle)
            .where(NewsArticle.is_read.is_(False), NewsArticle.first_fetched_at > cutoff)
            .order_by(NewsArticle.first_fetched_at.desc(), NewsArticle.id)
        )
        result = await session.scalars(statement)
        return list(result.all())

    @staticmethod
    async def get_recent_news(session: AsyncSession) -> list[NewsArticle]:
        cutoff = func.now() - text("INTERVAL '24 hours'")
        statement = (
            select(NewsArticle)
            .where(NewsArticle.first_fetched_at > cutoff)
            .order_by(NewsArticle.first_fetched_at.desc(), NewsArticle.id)
        )
        result = await session.scalars(statement)
        return list(result.all())

    @staticmethod
    async def mark_as_read(session: AsyncSession, article_id: UUID) -> bool:
        statement = (
            update(NewsArticle)
            .where(NewsArticle.id == article_id)
            .values(is_read=True)
            .returning(NewsArticle.id)
        )
        result = await session.execute(statement)
        return result.scalar_one_or_none() is not None

    @staticmethod
    async def cleanup_expired(session: AsyncSession) -> int:
        cutoff = func.now() - text("INTERVAL '24 hours'")
        statement = delete(NewsArticle).where(NewsArticle.first_fetched_at <= cutoff)
        result = await session.execute(statement)
        return max(result.rowcount or 0, 0)

    @staticmethod
    async def save_article(session: AsyncSession, article_id: UUID) -> SavedNews | None:
        # Lock the source row so expiry cleanup cannot delete it between
        # reading the snapshot and inserting the saved copy.
        statement = (
            select(NewsArticle)
            .where(NewsArticle.id == article_id)
            .with_for_update()
        )
        article = await session.scalar(statement)
        if article is None:
            return None

        values = {
            "title": article.title,
            "summary": article.summary,
            "source": article.source,
            "original_url": article.original_url,
            "canonical_url": article.canonical_url,
        }
        insert_statement = (
            insert(SavedNews)
            .values(**values)
            .on_conflict_do_nothing(index_elements=[SavedNews.canonical_url])
            .returning(SavedNews)
        )
        result = await session.execute(insert_statement)
        saved = result.scalar_one_or_none()
        if saved is not None:
            return saved

        # A concurrent or previous save already created the snapshot.
        existing_statement = select(SavedNews).where(
            SavedNews.canonical_url == article.canonical_url
        )
        return await session.scalar(existing_statement)

    @staticmethod
    async def get_saved_news(
        session: AsyncSession,
        start_at: datetime | None = None,
        end_at: datetime | None = None,
    ) -> list[SavedNews]:
        statement = select(SavedNews)
        if start_at is not None:
            statement = statement.where(SavedNews.saved_at >= start_at)
        if end_at is not None:
            statement = statement.where(SavedNews.saved_at < end_at)
        statement = statement.order_by(SavedNews.saved_at.desc(), SavedNews.id)
        result = await session.scalars(statement)
        return list(result.all())

    @staticmethod
    async def delete_saved_article(session: AsyncSession, saved_id: UUID) -> bool:
        statement = (
            delete(SavedNews)
            .where(SavedNews.id == saved_id)
            .returning(SavedNews.id)
        )
        result = await session.execute(statement)
        return result.scalar_one_or_none() is not None
