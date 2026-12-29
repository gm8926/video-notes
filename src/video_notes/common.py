"""Shared helpers for video-notes: output folders, Whisper transcription, transcript formatting."""
import datetime as _dt
import os
import re
from pathlib import Path

MODEL = os.environ.get("VIDEO_NOTES_MODEL", "mlx-community/whisper-large-v3-turbo")
NOTES_ROOT = Path(os.environ.get("VIDEO_NOTES_DIR", Path.home() / "Documents" / "影片筆記"))

# Prompts nudge Whisper toward punctuation and the right script (traditional vs simplified).
PROMPTS = {
    "zh": "以下是繁體中文的影片內容，請加上標點符號。",
    "yue": "以下是粵語的影片內容。",
    "ja": "以下は動画の内容です。",
}

# Phrases Whisper tends to hallucinate on silence / music.
HALLUCINATIONS = re.compile(
    r"(請不吝點贊|点赞|訂閱|订阅|轉發|打賞|字幕由|字幕提供|Amara\.org|謝謝觀看|谢谢观看|感謝觀看|"
    r"Thank you for watching|Thanks for watching|優優獨播劇場|YoYo Television|明鏡與點點|"
    r"中文字幕志願者|請關注|ご視聴ありがとうございました)",
    re.IGNORECASE,
)


def safe_name(s: str, limit: int = 60) -> str:
    s = re.sub(r'[\\/:*?"<>|\n\r\t]+', " ", s).strip()
    return (s[:limit].strip() or "untitled")


def make_out_dir(title: str) -> Path:
    stamp = _dt.datetime.now().strftime("%Y-%m-%d_%H%M")
    d = NOTES_ROOT / f"{stamp}_{safe_name(title)}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def ts(sec: float) -> str:
    sec = int(max(0, sec))
    return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def clean_segments(segments):
    """Drop likely hallucinations; segments are dicts with start, end, text."""
    out = []
    last = None
    for s in segments:
        t = s["text"].strip()
        if not t:
            continue
        if HALLUCINATIONS.search(t) and len(t) < 40:
            continue
        if s.get("no_speech_prob", 0) > 0.6 and s.get("avg_logprob", 0) < -1.0:
            continue
        if t == last:  # repetition loop
            continue
        last = t
        out.append({"start": s["start"], "end": s["end"], "text": t})
    return out


def merge_blocks(segments, block_sec: float = 30.0):
    """Merge short segments into ~block_sec paragraphs: [(start, text)]."""
    blocks, cur, cur_start = [], [], None
    for s in segments:
        if cur_start is None:
            cur_start = s["start"]
        cur.append(s["text"])
        if s["end"] - cur_start >= block_sec:
            blocks.append((cur_start, join_text(cur)))
            cur, cur_start = [], None
    if cur:
        blocks.append((cur_start, join_text(cur)))
    return blocks


PUNCT = "，。！？；：、,.!?;:…」』）)"


def join_text(parts):
    """Join subtitle phrases; insert '，' between phrases that lack punctuation, end with '。' or '.'."""
    out = ""
    for p in parts:
        p = p.strip()
        if not p:
            continue
        if out and out[-1] not in PUNCT:
            latin = re.match(r"[A-Za-z0-9]", p[:1]) and re.match(r"[A-Za-z0-9]", out[-1:])
            cjk = re.search(r"[一-鿿]", out[-20:] + p[:20])
            out += "，" if cjk else (" " if latin else ", ")
        elif out and out[-1] in ",.!?;:)" and re.match(r"[A-Za-z0-9]", p):
            out += " "
        out += p
    if out and out[-1] not in PUNCT:
        out += "。" if re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", out[-20:]) else "."
    return out


def whisper(audio, lang=None, prompt=None, offset=0.0):
    """Transcribe a file path or float32 numpy array (16 kHz). Returns cleaned segments."""
    import mlx_whisper

    kw = {"path_or_hf_repo": MODEL, "condition_on_previous_text": False, "verbose": None}
    if lang:
        kw["language"] = lang
    p = prompt or PROMPTS.get(lang or "", None)
    if p:
        kw["initial_prompt"] = p
    r = mlx_whisper.transcribe(audio, **kw)
    segs = [
        {
            "start": s["start"] + offset,
            "end": s["end"] + offset,
            "text": s["text"],
            "no_speech_prob": s.get("no_speech_prob", 0),
            "avg_logprob": s.get("avg_logprob", 0),
        }
        for s in r.get("segments", [])
    ]
    return clean_segments(segs), r.get("language")


def write_header(path: Path, title: str, source: str, url: str = "", extra: str = ""):
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"# {title}\n\n")
        if url:
            f.write(f"- 網址：{url}\n")
        f.write(f"- 文字來源：{source}\n")
        f.write(f"- 產生時間：{_dt.datetime.now():%Y-%m-%d %H:%M}\n")
        if extra:
            f.write(extra.rstrip() + "\n")
        f.write("\n---\n\n")
