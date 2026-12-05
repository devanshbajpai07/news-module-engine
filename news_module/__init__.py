"""Public exports for the reusable news module."""
from .contracts import (
    ArticleRejection,
    IngestionResult,
    NewsArticleData,
    NewsArticleInput,
    SavedNewsData,
)
from .exceptions import (
    ArticleNotFoundError,
    InvalidArticleError,
    NewsModuleConfigurationError,
    NewsModuleDatabaseError,
    NewsModuleError,
    SavedArticleNotFoundError,
)
from .public import NewsModule

__all__ = [
    "NewsModule",
    "NewsArticleInput",
    "NewsArticleData",
    "SavedNewsData",
    "ArticleRejection",
    "IngestionResult",
    "NewsModuleError",
    "ArticleNotFoundError",
    "SavedArticleNotFoundError",
    "InvalidArticleError",
    "NewsModuleConfigurationError",
    "NewsModuleDatabaseError",
]
