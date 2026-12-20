"""--dry-run and --list-extractors must write nothing and create no directory.

Regression guard: run() used to build OutputWriter (whose constructor creates the
output directory) before the dry-run branch, so `uniextract --dry-run -i <x>`
left an empty `output/` folder in the current directory.
"""

from __future__ import annotations

import io

import pytest

from universal_extractor import cli


@pytest.fixture
def empty_cwd(tmp_path, monkeypatch):
    """An empty current directory, with inputs kept outside it."""
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    for k in ("UNIEXTRACT_OUTPUT_DIR", "UNIEXTRACT_OUTPUT_FORMAT"):
        monkeypatch.delenv(k, raising=False)
    inputs = tmp_path / "inputs"
    inputs.mkdir()
    (inputs / "sample.txt").write_text("hello")
    return work, inputs


def _run(argv):
    args = cli.build_parser().parse_args(argv)
    return cli.run(args)


@pytest.mark.parametrize("kind", ["file", "directory", "url"])
@pytest.mark.parametrize("with_output", [False, True])
def test_dry_run_creates_nothing(empty_cwd, kind, with_output, capsys):
    work, inputs = empty_cwd
    source = {
        "file": str(inputs / "sample.txt"),
        "directory": str(inputs),
        "url": "https://en.wikipedia.org/wiki/Tea",
    }[kind]
    argv = ["--dry-run", "-i", source]
    out_dir = work / "out"
    if with_output:
        argv += ["-o", str(out_dir)]

    assert _run(argv) == 0

    assert list(work.iterdir()) == []  # no output/ and no -o directory
    assert sorted(p.name for p in inputs.iterdir()) == ["sample.txt"]
    assert "->" in capsys.readouterr().out  # the preview was printed


def test_interactive_dry_run_creates_nothing(empty_cwd, monkeypatch, capsys):
    work, _inputs = empty_cwd

    class _TTY(io.StringIO):
        def isatty(self):
            return True

    monkeypatch.setattr(cli.sys, "stdin", _TTY())
    answers = iter(["https://en.wikipedia.org/wiki/Tea", "chosen_out"])
    monkeypatch.setattr("builtins.input", lambda *_a: next(answers))

    assert _run(["--dry-run"]) == 0
    assert list(work.iterdir()) == []
    assert "WebPageExtractor" in capsys.readouterr().out


def test_list_extractors_creates_nothing(empty_cwd, capsys):
    work, _inputs = empty_cwd
    cli.list_extractors()
    assert list(work.iterdir()) == []
    assert "PlainTextExtractor" in capsys.readouterr().out


def test_real_run_still_writes_output(empty_cwd):
    """The reordering must not change real runs: default output/ is created."""
    work, inputs = empty_cwd
    assert _run(["-i", str(inputs / "sample.txt")]) == 0
    assert [p.name for p in (work / "output").iterdir()] == ["sample.md"]


def test_stdin_writer_built_before_stdin_is_read(empty_cwd, monkeypatch):
    """A bad output path must fail before stdin is read to EOF (as on main)."""
    work, _inputs = empty_cwd
    events = []

    class RecordingWriter:
        def __init__(self, *a, **k):
            events.append("writer")
            raise NotADirectoryError("output path is a regular file")

    def fake_handle_stdin():
        events.append("stdin")
        raise AssertionError("stdin must not be read")

    monkeypatch.setattr(cli, "OutputWriter", RecordingWriter)
    monkeypatch.setattr(cli, "_handle_stdin", fake_handle_stdin)

    not_a_dir = work / "file.txt"
    not_a_dir.write_text("x")
    with pytest.raises(NotADirectoryError):
        _run(["-i", "-", "-o", str(not_a_dir)])
    assert events == ["writer"]
