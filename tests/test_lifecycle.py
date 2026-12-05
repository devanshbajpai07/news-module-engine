from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import delete, select

from news_module import (
    ArticleNotFoundError,
    NewsArticleInput,
    NewsModule,
    SavedArticleNotFoundError,
)
from news_module.models import NewsArticle, SavedNews


@pytest.mark.asyncio
async def test_full_news_lifecycle(database):
    module = NewsModule(database)
    token = uuid4().hex
    url = f"https://example.com/{token}"

    result = await module.ingest_articles([
        NewsArticleInput(
            title="Test article", summary="Test summary", source="Example",
            original_url=url,
        ),
        {"title": "Test article", "summary": "Duplicate", "source": "Example",
         "original_url": url},
        {"title": "", "summary": "Bad", "source": "Example",
         "original_url": url + "/bad"},
    ])
    assert (result.received, result.inserted, result.duplicates, result.rejected) == (3, 1, 1, 1)

    latest = await module.get_latest_news()
    article = next(item for item in latest if item.original_url == url)

    saved = await module.save_article(article.id)
    saved_again = await module.save_article(article.id)
    assert saved.id == saved_again.id

    await module.mark_as_read(article.id)
    assert all(item.id != article.id for item in await module.get_latest_news())
    assert any(item.id == article.id for item in await module.get_recent_news())

    # Expire the temporary row using the database, then ensure the snapshot remains.
    async with database() as session:
        async with session.begin():
            row = await session.scalar(
                select(NewsArticle).where(NewsArticle.id == article.id)
            )
            row.first_fetched_at = datetime.now(timezone.utc) - timedelta(hours=25)

    removed = await module.cleanup_expired()
    assert removed >= 1
    assert any(item.id == saved.id for item in await module.get_saved_news())

    with pytest.raises(ArticleNotFoundError):
        await module.save_article(article.id)

    await module.delete_saved_article(saved.id)
    with pytest.raises(SavedArticleNotFoundError):
        await module.delete_saved_article(saved.id)

    # Defensive cleanup for this test's unique URL.
    async with database() as session:
        async with session.begin():
            await session.execute(delete(NewsArticle).where(NewsArticle.canonical_url == url))
            await session.execute(delete(SavedNews).where(SavedNews.canonical_url == url))


@pytest.mark.asyncio
async def test_ingestion_does_not_perform_expiry_cleanup(database):
    module = NewsModule(database)
    token = uuid4().hex
    expired_url = f"https://example.com/expired/{token}"
    new_url = f"https://example.com/new/{token}"

    async with database() as session:
        async with session.begin():
            session.add(NewsArticle(
                title="Expired", summary="Old", source="Example",
                original_url=expired_url, canonical_url=expired_url,
                first_fetched_at=datetime.now(timezone.utc) - timedelta(hours=25),
            ))

    await module.ingest_articles([
        NewsArticleInput(title="New", summary="Fresh", source="Example", original_url=new_url)
    ])

    async with database() as session:
        old = await session.scalar(
            select(NewsArticle).where(NewsArticle.canonical_url == expired_url)
        )
        assert old is not None

    await module.cleanup_expired()
