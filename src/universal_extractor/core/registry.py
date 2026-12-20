"""ExtractorRegistry — maps extensions and URL patterns to extractor classes."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING
from urllib.parse import urlparse

if TYPE_CHECKING:
    from .base import BaseExtractor

logger = logging.getLogger(__name__)


def _url_host(url: str) -> str:
    """Host of `url` for domain-pattern matching: lower-case, no port, no trailing
    DNS-root dot. Returns "" (matches no domain pattern, so the scheme fallback
    applies) for an unparsable URL or a bracketed IP literal — an IPv6 host or
    zone id must never match a domain such as 'youtube.com'."""
    try:
        host = urlparse(url).hostname or ""
    except ValueError:  # e.g. "Invalid IPv6 URL" for "https://[::1"
        return ""
    if ":" in host:  # IPv6 literal (hostname drops the brackets); names have no ':'
        return ""
    return host.lower().rstrip(".")


class ExtractorRegistry:
    """Registry that maps file extensions and URL patterns to extractors.

    Gracefully degrades: if a dependency is missing, logs a warning and skips
    the extractor (unavailable, not an error).
    """

    def __init__(self) -> None:
        self._by_extension: dict[str, BaseExtractor] = {}
        self._by_url_pattern: dict[str, BaseExtractor] = {}
        self._registered: list[BaseExtractor] = []

    def register(self, extractor: BaseExtractor) -> bool:
        """Register an extractor instance. Returns False if dependencies are missing."""
        ok, msg = extractor.check_dependencies()
        if not ok:
            logger.warning(
                "Skipping %s: %s", extractor.__class__.__name__, msg
            )
            return False

        for ext in extractor.supported_extensions:
            self._by_extension[ext.lower()] = extractor

        for pattern in extractor.supported_url_patterns:
            self._by_url_pattern[pattern.lower()] = extractor

        self._registered.append(extractor)
        logger.debug("Registered %s", extractor.__class__.__name__)
        return True

    def get_for_file(self, path: str) -> BaseExtractor | None:
        """Find an extractor for the given file path by extension."""
        path_lower = path.lower()
        for ext, extractor in self._by_extension.items():
            if path_lower.endswith(ext):
                return extractor
        return None

    def get_for_url(self, url: str) -> BaseExtractor | None:
        """Find an extractor for the given URL by pattern matching.

        Two kinds of pattern:
        - a bare scheme ('https://', 'http://') is a generic fallback, used only
          when no other pattern matches;
        - any other pattern is a domain, matched against the URL's host (the host
          itself or a subdomain of it), so 'youtu.be' wins over 'https://'
          regardless of registration order, and a page that merely mentions the
          domain in its path or query is not captured.
        """
        url_lower = url.lower()
        host = _url_host(url_lower)
        fallback: BaseExtractor | None = None
        # Longest first: deterministic, most specific domain wins
        for pattern, extractor in sorted(
            self._by_url_pattern.items(), key=lambda item: len(item[0]), reverse=True
        ):
            if pattern.endswith("://"):
                if fallback is None and url_lower.startswith(pattern):
                    fallback = extractor
            elif host == pattern or host.endswith("." + pattern):
                return extractor
        return fallback

    def get(self, source: str) -> BaseExtractor | None:
        """Find an extractor for a file path or URL."""
        if source.lower().startswith(("http://", "https://")):
            return self.get_for_url(source) or self.get_for_file(source)
        return self.get_for_file(source)

    def list_extractors(self) -> list[dict[str, str | set[str]]]:
        """Return info about all registered extractors."""
        result = []
        for ext in self._registered:
            result.append({
                "name": ext.__class__.__name__,
                "extensions": ext.supported_extensions,
                "url_patterns": ext.supported_url_patterns,
            })
        return result

    @property
    def registered_count(self) -> int:
        return len(self._registered)
