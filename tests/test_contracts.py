import pytest
from pydantic import ValidationError

from news_module import IngestionResult, NewsArticleInput


def test_ingestion_result_enforces_count_invariant():
    result = IngestionResult(received=5, inserted=2, duplicates=2, rejected=1,
                             rejections=[{"index": 4, "reason": "Invalid article input."}])
    assert result.received == result.inserted + result.duplicates + result.rejected


def test_ingestion_result_rejects_inconsistent_counts():
    with pytest.raises(ValidationError):
        IngestionResult(received=3, inserted=2, duplicates=0, rejected=0)


def test_article_input_rejects_extra_fields():
    with pytest.raises(ValidationError):
        NewsArticleInput(
            title="Title", summary="Summary", source="Example",
            original_url="https://example.com", ignored="not allowed"
        )
