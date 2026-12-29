"""Command line entry point: video-notes url | windows | live | stop | docx."""
import argparse

from . import __version__


def build_parser():
    ap = argparse.ArgumentParser(prog="video-notes", description="把影片變成逐字稿與 Word 筆記 / Turn videos into transcripts and Word notes")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    u = sub.add_parser("url", help="影片網址 → 逐字稿 / video link → transcript")
    u.add_argument("url")
    u.add_argument("--lang", default=None, help="zh / en / ja … (default: auto)")
    u.add_argument("--whisper", action="store_true", help="ignore subtitles, always use Whisper")
    u.add_argument("--cookies", default=None, metavar="BROWSER", help="let yt-dlp read login cookies from this browser")
    u.add_argument("--block", type=float, default=30.0, help="seconds per paragraph (default: 30)")

    sub.add_parser("windows", help="列出可擷取的視窗 / list windows you can capture")

    s = sub.add_parser("live", help="（實驗功能）邊播邊轉錄 / (experimental) transcribe an app's audio while it plays")
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--window", type=int, help="window ID from `video-notes windows`")
    g.add_argument("--app", help="part of an app name or window title")
    s.add_argument("--title")
    s.add_argument("--lang", default=None)
    s.add_argument("--chunk", type=float, default=15.0, help="seconds of audio per transcription")
    s.add_argument("--every", type=float, default=180.0, help="seconds between HIGHLIGHT_DUE events")

    st = sub.add_parser("stop", help="停止即時轉錄 / stop a live session")
    st.add_argument("out_dir")

    d = sub.add_parser("docx", help="notes.json + transcript.md → Word")
    d.add_argument("out_dir")
    return ap


def main(argv=None):
    a = build_parser().parse_args(argv)
    # Imported late so --help and each command only need their own dependencies.
    if a.cmd == "url":
        from .from_url import run
        run(a)
    elif a.cmd == "docx":
        from .docx_report import render
        print(render(a.out_dir))
    else:
        from . import live
        {"windows": live.print_windows, "live": live.start, "stop": live.stop}[a.cmd](a)
