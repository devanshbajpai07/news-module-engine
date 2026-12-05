import asyncio
import os
import sys

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from news_module.models import Base


@pytest_asyncio.fixture
async def database():
    url = os.getenv("NEWS_MODULE_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set NEWS_MODULE_TEST_DATABASE_URL to run PostgreSQL integration tests.")

    engine = create_async_engine(url, pool_pre_ping=True)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def clear_test_tables():
        async with engine.begin() as connection:
            for table in reversed(Base.metadata.sorted_tables):
                await connection.execute(table.delete())

    # This fixture is only safe against a dedicated disposable test database.
    await clear_test_tables()
    try:
        yield factory
    finally:
        await clear_test_tables()
        await engine.dispose()
