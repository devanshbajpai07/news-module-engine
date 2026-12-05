import pytest
from pydantic import ValidationError

from news_module import NewsArticleInput
from news_module.urls import canonicalize_url


def test_tracking_parameters_removed():
    assert canonicalize_url(
        "https://example.com/article/123?utm_source=mail&fbclid=abc"
    ) == "https://example.com/article/123"


def test_scheme_and_host_normalized_and_default_port_removed():
    assert canonicalize_url("HTTPS://EXAMPLE.COM:443/story/") == "https://example.com/story"


def test_fragment_removed():
    assert canonicalize_url("https://example.com/story#comments") == "https://example.com/story"


def test_meaningful_query_parameters_preserved_and_sorted():
    assert canonicalize_url(
        "https://example.com/story?z=2&id=1"
    ) == "https://example.com/story?id=1&z=2"


def test_www_and_non_www_are_not_merged():
    assert canonicalize_url("https://www.example.com/story") != canonicalize_url(
        "https://example.com/story"
    )


def test_http_and_https_are_not_merged():
    assert canonicalize_url("http://example.com/story") != canonicalize_url(
        "https://example.com/story"
    )


def test_original_url_is_preserved():
    original = "HTTPS://EXAMPLE.COM:443/story?utm_source=mail"
    article = NewsArticleInput(
        title="Title", summary="Summary", source="Example", original_url=original
    )
    assert article.original_url == original


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "https:///missing-host",
        "https://user:password@example.com/story",
        "https://example.com:99999/story",
    ],
)
def test_invalid_urls_rejected(url):
    with pytest.raises((ValidationError, ValueError)):
        NewsArticleInput(
            title="Title", summary="Summary", source="Example", original_url=url
        )


def test_empty_path_is_normalized_to_root():
    assert canonicalize_url("https://example.com") == "https://example.com/"
