# News Module Engine

**Author:** Devansh Bajpai  
**License:** MIT

A reusable asynchronous Python package for news persistence and lifecycle management.

The package is a library, not a web backend or standalone server. Separate applications (for example, an AI worker and a FastAPI web application) can each instantiate `NewsModule` with their own SQLAlchemy async session factory while sharing the same PostgreSQL database.

## Responsibilities

- Validate incoming article data and preserve the supplied original URL.
- Canonicalize URLs conservatively for duplicate detection.
- Insert batches with per-item validation rejection counts and atomic database writes.
- Retrieve latest unread and recently fetched articles.
- Mark articles as read.
- Save independent snapshots that survive temporary article expiry.
- Retrieve and delete saved snapshots.
- Explicitly clean up temporary articles after 24 hours from first discovery.

The package does **not** collect news, generate summaries, schedule jobs, expose HTTP endpoints, authenticate users, run a server, or own the database engine lifecycle. The consuming application owns its HTTP/API layer and application lifecycle.

## Installation

Install the published package:

```bash
pip install news-module-engine
```

For local development from a cloned repository:

```bash
pip install "news-module-engine[migrations]"
pip install "news-module-engine[dev]"
```

For a TestPyPI installation before the production release:

```bash
python -m pip install --index-url https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ news-module==1.0.0
```

## Host application integration

The host application owns the database URL, engine, session factory and engine shutdown. The included factory is a convenience; a host may also provide its own compatible `async_sessionmaker`.

```python
from news_module import NewsModule
from news_module.database import create_database

engine, session_factory = create_database(DATABASE_URL)
news = NewsModule(session_factory)

# At host application shutdown:
await engine.dispose()
```

Each independently running application creates its own engine/session factory and `NewsModule` instance. They can point to the same PostgreSQL database. Do not share live SQLAlchemy sessions between processes. The supplied factory configures `expire_on_commit=False`. If you provide your own `async_sessionmaker`, use the same setting.

## Public API

```python
from news_module import NewsArticleInput

result = await news.ingest_articles([
    NewsArticleInput(
        title="Example headline",
        summary="A concise summary.",
        source="Example publisher",
        original_url="https://example.com/story?utm_source=feed",
    )
])

latest = await news.get_latest_news()
recent = await news.get_recent_news()
await news.mark_as_read(latest[0].id)
saved = await news.save_article(latest[0].id)
saved_items = await news.get_saved_news(start_at, end_at)
await news.delete_saved_article(saved.id)
deleted_count = await news.cleanup_expired()
```

`ingest_articles()` also accepts mappings. Invalid records are rejected individually and included in `IngestionResult.rejections` by input index. Valid records are ingested in one database transaction. If the database operation fails, the valid portion of that batch is rolled back.

`IngestionResult` exposes `received`, `inserted`, `duplicates`, `rejected` and `rejections`. The count invariant is:

`received = inserted + duplicates + rejected`

## Lifecycle semantics

- Latest News: unread records whose `first_fetched_at` is within the last 24 hours.
- Recently Fetched: all records within the last 24 hours, whether read or unread.
- Saved News: independent snapshots retained until explicitly deleted.
- Marking an article read does not save or delete it.
- Saving does not mark the source article as read.
- Re-ingesting an existing canonical URL does not reset `first_fetched_at`.
- Expiry cleanup is explicit. The scheduler/orchestrator must call `cleanup_expired()` before scheduled and manual collection workflows.
- Ingestion itself never performs expiry cleanup.
- A saved snapshot has no foreign key to the temporary article and survives its deletion.

Expiry and feed cutoffs use PostgreSQL's clock. The expiry boundary is inclusive (`first_fetched_at <= now() - 24 hours`); feed queries use the complementary strict boundary.

## URL identity

The original URL is retained for click-through. The canonical URL is an internal deduplication key. Canonicalization lowercases scheme/host, removes default ports, fragments and known tracking parameters, normalizes trailing slashes, and sorts retained query parameters. It preserves meaningful and unknown query parameters, `www` distinctions, and HTTP/HTTPS distinctions.

## Database schema and migrations

The package uses two PostgreSQL tables: `news_articles` and `saved_news`. This distribution intentionally contains **no Alembic configuration, migration scripts, migration credentials, or migration runner**. `NewsModule` never creates or changes database schema automatically.

For a larger application with multiple modules sharing one database, maintain **one central Alembic migration history** in the host application's private deployment repository. Import this package's SQLAlchemy metadata (from `news_module.models`) when configuring that migration environment, and coordinate schema changes there. The agent and web application should not each run independent migrations at startup.

The host application owns migration configuration and database credentials. Use a synchronous Psycopg URL for Alembic migrations; use an async Psycopg URL for normal `NewsModule` runtime connections.

## Exceptions

Public exceptions are exported from `news_module`:

- `NewsModuleError`
- `ArticleNotFoundError`
- `SavedArticleNotFoundError`
- `InvalidArticleError`
- `NewsModuleConfigurationError`
- `NewsModuleDatabaseError`

Database errors retain the underlying SQLAlchemy exception as `__cause__`. Validation failures in a batch are represented in the result rather than raised as batch-wide errors.

## Tests

Run unit tests:

```bash
pytest
```

PostgreSQL integration tests are enabled by setting `NEWS_MODULE_TEST_DATABASE_URL` to a **dedicated disposable test database** using an async Psycopg URL. The tests create the package tables and clear test tables. Never point this variable at production data.

PowerShell:

```powershell
$env:NEWS_MODULE_TEST_DATABASE_URL = "postgresql+psycopg://..."
pytest
```

The test configuration selects the Windows Selector event loop automatically on Windows. SQLite is not a substitute for PostgreSQL integration testing because ingestion uses PostgreSQL `ON CONFLICT` semantics and the module relies on PostgreSQL time and locking behaviour.

## Author and license

Created and maintained by **Devansh Bajpai**. Licensed under the [MIT License](LICENSE).
