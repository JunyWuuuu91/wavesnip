# WaveSnip

**English** · [简体中文](README.zh-CN.md)

**A local waveform editor for cutting audio as you listen.**

Press `I` and `O` during playback to mark a section, press `Delete` to cut it, then preview the transition. WaveSnip keeps the timeline anchored to the original recording, so a note at `12:30` still takes you to the same moment even after you cut the first minute. Export the result as a WAV or MP3 copy without leaving your browser.

[Download ZIP](https://github.com/JunyWuuuu91/wavesnip/archive/refs/heads/main.zip) · [Quick start](#quick-start) · [Installation](#installation) · [Keyboard shortcuts](#keyboard-shortcuts) · [Troubleshooting](#troubleshooting) · [For AI assistants](#for-ai-assistants)

![WaveSnip editing a synthetic recording, with a blue selection, a red cut, and controls for previewing the join](docs/editor.png)

## Quick start

[Download and extract the ZIP](https://github.com/JunyWuuuu91/wavesnip/archive/refs/heads/main.zip) or clone the repository.

```sh
git clone https://github.com/JunyWuuuu91/wavesnip.git
cd wavesnip
```

**For WAV export, double-click `index.html`** and drag an audio file onto the page. Your browser handles decoding, including MP3 input when supported. To save drafts on disk or export MP3, start the local server.

| How to run | Requirements | Export | Draft storage |
| --- | --- | --- | --- |
| Open `index.html` | A modern browser with Web Audio support | WAV | Browser local storage |
| Run `studio.py` | Browser and Python 3.9+ | WAV | `.local/` in the project directory |
| Run `studio.py` with MP3 support | Browser, Python 3.9+, and FFmpeg with `libmp3lame` | WAV, MP3 | `.local/` in the project directory |

All scripts and styles are embedded in the page. There is no build step. The [local server](studio.py) uses the Python standard library and calls the system `ffmpeg` executable for MP3 export. You can run WaveSnip without Node.js, pip packages, or `ffprobe`.

## Installation

If Python and FFmpeg are already installed, [check your setup and start the editor](#check-your-setup-and-start-the-editor). Run the commands below from the project directory.

### macOS

With [Homebrew](https://brew.sh/), install both tools from the [Brewfile](Brewfile).

```sh
brew bundle install --file=Brewfile --no-upgrade
```

If you already have Python 3.9 or later, `brew install ffmpeg` is enough. Double-click [WaveSnip.command](WaveSnip.command) to launch the editor. If the launcher won't open after extraction, run `zsh WaveSnip.command` in Terminal.

### Debian and Ubuntu

```sh
sudo apt update
sudo apt install python3 ffmpeg
```

### Windows

Install [Python 3.9 or later](https://www.python.org/downloads/windows/) and choose a Windows build from the [FFmpeg download page](https://ffmpeg.org/download.html). Add the `bin` directory containing `ffmpeg.exe` to `PATH`, then open a new terminal. In the commands below, replace `python3` with `py -3` or `python`, whichever runs your installed version.

### Check your setup and start the editor

```sh
python3 studio.py --check
```

This checks the Python version and FFmpeg's list of encoders without starting the server. Exit code `0` means WaveSnip found `libmp3lame`. If FFmpeg or that encoder is missing, the check returns `1`. You can still run the server for WAV export and disk-based drafts.

```sh
python3 studio.py --open
```

Omit `--open` to print the editor URL without opening a browser. Use the full URL and keep the terminal open. Press `Ctrl+C` to stop the server. It also stops after two hours without a request. Each launch generates a new URL.

## Editing and exporting

The editor currently uses Simplified Chinese. The labels in parentheses match the controls on screen.

1. **Open audio** (`打开音频`). Click the waveform to seek, or enter `01:23.450` or `83.45` in the original time field (`原音定位`). You can open multiple recordings. Files with identical contents share a draft.
2. **Select a section.** Press `I` to mark the start and `O` to mark the end during playback, or drag across the waveform. Drag the blue handles or edit the time fields, then preview the selection (`试听选区`).
3. **Cut the selection** (`删除选区`). The interval turns red. Repeat to cut more sections. Overlapping cuts merge automatically. Adjust the boundaries (`调整`) or restore an individual cut (`恢复`) at any time.
4. **Review the edit.** Enable Skip cuts (`跳过已删`) to hear the result. Preview each join (`试听接缝`) to check the transition. Turn off Skip cuts to hear the original.
5. **Export a copy** (`导出副本`). Choose a format and filename, then download the copy (`下载副本`). WaveSnip joins the retained audio at the original speed, regardless of playback speed or preview settings.

**Only red intervals are removed from the export.** A blue selection alone leaves the audio intact. Try cutting `00:01.000` to `00:02.000` from a four-second clip. The export duration (`导出时长`) should change to `00:03.000`.

### Keyboard shortcuts

| Key | Action |
| --- | --- |
| `Space` | Play or pause |
| `I` / `O` | Mark the start or end of a selection |
| `Delete` / `Backspace` | Cut the selection |
| `Esc` | Clear the selection |
| `←` / `→` | Seek backward or forward by 0.1 seconds. Hold `Shift` to seek by 5 seconds |
| `+` / `-` | Zoom in or out |
| `⌘ Z` / `Ctrl Z` | Undo. Hold `Shift` to redo |

## Files, drafts, and privacy

- **WaveSnip leaves the source file untouched.** Your browser decodes mono or stereo audio in memory and downloads a separate copy. Supported input formats depend on the browser.
- **Drafts** store edits, selection boundaries, and position. WaveSnip identifies recordings by their SHA-256 hash and keeps audio and original filenames out of drafts. Once you see `已保存到本机` (saved locally), reopen the same recording in the same mode to resume. Browser and disk drafts are stored separately.
- **Audio stays on your computer.** The server listens on a random port bound to `127.0.0.1`. For MP3 export, the browser sends the retained PCM samples to the local server. FFmpeg encodes them locally, and the server removes temporary files after processing. Editing and export work offline.

| Output | Encoding | Maximum retained PCM data |
| --- | --- | --- |
| WAV | 48 kHz, 16-bit PCM | 1 GiB |
| MP3 | 48 kHz, 128 kbps mono or 192 kbps stereo | 192 MiB |

These limits apply to the uncompressed audio you keep. The browser first decodes the entire input file, so split long recordings if memory is limited. Use WAV to check cut positions precisely.

## Troubleshooting

### Why is MP3 disabled even though FFmpeg is installed?

Open the full URL printed by `studio.py`. Opening `index.html` directly only enables WAV export. Run `python3 studio.py --check` to verify that `ffmpeg` is on `PATH` and includes `libmp3lame`. After installing or switching FFmpeg builds, restart the server and open the new URL.

### Why is my draft missing?

Reopen the same source file in the same mode. For browser drafts, check whether you changed browsers, used a private window, or disabled local storage. For disk drafts, check that `.local/` still exists in the original project directory and is writable.

### What if another window updated my draft?

If you see `其他窗口已更新草稿`, export your current edit and confirm the download completed. Check that edits in other windows are saved, then close any duplicate windows. Refresh the page and select the source file again to load the last successfully saved draft.

## Development and testing

Run the test suite from the project root. It uses temporary directories, a loopback port, and generated audio samples.

```sh
python3 -B -m unittest discover -s tests -v
```

The [tests](tests/test_studio.py) cover dependency detection, draft validation, conflicting writes, request origin checks, and MP3 encoding. If the encoder is unavailable, `test_mp3` is marked as `skipped`.

When reporting a problem, include your launch method, operating system, browser version, and steps to reproduce it. Use synthetic audio to protect private recordings.

<a name="给-ai-助手"></a>

## For AI assistants

### Helping a user run WaveSnip

1. Choose the [launch mode](#quick-start) that fits the request. Open `index.html` for WAV alone. For disk drafts or MP3 export, run `python3 studio.py --check` and address only the missing dependencies needed for the requested features.
2. When a local server is needed, run `python3 studio.py` and read the full URL from UTF-8 standard output. The port and path change on each launch. Load synthetic audio and confirm the requested format is available in the export dialog.
3. Process only recordings the user explicitly selects. Preserve the original files. Keep audio, drafts, personal paths, and local session URLs out of external services, commits, and issue reports.

### Maintaining the code

- In the [editor](index.html), keep timestamps relative to the original audio. Store the blue selection separately from cuts. Preview settings affect playback only. Store draft positions as integer sample frames at 48 kHz.
- In the [local server](studio.py), preserve loopback binding, origin checks, and draft revision checks. The encoder endpoint accepts only retained PCM samples. It must never accept file paths or arbitrary FFmpeg arguments.
- Run the [test suite](#development-and-testing) and report what passed, what was skipped, and what remains unverified. After changing edit or export logic, repeat the [four-second example](#editing-and-exporting), reload the page, reopen the source, and verify draft restoration and the duration of the exported file. A successful `--check` only confirms encoder discovery.
