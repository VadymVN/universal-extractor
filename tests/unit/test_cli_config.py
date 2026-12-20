"""The CLI must hand its resolved Config to the extractor registry.

Regression guard for the bug where ``run()`` called ``register_all(registry)``
without the config, so ``--whisper-model`` / ``--language`` /
``UNIEXTRACT_WHISPER_MODEL`` were parsed and then silently dropped: every
local video transcription ran on the VideoExtractor default ("small").
Observed live on 2026-07-10 (Kosenko batch) and 2026-09-19 (Lapin 1.5).
"""

from __future__ import annotations

import pytest

from universal_extractor import cli
from universal_extractor.extractors import register_all as real_register_all

pytest.importorskip("faster_whisper")


def _run_dry(monkeypatch, tmp_path, argv, env=None):
    """Run the CLI in --dry-run mode and capture the (registry, config) pair
    that run() passes to register_all."""
    for k in ("UNIEXTRACT_WHISPER_MODEL", "UNIEXTRACT_WHISPER_LANGUAGE"):
        monkeypatch.delenv(k, raising=False)
    for k, v in (env or {}).items():
        monkeypatch.setenv(k, v)

    captured = {}

    def spy(registry, config=None):
        captured["registry"] = registry
        captured["config"] = config
        real_register_all(registry, config)

    monkeypatch.setattr(cli, "register_all", spy)

    sample = tmp_path / "sample.txt"
    sample.write_text("hello")
    args = cli.build_parser().parse_args(["-i", str(sample), "--dry-run", *argv])
    assert cli.run(args) == 0
    return captured


def test_cli_flags_reach_video_extractor(monkeypatch, tmp_path):
    cap = _run_dry(monkeypatch, tmp_path, ["--whisper-model", "medium", "--language", "ru"])

    assert cap["config"] is not None, "run() must pass its Config to register_all"
    assert cap["config"].whisper_model == "medium"
    assert cap["config"].whisper_language == "ru"

    video = cap["registry"].get("lecture.mp4")
    assert video is not None
    assert video.model_name == "medium"
    assert video.language == "ru"


def test_env_model_reaches_video_extractor(monkeypatch, tmp_path):
    cap = _run_dry(monkeypatch, tmp_path, [], env={"UNIEXTRACT_WHISPER_MODEL": "large"})

    assert cap["config"].whisper_model == "large"
    assert cap["registry"].get("lecture.mp4").model_name == "large"


def test_cli_flag_beats_env(monkeypatch, tmp_path):
    cap = _run_dry(
        monkeypatch, tmp_path, ["--whisper-model", "medium"],
        env={"UNIEXTRACT_WHISPER_MODEL": "large"},
    )

    assert cap["registry"].get("lecture.mp4").model_name == "medium"


def test_cli_flags_reach_youtube_extractor(monkeypatch, tmp_path):
    cap = _run_dry(
        monkeypatch, tmp_path,
        ["--whisper-model", "medium", "--no-whisper", "--language", "de"],
        env={"UNIEXTRACT_YOUTUBE_LANGUAGES": "de,uk"},
    )

    yt = cap["registry"].get("https://www.youtube.com/watch?v=jNQXAC9IVRw")
    assert yt is not None
    assert type(yt).__name__ == "YouTubeExtractor"
    assert yt.whisper_model == "medium"
    assert yt.enable_whisper is False
    assert yt.whisper_language == "de"
    assert yt.languages == ["de", "uk"]
