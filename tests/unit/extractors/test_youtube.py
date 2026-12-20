"""Tests for YouTubeExtractor."""

import sys
from unittest.mock import MagicMock, patch

import pytest

from universal_extractor.core.base import ExtractionError, ExtractionResult
from universal_extractor.extractors.youtube import (
    CircuitBreaker,
    RateLimitError,
    YouTubeExtractor,
    _is_rate_limit,
)


class TestCircuitBreaker:
    def test_starts_closed(self):
        cb = CircuitBreaker(threshold=3)
        assert not cb.is_open

    def test_opens_after_threshold(self):
        cb = CircuitBreaker(threshold=2)
        cb.record_failure()
        assert not cb.is_open
        cb.record_failure()
        assert cb.is_open

    def test_resets_on_success(self):
        cb = CircuitBreaker(threshold=2)
        cb.record_failure()
        cb.record_success()
        cb.record_failure()
        assert not cb.is_open


class TestYouTubeExtractor:
    def setup_method(self):
        self.ext = YouTubeExtractor(languages=["en"])

    def test_can_handle(self):
        assert self.ext.can_handle("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        assert self.ext.can_handle("https://youtu.be/dQw4w9WgXcQ")
        assert not self.ext.can_handle("https://example.com")
        assert not self.ext.can_handle("video.mp4")

    def test_extract_video_id(self):
        url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        assert self.ext._extract_video_id(url) == "dQw4w9WgXcQ"
        assert self.ext._extract_video_id("https://youtu.be/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
        assert self.ext._extract_video_id("https://youtube.com/embed/dQw4w9WgXcQ") == "dQw4w9WgXcQ"

    def test_extract_video_id_invalid(self):
        with pytest.raises(ExtractionError, match="Cannot extract video ID"):
            self.ext._extract_video_id("https://example.com")

    def test_tier1_success(self):
        """Test tier 1 with mocked youtube-transcript-api v1.x."""
        mock_transcript = MagicMock()
        mock_transcript.fetch.return_value = [{"text": "Hello world"}]

        mock_transcript_list = MagicMock()
        mock_transcript_list.find_manually_created_transcript.return_value = mock_transcript

        mock_api_instance = MagicMock()
        mock_api_instance.list.return_value = mock_transcript_list

        mock_api = MagicMock()
        mock_api.YouTubeTranscriptApi.return_value = mock_api_instance

        with patch.dict(sys.modules, {"youtube_transcript_api": mock_api}):
            result = self.ext._tier1_transcript_api("dQw4w9WgXcQ")

        assert result == "Hello world"

    def test_all_tiers_fail(self):
        """All tiers fail → ExtractionError."""
        # Ensure no real packages are used
        mock_yt_api = MagicMock()
        mock_yt_api.YouTubeTranscriptApi.list_transcripts.side_effect = Exception("no subs")

        mock_yt_dlp = MagicMock()

        with patch.dict(sys.modules, {
            "youtube_transcript_api": mock_yt_api,
            "yt_dlp": mock_yt_dlp,
        }):
            # Disable whisper for this test
            ext = YouTubeExtractor(languages=["en"], enable_whisper=False)
            # Mock _get_video_title to avoid yt_dlp call issues
            ext._get_video_title = lambda url: "Test Video"
            # Mock tier2 to also fail
            ext._tier2_ytdlp_subs = lambda url: None

            with pytest.raises(ExtractionError, match="All extraction tiers failed"):
                ext.extract("https://www.youtube.com/watch?v=dQw4w9WgXcQ")

    def test_is_playlist(self):
        assert YouTubeExtractor.is_playlist(
            "https://www.youtube.com/playlist?list=PLxxxxxxx"
        )
        assert not YouTubeExtractor.is_playlist(
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        )
        assert not YouTubeExtractor.is_playlist(
            "https://www.youtube.com/watch?v=abc&list=PLxxx"
        )

    def test_get_playlist_info(self):
        """Test playlist info extraction with mocked yt-dlp."""
        mock_ydl_instance = MagicMock()
        mock_ydl_instance.__enter__ = MagicMock(return_value=mock_ydl_instance)
        mock_ydl_instance.__exit__ = MagicMock(return_value=False)
        mock_ydl_instance.extract_info.return_value = {
            "title": "My Playlist",
            "entries": [
                {"url": "abc123", "title": "Video A"},
                {"url": "def456", "title": "Video B"},
            ],
        }

        mock_yt_dlp = MagicMock()
        mock_yt_dlp.YoutubeDL.return_value = mock_ydl_instance

        with patch.dict(sys.modules, {"yt_dlp": mock_yt_dlp}):
            ext = YouTubeExtractor(languages=["en"])
            title, videos = ext.get_playlist_info(
                "https://www.youtube.com/playlist?list=PLxxx"
            )

        assert title == "My Playlist"
        assert len(videos) == 2
        assert "abc123" in videos[0][0]
        assert videos[0][1] == "Video A"

    def test_get_playlist_info_empty(self):
        """Empty playlist raises ExtractionError."""
        mock_ydl_instance = MagicMock()
        mock_ydl_instance.__enter__ = MagicMock(return_value=mock_ydl_instance)
        mock_ydl_instance.__exit__ = MagicMock(return_value=False)
        mock_ydl_instance.extract_info.return_value = {
            "title": "Empty",
            "entries": [],
        }

        mock_yt_dlp = MagicMock()
        mock_yt_dlp.YoutubeDL.return_value = mock_ydl_instance

        with patch.dict(sys.modules, {"yt_dlp": mock_yt_dlp}):
            ext = YouTubeExtractor(languages=["en"])
            with pytest.raises(ExtractionError, match="No accessible videos"):
                ext.get_playlist_info(
                    "https://www.youtube.com/playlist?list=PLxxx"
                )

    def test_extract_playlist(self):
        """Test extract_playlist iterates over videos."""
        ext = YouTubeExtractor(languages=["en"])

        mock_result = ExtractionResult(
            text="transcript",
            source="https://www.youtube.com/watch?v=abc",
            source_type="youtube",
            extractor_name="YouTubeExtractor",
        )

        with patch.object(ext, "get_playlist_info") as mock_info, \
             patch.object(ext, "extract") as mock_extract:
            mock_info.return_value = ("Test Playlist", [
                ("https://www.youtube.com/watch?v=abc", "Vid A"),
                ("https://www.youtube.com/watch?v=def", "Vid B"),
            ])
            mock_extract.return_value = mock_result

            title, results = ext.extract_playlist(
                "https://www.youtube.com/playlist?list=PLxxx"
            )

        assert title == "Test Playlist"
        assert len(results) == 2
        assert mock_extract.call_count == 2

    def test_extract_playlist_partial_failure(self):
        """Playlist extraction continues when individual videos fail."""
        ext = YouTubeExtractor(languages=["en"])

        ok_result = ExtractionResult(
            text="ok", source="url1", source_type="youtube",
            extractor_name="YouTubeExtractor",
        )

        with patch.object(ext, "get_playlist_info") as mock_info, \
             patch.object(ext, "extract") as mock_extract:
            mock_info.return_value = ("PL", [("url1", "T1"), ("url2", "T2")])
            mock_extract.side_effect = [ok_result, Exception("fail")]

            title, results = ext.extract_playlist("https://youtube.com/playlist?list=X")

        assert len(results) == 2
        assert results[0].text == "ok"
        assert results[1].error == "fail"


class TestIsRateLimit:
    """Helper detects YouTube IP/rate blocks across naming conventions."""

    def test_detects_named_exceptions(self):
        # Class names mirror upstream youtube-transcript-api (no -Error suffix);
        # _is_rate_limit matches by name, so the test names must match too.
        class IpBlocked(Exception):  # noqa: N818
            pass

        class RequestBlocked(Exception):  # noqa: N818
            pass

        class TooManyRequests(Exception):  # noqa: N818
            pass

        assert _is_rate_limit(IpBlocked("x"))
        assert _is_rate_limit(RequestBlocked("x"))
        assert _is_rate_limit(TooManyRequests("x"))

    def test_detects_http_429_in_message(self):
        assert _is_rate_limit(Exception("HTTP Error 429: Too Many Requests"))
        assert _is_rate_limit(Exception("server returned: too many requests"))

    def test_ignores_unrelated_errors(self):
        assert not _is_rate_limit(ValueError("missing field"))
        assert not _is_rate_limit(Exception("not found"))


class TestRateLimitPropagation:
    """Tier 1 IpBlocked must raise RateLimitError (don't fall through to Tier 2)."""

    def test_tier1_ipblocked_raises_rate_limit_error(self):
        # Mirrors upstream library's exception class name.
        class IpBlocked(Exception):  # noqa: N818
            pass

        # transcript_list.list() raises IpBlocked at the OUTER level
        mock_api_instance = MagicMock()
        mock_api_instance.list.side_effect = IpBlocked("blocked")

        mock_api_module = MagicMock()
        mock_api_module.YouTubeTranscriptApi.return_value = mock_api_instance

        ext = YouTubeExtractor(languages=["en"])
        ext._last_tier_errors = {}  # extract() initializes this; init manually for unit test
        with patch.dict(sys.modules, {"youtube_transcript_api": mock_api_module}):
            with pytest.raises(RateLimitError, match="Tier 1"):
                ext._tier1_transcript_api("dQw4w9WgXcQ")

        assert "IpBlocked" in ext._last_tier_errors[1]

    def test_extract_propagates_rate_limit_skipping_later_tiers(self):
        """When Tier 1 rate-limits, Tier 2 and 3 must NOT be tried."""
        ext = YouTubeExtractor(languages=["en"], enable_whisper=False)
        ext._get_video_title = lambda url: "T"

        with patch.object(ext, "_tier1_transcript_api") as t1, \
             patch.object(ext, "_tier2_ytdlp_subs") as t2, \
             patch.object(ext, "_tier3_whisper") as t3:
            t1.side_effect = RateLimitError("Tier 1 IpBlocked", source="vid")

            with pytest.raises(RateLimitError):
                ext.extract("https://www.youtube.com/watch?v=dQw4w9WgXcQ")

            t1.assert_called_once()
            t2.assert_not_called()
            t3.assert_not_called()


class TestErrorSurfacing:
    """Final ExtractionError includes real per-tier reasons (not just generic)."""

    def test_all_tiers_fail_error_includes_per_tier_reasons(self):
        ext = YouTubeExtractor(languages=["en"], enable_whisper=False)
        ext._get_video_title = lambda url: "T"

        # side_effects on patched methods receive the original args — accept *a.
        def t1(*_a, **_k):
            ext._last_tier_errors[1] = "no usable transcript found"
            return None

        def t2(*_a, **_k):
            ext._last_tier_errors[2] = "NotFoundError: video has no subs"
            return None

        with patch.object(ext, "_tier1_transcript_api", side_effect=t1), \
             patch.object(ext, "_tier2_ytdlp_subs", side_effect=t2), \
             patch.object(ext, "_tier3_whisper", return_value=None):
            with pytest.raises(ExtractionError) as excinfo:
                ext.extract("https://www.youtube.com/watch?v=dQw4w9WgXcQ")

        msg = str(excinfo.value)
        assert "T1=" in msg
        assert "no usable transcript" in msg
        assert "T2=" in msg
        assert "NotFoundError" in msg


class TestExtractPlaylistRateLimit:
    """extract_playlist must stop on RateLimitError, returning partial results."""

    def test_breaks_on_rate_limit_with_partial_results(self):
        ext = YouTubeExtractor(languages=["en"])
        ok = ExtractionResult(
            text="ok", source="url1", source_type="youtube",
            extractor_name="YouTubeExtractor",
        )

        with patch.object(ext, "get_playlist_info") as mock_info, \
             patch.object(ext, "extract") as mock_extract, \
             patch("universal_extractor.extractors.youtube.time.sleep"):
            mock_info.return_value = (
                "PL",
                [("url1", "T1"), ("url2", "T2"), ("url3", "T3")],
            )
            mock_extract.side_effect = [
                ok,
                RateLimitError("Tier 1 IpBlocked", source="url2"),
            ]

            title, results = ext.extract_playlist("https://youtube.com/playlist?list=X")

        # url3 must NOT have been attempted — only 2 calls to extract()
        assert mock_extract.call_count == 2
        # Results contain url1 (ok) + url2 (rate-limited error result)
        assert len(results) == 2
        assert results[0].text == "ok"
        assert "RateLimitError" in results[1].error


class TestTier3FasterWhisper:
    """Tier 3 downloads the raw audio stream (no ffmpeg) and transcribes it with
    faster-whisper through the shared VideoExtractor model loader."""

    URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"

    def _make_ext(self, **kwargs):
        ext = YouTubeExtractor(languages=["en"], **kwargs)
        ext._has_impersonation = False  # keep opts free of real yt_dlp imports
        ext._last_tier_errors = {}  # extract() initializes this; init manually
        return ext

    @staticmethod
    def _fake_yt_dlp(
        captured: list, ext: str | None = "webm", raise_exc: Exception | None = None
    ):
        """yt_dlp stand-in whose download writes audio.<ext> into the outtmpl dir
        (or raises `raise_exc`)."""

        class FakeYDL:
            def __init__(self, opts):
                self.opts = opts
                captured.append(opts)

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def download(self, urls):
                if raise_exc is not None:
                    raise raise_exc
                if ext is not None:
                    path = self.opts["outtmpl"].replace("%(ext)s", ext)
                    with open(path, "wb") as f:
                        f.write(b"fake audio")

        module = MagicMock()
        module.YoutubeDL = FakeYDL
        return module

    @staticmethod
    def _model_returning(*texts):
        segments = []
        for t in texts:
            seg = MagicMock()
            seg.text = t
            segments.append(seg)
        model = MagicMock()
        model.transcribe.return_value = (iter(segments), MagicMock(language="en"))
        return model

    def test_success_uses_faster_whisper_without_ffmpeg(self):
        ext = self._make_ext(whisper_model="small")
        captured: list = []
        model = self._model_returning(" All right, so here we are", " in front of the elephants.")

        with patch.dict(sys.modules, {
            "faster_whisper": MagicMock(),
            "yt_dlp": self._fake_yt_dlp(captured),
        }), patch(
            "universal_extractor.extractors.youtube._load_model", return_value=model
        ) as load:
            text = ext._tier3_whisper(self.URL)

        assert text == "All right, so here we are in front of the elephants."
        load.assert_called_once_with("small")
        # Raw best audio stream, no ffmpeg postprocessor
        opts = captured[0]
        assert opts["format"] == "bestaudio/best"
        assert "postprocessors" not in opts
        assert opts["outtmpl"].endswith("audio.%(ext)s")
        # The downloaded file is handed to faster-whisper as is
        audio_arg = model.transcribe.call_args.args[0]
        assert audio_arg.endswith("audio.webm")
        assert 3 not in ext._last_tier_errors

    def test_disabled_skips_tier(self):
        ext = self._make_ext(enable_whisper=False)
        with patch("universal_extractor.extractors.youtube._load_model") as load:
            assert ext._tier3_whisper(self.URL) is None
        load.assert_not_called()
        assert ext._last_tier_errors[3] == "whisper disabled"

    def test_faster_whisper_missing_records_import_error(self):
        ext = self._make_ext()
        # None in sys.modules makes `import faster_whisper` raise ImportError
        with patch.dict(sys.modules, {"faster_whisper": None, "yt_dlp": MagicMock()}):
            assert ext._tier3_whisper(self.URL) is None
        assert ext._last_tier_errors[3].startswith("import failed")
        assert "faster_whisper" in ext._last_tier_errors[3]

    def test_model_load_failure_is_recorded(self):
        ext = self._make_ext()
        with patch.dict(sys.modules, {
            "faster_whisper": MagicMock(),
            "yt_dlp": self._fake_yt_dlp([]),
        }), patch(
            "universal_extractor.extractors.youtube._load_model",
            side_effect=RuntimeError("model not found"),
        ):
            assert ext._tier3_whisper(self.URL) is None
        assert ext._last_tier_errors[3] == "RuntimeError: model not found"

    def test_no_audio_file_is_recorded(self):
        ext = self._make_ext()
        with patch.dict(sys.modules, {
            "faster_whisper": MagicMock(),
            "yt_dlp": self._fake_yt_dlp([], ext=None),
        }), patch("universal_extractor.extractors.youtube._load_model") as load:
            assert ext._tier3_whisper(self.URL) is None
        load.assert_not_called()
        assert ext._last_tier_errors[3] == "audio download produced no file"

    def test_empty_transcript_is_recorded(self):
        ext = self._make_ext()
        with patch.dict(sys.modules, {
            "faster_whisper": MagicMock(),
            "yt_dlp": self._fake_yt_dlp([]),
        }), patch(
            "universal_extractor.extractors.youtube._load_model",
            return_value=self._model_returning("   "),
        ):
            assert ext._tier3_whisper(self.URL) is None
        assert ext._last_tier_errors[3] == "whisper returned empty text"

    def test_model_load_429_is_not_a_youtube_block(self):
        """A Hugging Face 429 while loading the model must not abort as RateLimitError."""
        ext = self._make_ext()
        with patch.dict(sys.modules, {
            "faster_whisper": MagicMock(),
            "yt_dlp": self._fake_yt_dlp([]),
        }), patch(
            "universal_extractor.extractors.youtube._load_model",
            side_effect=RuntimeError("HTTP Error 429 Too Many Requests for url: "
                                     "https://huggingface.co/api/models/x"),
        ):
            assert ext._tier3_whisper(self.URL) is None
        assert ext._last_tier_errors[3].startswith("RuntimeError: HTTP Error 429")

    def test_transcription_error_while_iterating_segments_is_recorded(self):
        ext = self._make_ext()

        def failing_segments():
            raise RuntimeError("429 Too Many Requests")
            yield  # pragma: no cover — makes this a generator

        model = MagicMock()
        model.transcribe.return_value = (failing_segments(), MagicMock())
        with patch.dict(sys.modules, {
            "faster_whisper": MagicMock(),
            "yt_dlp": self._fake_yt_dlp([]),
        }), patch(
            "universal_extractor.extractors.youtube._load_model", return_value=model
        ):
            assert ext._tier3_whisper(self.URL) is None
        assert ext._last_tier_errors[3] == "RuntimeError: 429 Too Many Requests"

    def test_download_rate_limit_still_raises(self):
        ext = self._make_ext()

        class DownloadError(Exception):
            pass

        with patch.dict(sys.modules, {
            "faster_whisper": MagicMock(),
            "yt_dlp": self._fake_yt_dlp(
                [], raise_exc=DownloadError("ERROR: HTTP Error 429: Too Many Requests")
            ),
        }), patch("universal_extractor.extractors.youtube._load_model") as load:
            with pytest.raises(RateLimitError, match="Tier 3"):
                ext._tier3_whisper(self.URL)
        load.assert_not_called()
        assert ext._last_tier_errors[3] == "DownloadError (HTTP 429)"

    def test_download_other_error_is_recorded(self):
        ext = self._make_ext()
        with patch.dict(sys.modules, {
            "faster_whisper": MagicMock(),
            "yt_dlp": self._fake_yt_dlp([], raise_exc=ValueError("format not available")),
        }):
            assert ext._tier3_whisper(self.URL) is None
        assert ext._last_tier_errors[3] == "ValueError: format not available"

    def test_broken_native_dependency_import_is_recorded(self):
        """An installed but broken native lib raises OSError at import."""
        import builtins

        real_import = builtins.__import__

        def fake_import(name, *args, **kwargs):
            if name == "faster_whisper":
                raise OSError("dlopen(libctranslate2.dylib): image not found")
            return real_import(name, *args, **kwargs)

        ext = self._make_ext()
        with patch.dict(sys.modules, {"yt_dlp": MagicMock()}), \
             patch("builtins.__import__", side_effect=fake_import):
            assert ext._tier3_whisper(self.URL) is None
        assert ext._last_tier_errors[3].startswith("import failed: OSError")
        assert "libctranslate2" in ext._last_tier_errors[3]

    def test_language_hint_reaches_transcribe(self):
        ext = self._make_ext(whisper_language="de")
        model = self._model_returning(" Hallo")
        with patch.dict(sys.modules, {
            "faster_whisper": MagicMock(),
            "yt_dlp": self._fake_yt_dlp([]),
        }), patch(
            "universal_extractor.extractors.youtube._load_model", return_value=model
        ):
            assert ext._tier3_whisper(self.URL) == "Hallo"
        assert model.transcribe.call_args.kwargs["language"] == "de"


class TestYouTubeExtractorFromConfig:
    """The registered (single-video) YouTube extractor is built from the Config."""

    URL = "https://www.youtube.com/watch?v=jNQXAC9IVRw"

    @staticmethod
    def _registry(config=None):
        from universal_extractor.core.registry import ExtractorRegistry
        from universal_extractor.extractors import register_all

        registry = ExtractorRegistry()
        register_all(registry, config)
        return registry

    def test_config_reaches_registered_extractor(self):
        from universal_extractor.config import Config

        config = Config(
            whisper_model="medium",
            whisper_language="de",
            enable_whisper=False,
            youtube_languages=["de", "uk"],
            cookies_from_browser="firefox",
            proxy_url="http://user:pass@proxy-host:8080",
        )
        yt = self._registry(config).get(self.URL)

        assert isinstance(yt, YouTubeExtractor)
        assert yt.whisper_model == "medium"
        assert yt.whisper_language == "de"
        assert yt.enable_whisper is False
        assert yt.languages == ["de", "uk"]
        assert yt.cookies_from_browser == "firefox"
        assert yt.proxy_url == "http://user:pass@proxy-host:8080"

    def test_no_config_keeps_defaults(self, monkeypatch):
        from universal_extractor.config import Config

        monkeypatch.delenv("UNIEXTRACT_PROXY_URL", raising=False)
        yt = self._registry().get(self.URL)

        assert isinstance(yt, YouTubeExtractor)
        assert yt.whisper_model == Config().whisper_model == "small"
        assert yt.whisper_language is None
        assert yt.enable_whisper is True
        assert yt.languages == ["en", "ru"]
        assert yt.cookies_from_browser is None
        assert yt.proxy_url is None

    def test_router_playlist_uses_registered_extractor(self):
        from universal_extractor.config import Config
        from universal_extractor.core.router import InputRouter

        registry = self._registry(Config(whisper_model="medium", enable_whisper=False))
        router = InputRouter(registry)
        playlist = "https://www.youtube.com/playlist?list=PLxxxxxxx"
        registered = registry.get(playlist)

        with patch.object(registered, "extract_playlist", return_value=("PL", [])) as ep:
            assert router.extract_playlist(playlist) == ("PL", [])
        ep.assert_called_once_with(playlist, skip_urls=None)


class TestVideoIdFromUrlForms:
    @pytest.mark.parametrize("url", [
        "https://youtu.be/jNQXAC9IVRw",
        "https://youtu.be/jNQXAC9IVRw?si=abcDEF123",
        "http://youtu.be/jNQXAC9IVRw",
        "https://www.youtube.com/watch?v=jNQXAC9IVRw",
        "https://m.youtube.com/watch?v=jNQXAC9IVRw",
        "https://music.youtube.com/watch?v=jNQXAC9IVRw",
    ])
    def test_video_id_parsed(self, url):
        assert YouTubeExtractor()._extract_video_id(url) == "jNQXAC9IVRw"


class TestRouterPlaylistLookup:
    """router.is_playlist uses the same registry lookup as extraction."""

    def test_only_youtube_routed_urls_are_playlists(self):
        from universal_extractor.core.registry import ExtractorRegistry
        from universal_extractor.core.router import InputRouter
        from universal_extractor.extractors import register_all

        registry = ExtractorRegistry()
        register_all(registry)
        router = InputRouter(registry)
        assert router.is_playlist("https://www.youtube.com/playlist?list=PLxxxxxxx")
        assert router.is_playlist("https://youtube.com/playlist?list=PLxxxxxxx")
        assert not router.is_playlist("https://example.com/playlist?list=PLxxxxxxx")
        assert not router.is_playlist("https://www.youtube.com/watch?v=jNQXAC9IVRw")


class TestShortLinkVideoId:
    """youtu.be: the id is the first path segment, case kept, query ignored."""

    @pytest.mark.parametrize("url", [
        "https://youtu.be:443/jNQXAC9IVRw?v=dQw4w9WgXcQ",
        "HTTPS://YOUTU.BE/jNQXAC9IVRw",
        "https://youtu.be:443/jNQXAC9IVRw",
        "https://youtu.be/jNQXAC9IVRw?si=abc",
        "https://youtu.be./jNQXAC9IVRw",
    ])
    def test_path_id(self, url):
        assert YouTubeExtractor()._extract_video_id(url) == "jNQXAC9IVRw"

    def test_short_link_without_id_raises(self):
        with pytest.raises(ExtractionError, match="Cannot extract video ID"):
            YouTubeExtractor()._extract_video_id("https://youtu.be/?v=dQw4w9WgXcQ")

    def test_uppercase_and_port_forms_route_and_parse(self):
        from universal_extractor.core.registry import ExtractorRegistry
        from universal_extractor.core.router import InputRouter
        from universal_extractor.extractors import register_all

        registry = ExtractorRegistry()
        register_all(registry)
        router = InputRouter(registry)
        for url in ("HTTPS://YOUTU.BE/jNQXAC9IVRw", "https://youtu.be:443/jNQXAC9IVRw"):
            ext = router.resolve_extractor(url)
            assert isinstance(ext, YouTubeExtractor), url
            assert ext._extract_video_id(url) == "jNQXAC9IVRw", url

    def test_trailing_dot_playlist_is_playlist(self):
        from universal_extractor.core.registry import ExtractorRegistry
        from universal_extractor.core.router import InputRouter
        from universal_extractor.extractors import register_all

        registry = ExtractorRegistry()
        register_all(registry)
        router = InputRouter(registry)
        assert isinstance(
            registry.get("https://www.youtube.com./watch?v=jNQXAC9IVRw"), YouTubeExtractor
        )
        assert router.is_playlist("https://music.youtube.com./playlist?list=PLxxxxxxx")


class TestShortsAndLiveVideoId:
    """/shorts/<id> and /live/<id> on YouTube hosts: id from the path segment."""

    @pytest.mark.parametrize("url", [
        "https://youtube.com/shorts/jNQXAC9IVRw",
        "https://www.youtube.com/shorts/jNQXAC9IVRw",
        "https://m.youtube.com/shorts/jNQXAC9IVRw",
        "https://youtube.com/shorts/jNQXAC9IVRw?feature=share",
        "https://www.youtube.com/shorts/jNQXAC9IVRw?si=AbC123",
        "https://www.youtube.com./shorts/jNQXAC9IVRw",
        "https://youtube.com/live/jNQXAC9IVRw",
        "https://www.youtube.com/live/jNQXAC9IVRw?si=abc",
        "https://m.youtube.com/live/jNQXAC9IVRw",
    ])
    def test_path_id(self, url):
        assert YouTubeExtractor()._extract_video_id(url) == "jNQXAC9IVRw"

    @pytest.mark.parametrize("url", [
        "https://www.youtube.com/shorts/",
        "https://www.youtube.com/shorts/tooShort",
        "https://www.youtube.com/live/",
    ])
    def test_missing_or_bad_id_raises(self, url):
        with pytest.raises(ExtractionError, match="Cannot extract video ID"):
            YouTubeExtractor()._extract_video_id(url)

    def test_live_embed_still_parsed_by_old_patterns(self):
        """Compatibility with main: a non-id segment after /live/ falls through."""
        url = "https://www.youtube.com/live/embed/jNQXAC9IVRw"
        assert YouTubeExtractor()._extract_video_id(url) == "jNQXAC9IVRw"

    def test_shorts_route_to_youtube_extractor(self):
        from universal_extractor.core.registry import ExtractorRegistry
        from universal_extractor.extractors import register_all

        registry = ExtractorRegistry()
        register_all(registry)
        for url in ("https://www.youtube.com/shorts/jNQXAC9IVRw",
                    "https://m.youtube.com/shorts/jNQXAC9IVRw?feature=share"):
            ext = registry.get(url)
            assert isinstance(ext, YouTubeExtractor), url
            assert ext._extract_video_id(url) == "jNQXAC9IVRw"
