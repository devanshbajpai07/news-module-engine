"""Conservative article URL validation and canonicalization."""
from __future__ import annotations

from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import HttpUrl, TypeAdapter, ValidationError


_HTTP_URL_ADAPTER = TypeAdapter(HttpUrl)


_TRACKING_PARAMETERS = {"fbclid", "gclid", "mc_cid", "mc_eid", "igshid"}


def validate_article_url(value: str) -> None:
    """Validate an HTTP(S) URL without rewriting the supplied string."""
    if not isinstance(value, str) or not value or value != value.strip():
        raise ValueError("Article URL must be a non-empty URL without surrounding whitespace.")
    if len(value) > 8192:
        raise ValueError("Article URL exceeds the maximum supported length.")

    try:
        validated = _HTTP_URL_ADAPTER.validate_python(value)
        parsed = urlsplit(value)
        parsed.port  # Access validates malformed and out-of-range ports.
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
            raise ValueError("URL must include an HTTP(S) scheme and hostname.")
    except (ValidationError, ValueError) as exc:
        raise ValueError("Article URL must be a valid absolute HTTP or HTTPS URL.") from exc

    if validated.username is not None or validated.password is not None:
        raise ValueError("Article URLs cannot contain embedded credentials.")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Article URLs cannot contain embedded credentials.")


def canonicalize_url(original_url: str) -> str:
    """
    Produce a stable deduplication key while preserving meaningful URL data.

    Removes common tracking parameters and fragments; normalizes scheme,
    hostname, default ports and trailing slashes. Does not merge www/non-www
    hosts or HTTP/HTTPS URLs, and does not discard unknown query parameters.
    """
    validate_article_url(original_url)
    parsed = urlsplit(original_url)

    scheme = parsed.scheme.lower()
    hostname = (parsed.hostname or "").lower()

    # Preserve IPv6 host syntax.
    if ":" in hostname and not hostname.startswith("["):
        hostname = f"[{hostname}]"

    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Article URL contains an invalid port.") from exc

    if (scheme == "http" and port == 80) or (scheme == "https" and port == 443):
        port = None

    netloc = hostname if port is None else f"{hostname}:{port}"

    query_parameters = parse_qsl(parsed.query, keep_blank_values=True)
    filtered = [
        (key, value)
        for key, value in query_parameters
        if not key.lower().startswith("utm_")
        and key.lower() not in _TRACKING_PARAMETERS
    ]
    # Sorting makes parameter order irrelevant for duplicate detection.
    filtered.sort()
    query = urlencode(filtered, doseq=True)

    path = parsed.path or "/"
    if path != "/":
        path = path.rstrip("/") or "/"

    return urlunsplit((scheme, netloc, path, query, ""))
