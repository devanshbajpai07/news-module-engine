import asyncio
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from news_module import NewsArticleInput, NewsModule
from news_module.models import NewsArticle, SavedNews


@pytest.mark.asyncio
async def test_concurrent_ingestion_deduplicates(database):
    module_a = NewsModule(database)
    module_b = NewsModule(database)
    url = f"https://example.com/concurrent/{uuid4().hex}"
    article = NewsArticleInput(
        title="Concurrent article",
        summary="Concurrent insert test.",
        source="Example",
        original_url=url,
    )

    first, second = await asyncio.gather(
        module_a.ingest_articles([article]),
        module_b.ingest_articles([article]),
    )

    assert first.inserted + second.inserted == 1
    assert first.duplicates + second.duplicates == 1

    async with database() as session:
        count = await session.scalar(
            select(func.count()).select_from(NewsArticle).where(
                NewsArticle.canonical_url == url
            )
        )
        assert count == 1


@pytest.mark.asyncio
async def test_concurrent_saves_return_same_snapshot(database):
    module = NewsModule(database)
    url = f"https://example.com/save-race/{uuid4().hex}"
    result = await module.ingest_articles([
        NewsArticleInput(
            title="Save race",
            summary="Concurrent save test.",
            source="Example",
            original_url=url,
        )
    ])
    assert result.inserted == 1

    article = next(
        item for item in await module.get_latest_news()
        if item.original_url == url
    )

    saved_a, saved_b = await asyncio.gather(
        module.save_article(article.id),
        module.save_article(article.id),
    )
    assert saved_a.id == saved_b.id

    async with database() as session:
        count = await session.scalar(
            select(func.count()).select_from(SavedNews).where(
                SavedNews.canonical_url == url
            )
        )
        assert count == 1
