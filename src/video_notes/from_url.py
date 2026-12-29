"""URL mode: B站 / YouTube link → transcript.md (+ meta.json) in a new notes folder.

Prefers the video's own subtitles; falls back to local Whisper on the audio.
Prints OUT_DIR=<folder> on the last line.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from . import common

PREF = ["zh-Hant", "zh-TW", "zh-HK", "zh-Hans", "zh-CN", "zh", "ai-zh", "en", "en-US", "ja"]


def ytdlp(args, cookies=None):
    cmd = ["yt-dlp", "--no-warnings", "--no-playlist"]
    if cookies:
        cmd += ["--cookies-from-browser", cookies]
    return subprocess.run(cmd + args, check=False, capture_output=True, text=True)


def pick_sub(info, lang):
    manual = {k: v for k, v in (info.get("subtitles") or {}).items() if k not in ("danmaku", "live_chat")}
    auto = info.get("automatic_captions") or {}
    order = ([lang] if lang else []) + PREF
    for k in order:
        for key in manual:
            if key == k or key.startswith(k + "-"):
                return key, False
    if manual:
        return next(iter(manual)), False
    # Auto captions: only trust the original-language track, not machine translations.
    orig = [k for k in auto if k.endswith("-orig")]
    if orig:
        return orig[0], True
    vlang = info.get("language")
    if vlang and vlang in auto:
        return vlang, True
    return None, False


def parse_srt(text):
    segs = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = block.strip().splitlines()
        tl = next((x for x in lines if "-->" in x), None)
        if not tl:
            continue
        a, b = [x.strip() for x in tl.split("-->")]

        def sec(t):
            t = t.replace(",", ".").split()[0]
            h, m, s = t.split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)

        body = " ".join(lines[lines.index(tl) + 1:]).strip()
        body = re.sub(r"<[^>]+>", "", body)
        if body:
            segs.append({"start": sec(a), "end": sec(b), "text": body})
    # auto captions repeat rolling lines; drop exact repeats
    out, seen = [], None
    for s in segs:
        if s["text"] != seen:
            out.append(s)
        seen = s["text"]
    return out


def run(a):
    if not shutil.which("yt-dlp"):
        sys.exit("ERROR: yt-dlp not found. Install it with: brew install yt-dlp")
    r = ytdlp(["-J", a.url], a.cookies)
    if r.returncode != 0:
        sys.exit(f"ERROR: yt-dlp could not read the link:\n{r.stderr.strip()[-800:]}")
    info = json.loads(r.stdout)
    title = info.get("title") or "untitled"
    url = info.get("webpage_url") or a.url
    out = common.make_out_dir(title)

    meta = {
        "title": title,
        "url": url,
        "uploader": info.get("uploader") or info.get("channel"),
        "duration": info.get("duration"),
        "upload_date": info.get("upload_date"),
        "extractor": info.get("extractor_key"),
        "description": (info.get("description") or "")[:3000],
        "chapters": [{"start": c.get("start_time"), "title": c.get("title")} for c in (info.get("chapters") or [])],
    }

    segs, source = None, None
    with tempfile.TemporaryDirectory() as tmp:
        if not a.whisper:
            key, is_auto = pick_sub(info, a.lang)
            if key:
                flag = "--write-auto-subs" if is_auto else "--write-subs"
                ytdlp(["--skip-download", flag, "--sub-langs", key, "--convert-subs", "srt",
                       "-o", f"{tmp}/sub.%(ext)s", url], a.cookies)
                files = list(Path(tmp).glob("sub*.srt"))
                if files:
                    segs = parse_srt(files[0].read_text(encoding="utf-8", errors="ignore"))
                    source = f"影片{'自動' if is_auto else ''}字幕（{key}）"
        if not segs:
            print("No usable subtitles → downloading audio for Whisper…", file=sys.stderr, flush=True)
            r = ytdlp(["-f", "bestaudio/best", "-x", "--audio-format", "m4a",
                       "-o", f"{tmp}/audio.%(ext)s", url], a.cookies)
            aud = next(Path(tmp).glob("audio.*"), None)
            if not aud:
                sys.exit(f"ERROR: audio download failed:\n{r.stderr.strip()[-800:]}")
            if not shutil.which("ffmpeg"):
                sys.exit("ERROR: ffmpeg not found. Install it with: brew install ffmpeg")
            wav = Path(tmp) / "a.wav"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(aud), "-ac", "1", "-ar", "16000", str(wav)], check=True)
            print("Transcribing with Whisper (large-v3-turbo)…", file=sys.stderr, flush=True)
            segs, det = common.whisper(str(wav), lang=a.lang)
            source = f"本機 Whisper 轉錄（語言：{a.lang or det}）"

    if not segs:
        sys.exit("ERROR: no speech was found in this video.")
    blocks = common.merge_blocks(segs, a.block)
    tpath = out / "transcript.md"
    extra = f"- 作者：{meta['uploader']}\n- 長度：{common.ts(meta['duration'] or 0)}"
    common.write_header(tpath, title, source, url, extra)
    with open(tpath, "a", encoding="utf-8") as f:
        f.writelines(f"[{common.ts(st)}] {text}\n\n" for st, text in blocks)
    meta["source"] = source
    meta["blocks"] = len(blocks)
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{source}；{len(blocks)} 段")
    print(f"OUT_DIR={out}")

