"""Tests for ExtractorRegistry."""

from universal_extractor.core.base import BaseExtractor, ExtractionResult
from universal_extractor.core.registry import ExtractorRegistry


class FakeExtractor(BaseExtractor):
    supported_extensions = {".fake"}
    supported_url_patterns = {"fake.com"}
    required_packages: set[str] = set()

    def extract(self, source: str) -> ExtractionResult:
        return ExtractionResult(
            text="fake", source=source, source_type="fake", extractor_name="FakeExtractor"
        )


class MissingDepsExtractor(BaseExtractor):
    supported_extensions = {".nope"}
    required_packages = {"nonexistent_package_xyz"}

    def extract(self, source: str) -> ExtractionResult:
        raise NotImplementedError


class TestExtractorRegistry:
    def test_register_and_lookup_by_extension(self):
        reg = ExtractorRegistry()
        ext = FakeExtractor()
        assert reg.register(ext) is True
        assert reg.get_for_file("document.fake") is ext

    def test_register_and_lookup_by_url(self):
        reg = ExtractorRegistry()
        ext = FakeExtractor()
        reg.register(ext)
        assert reg.get_for_url("https://fake.com/page") is ext

    def test_get_unified(self):
        reg = ExtractorRegistry()
        ext = FakeExtractor()
        reg.register(ext)
        assert reg.get("test.fake") is ext
        assert reg.get("https://fake.com/page") is ext

    def test_missing_extension_returns_none(self):
        reg = ExtractorRegistry()
        assert reg.get_for_file("test.xyz") is None

    def test_missing_deps_skips_registration(self):
        reg = ExtractorRegistry()
        assert reg.register(MissingDepsExtractor()) is False
        assert reg.registered_count == 0

    def test_list_extractors(self):
        reg = ExtractorRegistry()
        reg.register(FakeExtractor())
        info = reg.list_extractors()
        assert len(info) == 1
        assert info[0]["name"] == "FakeExtractor"

    def test_case_insensitive_lookup(self):
        reg = ExtractorRegistry()
        ext = FakeExtractor()
        reg.register(ext)
        assert reg.get_for_file("DOC.FAKE") is ext


class SchemeFallbackExtractor(BaseExtractor):
    supported_url_patterns = {"http://", "https://"}
    required_packages: set[str] = set()

    def extract(self, source: str) -> ExtractionResult:
        raise NotImplementedError


class DomainExtractor(BaseExtractor):
    # Same length as "https://" — the tie that used to depend on registration order
    supported_url_patterns = {"youtu.be", "youtube.com"}
    required_packages: set[str] = set()

    def extract(self, source: str) -> ExtractionResult:
        raise NotImplementedError


YOUTUBE_FORMS = [
    "https://youtu.be/jNQXAC9IVRw",
    "https://youtu.be/jNQXAC9IVRw?si=abcDEF123",
    "http://youtu.be/jNQXAC9IVRw",
    "https://www.youtube.com/watch?v=jNQXAC9IVRw",
    "https://m.youtube.com/watch?v=jNQXAC9IVRw",
    "https://youtube.com/shorts/jNQXAC9IVRw",
    "https://music.youtube.com/watch?v=jNQXAC9IVRw",
    "HTTPS://YOUTU.BE/jNQXAC9IVRw",
]

WEB_FORMS = [
    "https://en.wikipedia.org/wiki/Tea",
    "http://example.com",
    # Mentions the domain only in path / query / as a look-alike host
    "https://example.com/blog/youtu.be-links-explained",
    "https://example.com/redirect?to=https://www.youtube.com/watch?v=jNQXAC9IVRw",
    "https://notyoutube.com/watch?v=jNQXAC9IVRw",
    "https://youtube.com.example.org/page",
]


class TestUrlRoutingIndependentOfOrder:
    """A domain pattern always beats a bare-scheme pattern, whatever the order."""

    @staticmethod
    def _registries():
        web, dom = SchemeFallbackExtractor(), DomainExtractor()
        web_first = ExtractorRegistry()
        web_first.register(web)
        web_first.register(dom)
        dom_first = ExtractorRegistry()
        dom_first.register(dom)
        dom_first.register(web)
        return web, dom, [web_first, dom_first]

    def test_domain_urls_go_to_domain_extractor(self):
        _web, dom, registries = self._registries()
        for reg in registries:
            for url in YOUTUBE_FORMS:
                assert reg.get_for_url(url) is dom, url
                assert reg.get(url) is dom, url

    def test_other_urls_fall_back_to_scheme_extractor(self):
        web, _dom, registries = self._registries()
        for reg in registries:
            for url in WEB_FORMS:
                assert reg.get_for_url(url) is web, url

    def test_no_fallback_registered_returns_none(self):
        reg = ExtractorRegistry()
        reg.register(DomainExtractor())
        assert reg.get_for_url("https://en.wikipedia.org/wiki/Tea") is None


class TestRealExtractorRouting:
    """Same forms with the real WebPageExtractor / YouTubeExtractor, both orders."""

    def test_both_registration_orders(self):
        import pytest

        pytest.importorskip("trafilatura")
        from universal_extractor.extractors.webpage import WebPageExtractor
        from universal_extractor.extractors.youtube import YouTubeExtractor

        for order in ((WebPageExtractor, YouTubeExtractor),
                      (YouTubeExtractor, WebPageExtractor)):
            reg = ExtractorRegistry()
            for cls in order:
                assert reg.register(cls())
            for url in YOUTUBE_FORMS:
                assert isinstance(reg.get(url), YouTubeExtractor), (order, url)
            for url in WEB_FORMS:
                assert isinstance(reg.get(url), WebPageExtractor), (order, url)


class TestUrlHostEdgeCases:
    """Review findings: trailing DNS-root dot, bad IPv6, IP-literal zone ids."""

    @staticmethod
    def _registry():
        web, dom = SchemeFallbackExtractor(), DomainExtractor()
        reg = ExtractorRegistry()
        reg.register(web)
        reg.register(dom)
        return web, dom, reg

    def test_trailing_root_dot_still_matches_domain(self):
        _web, dom, reg = self._registry()
        assert reg.get_for_url("https://www.youtube.com./watch?v=jNQXAC9IVRw") is dom
        assert reg.get_for_url("https://music.youtube.com./playlist?list=PLxxxxxxx") is dom

    def test_invalid_ipv6_url_falls_back_to_scheme(self):
        web, _dom, reg = self._registry()
        assert reg.get_for_url("https://[::1") is web
        assert reg.get("https://[::1") is web

    def test_ip_literal_zone_id_never_matches_domain(self):
        web, _dom, reg = self._registry()
        assert reg.get_for_url("https://[fe80::1%25en0.youtube.com]/watch?v=jNQXAC9IVRw") is web
        assert reg.get_for_url("https://[::1]/watch?v=jNQXAC9IVRw") is web
