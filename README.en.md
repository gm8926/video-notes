# video-notes

Turn videos into transcripts and a formatted Word document. Speech recognition runs locally on your Mac.

[繁體中文](README.md)

- **From a link:** uses the video's own subtitles when there are any, otherwise transcribes with Whisper.
- **While it plays (experimental):** pick a window and transcribe that app's audio live.
- **Word output:** key points and timeline first, full transcript after, with timestamps that link back to the video. Transcript text is converted to Traditional Chinese (Taiwan), and the document's headings are in Chinese.

## Requirements

- A Mac with Apple silicon (Whisper runs on MLX)
- [uv](https://docs.astral.sh/uv/), `yt-dlp`, `ffmpeg`
- For live mode only: Xcode command line tools (`xcode-select --install`)

## Install

```bash
brew install uv yt-dlp ffmpeg
```

Then:

```bash
git clone https://github.com/gm8926/video-notes.git
```

```bash
cd video-notes
```

```bash
uv tool install .
```

The speech model (`mlx-community/whisper-large-v3-turbo`) is downloaded the first time Whisper is used.

## Use

```bash
video-notes url "https://www.youtube.com/watch?v=…" --lang en
```

**Live mode is experimental.** Its transcription has only been tested with synthetic speech. Capturing a real app's audio has not been tested end to end and may not work. Reports are welcome.

```bash
video-notes windows
```

```bash
video-notes live --window 1234
```

Stop a live session with `Ctrl-C` or `video-notes stop <folder>`. Results go to `~/Documents/影片筆記/`; set `VIDEO_NOTES_DIR` to change that.

The tool makes the transcript and the layout. **You, or an AI assistant, write the key points** in `notes.json` ([example](examples/demo/notes.json)), then:

```bash
video-notes docx <folder>
```

A [Claude Code skill](skill/video-notes) that does the whole flow is included.

## Good to know

- macOS captures audio per app, so choosing a browser window records all of its tabs. Allow your terminal under System Settings → Privacy & Security → Screen & System Audio Recording.
- Bilibili links have only been tested for timestamp formatting, not with a real download.
- Speech recognition makes mistakes. Check names and numbers against the video.
- Short lines containing phrases Whisper tends to invent during silence ("Thanks for watching") are dropped.
- Only process videos you have the right to use, and follow the site's terms. Get consent before recording calls or meetings.

Written with AI assistance (Claude). [MIT](LICENSE) licensed.
