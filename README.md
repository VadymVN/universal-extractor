# Universal Extractor

**Turn any file or link into plain text.** Give it a PDF, a Word document, a presentation,
a spreadsheet, an audio or video recording, a web page or a YouTube link — and get a text
file back.

- Works on your own computer. Your files are not uploaded anywhere.
- **No API keys. No registration. No subscription.** It is free (MIT license).
- One command for everything: `uniextract -i <file or link>`.

> The first half of this page is written for people who do not program.
> Developers: jump to [For developers](#for-developers).

---

## What it can do

| You give it | You get |
|---|---|
| PDF (`.pdf`) | The text of the document, tables included |
| Word (`.docx`) | Text with headings |
| PowerPoint (`.pptx`) | Text of every slide |
| Excel (`.xlsx`) | Every sheet as a table |
| Text files (`.txt`, `.md`, `.csv`, `.json`, `.html` and others) | The text, with the encoding fixed |
| Audio (`.mp3`, `.wav`, `.m4a`, `.flac`, `.ogg`, `.aac`, `.wma`) | A transcript of the speech |
| Video (`.mp4`, `.mov`, `.avi`, `.mkv`, `.webm`, `.flv`, `.wmv`) | A transcript of the speech |
| A web page link | The article text without menus and ads |
| A YouTube video link | The subtitles of the video as text; if there are none, the speech is transcribed |
| A YouTube playlist link | One text file per video, in one folder |
| A folder | All of the above for every file inside |

Speech is recognised on your computer by the Whisper model — in English, Russian, German
and many other languages.

---

## Installation (once, about 10 minutes)

### Step 1. Install Python

Python is the free program that runs the extractor. You need version **3.11 or newer**.

1. Open <https://www.python.org/downloads/> and press the yellow **Download Python** button.
2. Run the downloaded installer.
   - **Windows:** on the first screen tick **"Add python.exe to PATH"**, then press *Install Now*.
   - **Mac:** press *Continue* until it finishes.

### Step 2. Open the terminal

The terminal is a window where you type commands.

- **Mac:** press `Cmd + Space`, type `Terminal`, press Enter.
- **Windows:** press the Start button, type `PowerShell`, press Enter.

### Step 3. Install the extractor

Copy the line for your system, paste it into the terminal and press Enter.
You do not need to download any files by hand — the command downloads everything.

**Mac / Linux**

```bash
python3 -m pip install "universal-extractor[video] @ https://github.com/VadymVN/universal-extractor/archive/refs/heads/main.zip"
```

**Windows**

```powershell
py -m pip install "universal-extractor[video] @ https://github.com/VadymVN/universal-extractor/archive/refs/heads/main.zip"
```

This takes a few minutes and about 400 MB of disk space.

> **Important — do not shorten the command.** `pip install universal-extractor` (without
> the link) installs a **different program by another author** that happens to have the
> same name. Always install with the full link shown above.

*Only documents, no audio/video/YouTube?* Remove `[video]` from the line — the
installation becomes much smaller.

### Step 4. Check that it works

```bash
uniextract --list-extractors
```

You should see a list that starts with `Available extractors:`. Installation is done.

If the terminal answers *"command not found"*, use the long form of the command instead —
it always works:

- Mac / Linux: `python3 -m universal_extractor --list-extractors`
- Windows: `py -m universal_extractor --list-extractors`

(and in every example below write `python3 -m universal_extractor` or
`py -m universal_extractor` in place of `uniextract`).

---

## How to use it

The command is always the same: `uniextract -i` and then a file, a folder or a link.

> **Tip:** you do not have to type the path of a file. Type `uniextract -i ` (with a space
> at the end), then drag the file from Finder / Explorer into the terminal window and
> press Enter.

```bash
# A document
uniextract -i report.pdf

# A recording of a meeting or a lecture
uniextract -i meeting.mp3

# The same, telling it the language (faster and more accurate)
uniextract -i meeting.mp3 --language ru

# A web article
uniextract -i "https://en.wikipedia.org/wiki/Tea"

# A YouTube video
uniextract -i "https://www.youtube.com/watch?v=jNQXAC9IVRw"

# A whole YouTube playlist
uniextract -i "https://www.youtube.com/playlist?list=PLxxxxxxx"

# Every file in a folder
uniextract -i ./my_documents/
```

Put links in quotes, as in the examples.

### Where is the result?

In a folder named `output`, created in the place where you ran the command. The terminal
prints the exact location: `Saved to: output/report.md`.

To choose another place, add `-o` and a folder:

```bash
uniextract -i report.pdf -o ~/Desktop/texts
```

The result is a `.md` file — an ordinary text file that opens in any text editor
(TextEdit, Notepad, Word). For a `.txt` file add `--format txt`.

A folder or a playlist gets its own subfolder: `output/<folder or playlist name>/`.

### Audio and video: what to expect

- The **first** time you transcribe audio or video, the program downloads the speech
  model (roughly 0.5 GB). This happens once.
- Transcription takes time: a long recording can take many minutes. This is normal.
- For better accuracy add `--whisper-model medium` (slower, bigger download). For speed —
  `--whisper-model base`. The default is `small`.

---

## API keys and accounts

**None are needed.** Everything in the table above works without any key, account or
payment.

There is exactly one optional paid thing, and most people never need it:

- **Large YouTube playlists (dozens of videos in a row).** YouTube may temporarily block
  your internet address after many requests. If that happens, the program stops and tells
  you; run the same command again later — it continues from where it stopped. If you
  transcribe big playlists often, a paid "rotating residential proxy" removes the problem
  for good — see [Avoiding YouTube IP blocks](#avoiding-youtube-ip-blocks).

---

## What is tested and what is not

An honest status as of **2026-12-20**, version 0.2.0.

### Tested and working

Checked by hand on a Mac (Apple Silicon, Python 3.11) with a clean installation made by
the commands above:

- PDF with a text layer, Word `.docx`, PowerPoint `.pptx`, Excel `.xlsx`, plain text
- Audio `.mp3` and video `.mp4` (speech to text, no extra programs needed)
- A web page (a Wikipedia article)
- A YouTube video that has subtitles, by a full link and by a short `youtu.be` link
- The path for a YouTube video without subtitles (audio is downloaded and transcribed),
  checked on one short video
- A YouTube playlist (playlist is read, videos are transcribed one by one)
- A whole folder in one command
- Output as `.md`, `.txt` and `.json`; output to the screen (`-o -`); preview (`--dry-run`)

In addition, 150 automated tests pass on Mac; the same tests run on Linux for Python 3.11,
3.12 and 3.13 on every change (see the Actions tab of the repository).

### Not tested yet — may work, no promise

- **Windows.** Nobody has run it on Windows yet. The installation steps above are the
  standard ones, but they are unverified there.
- **Linux in real use** (only the automated tests ran there).
- **Private YouTube playlists** (`--cookies`), not re-checked recently.
- **Other audio/video formats** from the list (`.wav`, `.m4a`, `.mov`, `.mkv`, …) — only
  `.mp3` and `.mp4` were checked by hand.
- **Very long recordings** (several hours) and very large files.
- **Computers with an NVIDIA graphics card** (the faster mode was never tried).
- **Web pages behind a login or a paywall**, and pages that load their text with scripts.
- The interactive mode (running `uniextract` with nothing after it).

### Known limits

- **Scanned PDFs and photos of documents are not read.** The program takes the text that
  is already inside a PDF; it does not recognise text in pictures (no OCR).
- **YouTube Shorts links** (`youtube.com/shorts/…`) are not recognised yet.
- **Old Office formats** `.doc`, `.xls`, `.ppt` are not supported. Open the file in Word /
  Excel / PowerPoint and save it as `.docx` / `.xlsx` / `.pptx` first.

---

## If something goes wrong

| What you see | What to do |
|---|---|
| `command not found: uniextract` | Use `python3 -m universal_extractor` (Mac/Linux) or `py -m universal_extractor` (Windows) instead of `uniextract` |
| `python3: command not found` / `py is not recognized` | Python is not installed, or on Windows the "Add python.exe to PATH" box was not ticked. Run the Python installer again |
| `error: externally-managed-environment` (Linux, Homebrew) | Create a private environment first: `python3 -m venv ~/uniextract-env`, then use `~/uniextract-env/bin/pip` to install and `~/uniextract-env/bin/uniextract` to run |
| `Rate-limited … aborting` on a playlist | YouTube blocked your address for a while. Run the same command later — finished videos are skipped |
| A PDF gives an empty file | It is a scan (pictures of pages). Not supported — see "Known limits" |
| A file in a folder was skipped | Its format is not supported. `uniextract --dry-run -i <folder>` shows what will and will not be processed |

Still stuck? Open an issue: <https://github.com/VadymVN/universal-extractor/issues> and
paste the command you ran and the text the terminal printed.

**To update** to the newest version, run the Step 3 command again with `--upgrade` after
`install`. **To remove:** `python3 -m pip uninstall universal-extractor`.

---

# For developers

A single, extensible tool that replaces per-project extraction scripts with a unified CLI
and Python library.

## Under the hood

- **PDF** via pdfplumber, **DOCX** via python-docx, **PPTX** via python-pptx, **XLSX** via openpyxl
- **Plain text** with automatic encoding detection (UTF-8 → chardet → latin-1)
- **Web pages** via trafilatura
- **YouTube** transcripts with tiered fallback (youtube-transcript-api → yt-dlp subtitles →
  faster-whisper on the downloaded audio stream)
- **Video/Audio** transcription via faster-whisper (CTranslate2; CPU int8, CUDA float16
  when available; decoding via the bundled PyAV, no system `ffmpeg` needed)
- **Pipe support** — read from stdin (`-i -`) and write to stdout (`-o -`)
- YAML-style metadata headers in output files
- Batch processing with progress bars; atomic writes
- Graceful dependency degradation (missing faster-whisper just disables video extraction)

## Install from source

```bash
git clone https://github.com/VadymVN/universal-extractor.git
cd universal-extractor

pip install -e .            # core (PDF, DOCX, PPTX, XLSX, text, web pages)
pip install -e ".[video]"   # + audio/video and YouTube
pip install -e ".[dev]"     # + pytest, ruff, mypy
```

The PyPI name `universal-extractor` belongs to an unrelated project; this package is not
published on PyPI.

## CLI options

| Flag | Description |
|------|-------------|
| `-i, --input` | Input file, directory, or URL. Use `-` for stdin |
| `-o, --output` | Output directory (default: `./output/`). Use `-` for stdout |
| `-f, --format` | Output format: `md` (default), `txt`, `json` |
| `-b, --batch` | Force batch mode for directory input |
| `--whisper-model` | Whisper model: tiny, base, small (default), medium, large |
| `--language` | Language hint for transcription |
| `--no-whisper` | Disable Whisper (skip video/audio) |
| `--cookies [BROWSER]` | Use browser cookies for private playlists (auto-detect or specify: chrome, firefox, safari) |
| `--proxy URL` | Route YouTube transcript requests through a rotating proxy. Overrides `UNIEXTRACT_PROXY_URL` |
| `--dry-run` | Preview what would be processed |
| `--list-extractors` | Show available extractors |
| `-v, --verbose` | Enable debug logging |

```bash
# Pipes
echo "some text" | uniextract -i - -o - -f json
uniextract -i document.pdf -o -

# Private playlist (browser cookies)
uniextract -i "https://youtube.com/playlist?list=PLxxxxxxx" --cookies chrome
```

## Python API

```python
from universal_extractor import extract, extract_batch, extract_playlist, save_result

# Single file
result = extract("document.pdf")
print(result.text)
print(result.char_count)

# Batch (directory)
results = extract_batch("./documents/")
for r in results:
    print(f"{r.source}: {r.char_count} chars")

# YouTube playlist
title, results = extract_playlist("https://youtube.com/playlist?list=PLxxxxxxx")
print(f"Playlist: {title}, {len(results)} videos")

# Save with metadata header (default: markdown)
save_result(result, "output/")
save_result(result, "output/", fmt="txt")
save_result(result, "output/", fmt="json")

# Custom config
from universal_extractor import Config
result = extract("video.mp4", config=Config(whisper_model="medium"))
```

## Output format

Default output is **Markdown** (`.md`); `--format txt` and `--format json` are the
alternatives. Markdown and text files start with a metadata header:

```
---
Source: /path/to/document.pdf
Type: pdf
Extracted: 2026-03-04T10:30:00
Language: en
Characters: 15432
Pages: 12
Author: John Doe
---

[extracted content here]
```

Single file or URL → saved directly to the output directory. Directory →
`output/<dir_name>/…`. Playlist → `output/<Playlist_Title>/<Video_Title>.md`.

**Re-run safety:** playlist extraction skips videos whose output files already exist, so
you can re-run after an interruption without repeating finished work.

## Configuration

Settings come from constructor arguments, environment variables (a `.env` file in the
current directory is loaded automatically), or defaults:

| Env Variable | Default | Description |
|---|---|---|
| `UNIEXTRACT_WHISPER_MODEL` | `small` | Whisper model size |
| `UNIEXTRACT_WHISPER_LANGUAGE` | auto | Language hint |
| `UNIEXTRACT_ENABLE_WHISPER` | `true` | Enable Whisper |
| `UNIEXTRACT_YOUTUBE_LANGUAGES` | `en,ru` | Preferred subtitle languages, comma-separated |
| `UNIEXTRACT_WEB_TIMEOUT` | `30` | Web request timeout (seconds) |
| `UNIEXTRACT_MAX_WORKERS` | `4` | Max parallel workers |
| `UNIEXTRACT_LOG_LEVEL` | `INFO` | Logging level |
| `UNIEXTRACT_OUTPUT_DIR` | `output` | Default output directory |
| `UNIEXTRACT_OUTPUT_FORMAT` | `md` | Output format: `md`, `txt`, `json` |
| `UNIEXTRACT_PROXY_URL` | _(none)_ | Rotating proxy URL for YouTube (e.g. `http://user:pass@host:port`) |

## Avoiding YouTube IP blocks

When transcribing large playlists, YouTube may rate-limit or block your IP
(`IpBlocked` / HTTP 429) after a number of transcript requests. Each video costs two
requests, so a single static IP — VPN, datacenter, **or even a home connection** —
eventually gets flagged. VPN and datacenter IPs are blocked fastest.

The robust fix is a **rotating residential proxy**: every request leaves from a different
residential IP, so no single IP accumulates enough requests to be blocked. This is the
only place in the project where you register with an outside service, and it is optional.

1. Register with any provider of rotating residential proxies (e.g.
   [IPRoyal](https://iproyal.com), [Webshare](https://www.webshare.io)). A small
   pay-as-you-go plan is plenty — transcripts are text, so ~1 GB covers thousands of videos.
2. The provider's dashboard gives you a proxy address of the form
   `http://user:pass@proxy-host:port`. Pass it per run or store it:

   ```bash
   # per run
   uniextract -i "<playlist-url>" --proxy "http://user:pass@proxy-host:port"

   # or persistently via .env (auto-loaded; keep it out of git — it is a password)
   echo 'UNIEXTRACT_PROXY_URL=http://user:pass@proxy-host:port' >> .env
   ```

With a proxy set: only the transcript fetch is proxied (playlist metadata uses the direct
connection); transient per-IP failures are retried on a fresh IP; the delay between
videos drops from 15 s to ~1 s. Without a proxy, behavior is unchanged.

## Development

```bash
pip install -e ".[dev,video]"
make test      # pytest
make lint      # ruff + mypy
make format
```

### Adding a new extractor

1. Create `src/universal_extractor/extractors/myformat.py`
2. Subclass `BaseExtractor`, set `supported_extensions` and `required_packages`
3. Implement `extract(source) -> ExtractionResult`
4. Register in `extractors/__init__.py`

See [CONTRIBUTING.md](CONTRIBUTING.md) for details.

## License

MIT
