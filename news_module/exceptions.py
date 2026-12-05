"""Stable domain exceptions exposed by news_module."""


class NewsModuleError(Exception):
    """Base exception for all news module errors."""


class ArticleNotFoundError(NewsModuleError):
    """An active article does not exist or has expired."""


class SavedArticleNotFoundError(NewsModuleError):
    """A saved article does not exist."""


class InvalidArticleError(NewsModuleError):
    """Article input violates the public contract."""


class NewsModuleConfigurationError(NewsModuleError):
    """The module was constructed with invalid configuration."""


class NewsModuleDatabaseError(NewsModuleError):
    """A database operation failed; the original error is chained."""
