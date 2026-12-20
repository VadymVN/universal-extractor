"""Extractor registration."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..config import Config
    from ..core.registry import ExtractorRegistry

logger = logging.getLogger(__name__)


def register_all(registry: ExtractorRegistry, config: Config | None = None) -> None:
    """Register all available extractors with the registry."""
    from .docx import DocxExtractor
    from .pdf import PDFExtractor
    from .plaintext import PlainTextExtractor

    for extractor_cls in [PlainTextExtractor, PDFExtractor, DocxExtractor]:
        registry.register(extractor_cls())

    # Optional extractors — import errors are expected
    try:
        from .webpage import WebPageExtractor
        registry.register(WebPageExtractor())
    except ImportError:
        logger.debug("WebPageExtractor unavailable (missing trafilatura)")

    try:
        from .youtube import YouTubeExtractor
        if config is not None:
            registry.register(YouTubeExtractor(
                languages=config.youtube_languages,
                enable_whisper=config.enable_whisper,
                whisper_model=config.whisper_model,
                whisper_language=config.whisper_language,
                cookies_from_browser=config.cookies_from_browser,
                proxy_url=config.proxy_url,
            ))
        else:
            registry.register(YouTubeExtractor())
    except ImportError:
        logger.debug("YouTubeExtractor unavailable (missing dependencies)")

    try:
        from .pptx import PptxExtractor
        registry.register(PptxExtractor())
    except ImportError:
        logger.debug("PptxExtractor unavailable (missing python-pptx)")

    try:
        from .xlsx import XlsxExtractor
        registry.register(XlsxExtractor())
    except ImportError:
        logger.debug("XlsxExtractor unavailable (missing openpyxl)")

    try:
        from .video import VideoExtractor
        if config is not None:
            registry.register(VideoExtractor(
                model_name=config.whisper_model,
                language=config.whisper_language,
            ))
        else:
            registry.register(VideoExtractor())
    except ImportError:
        logger.debug("VideoExtractor unavailable (missing faster-whisper)")
