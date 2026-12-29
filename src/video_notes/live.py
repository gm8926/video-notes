"""Live mode: capture the audio of one window's app, transcribe it in chunks, append to transcript.md.

Every --every seconds of new text, a line "HIGHLIGHT_DUE from=<line> to=<line>" is appended
to OUT_DIR/events.log so another tool can summarise the new part while the video keeps playing.
"""
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np

from . import common

SOURCE = Path(__file__).with_name("wincap.swift")
CACHE = Path.home() / "Library" / "Caches" / "video-notes"
SR = 16000


def wincap():
    """Path of the capture helper, compiled on first use and again whenever its source changes."""
    if sys.platform != "darwin":
        sys.exit("ERROR: live capture only works on macOS.")
    exe = CACHE / f"wincap-{hashlib.sha256(SOURCE.read_bytes()).hexdigest()[:12]}"
    if not exe.exists():
        if not shutil.which("swiftc"):
            sys.exit("ERROR: swiftc not found. Install it with: xcode-select --install")
        CACHE.mkdir(parents=True, exist_ok=True)
        tmp = exe.with_suffix(".tmp")
        r = subprocess.run(["swiftc", "-O", str(SOURCE), "-o", str(tmp)], check=False, capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"ERROR: could not compile the capture helper:\n{r.stderr.strip()[-800:]}")
        tmp.replace(exe)
    return str(exe)


def list_windows():
    r = subprocess.run([wincap(), "list"], check=False, capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr.strip())
    return json.loads(r.stdout)


def find_window(app):
    wins = list_windows()
    # prefer visible windows with a title (the real browser/player window, not helpers)
    wins.sort(key=lambda w: (not w.get("onScreen"), not w["title"]))
    for w in wins:
        if app.lower() in w["app"].lower() or app.lower() in w["title"].lower():
            return w
    sys.exit(f"ERROR: no window matches '{app}'. Windows: " + ", ".join(f"{w['app']}:{w['title'][:30]}" for w in wins))


def best_cut(buf, lookback=4.0, win=0.3):
    """Index of the quietest 0.3 s window in the last `lookback` seconds (cut there to avoid splitting words)."""
    n = len(buf)
    start = max(0, n - int(lookback * SR))
    step, w = int(0.05 * SR), int(win * SR)
    best_i, best_e = n, None
    for i in range(start, n - w, step):
        e = float(np.mean(buf[i:i + w] ** 2))
        if best_e is None or e < best_e:
            best_e, best_i = e, i + w // 2
    return best_i


def start(a):
    if a.window:
        win = next((w for w in list_windows() if w["id"] == a.window), {"id": a.window, "app": "?", "title": ""})
    else:
        win = find_window(a.app)
    title = a.title or win["title"] or win["app"]
    out = common.make_out_dir(title)
    tpath, epath = out / "transcript.md", out / "events.log"
    common.write_header(tpath, title, f"視窗即時擷取（{win['app']}，本機 Whisper）",
                        extra=f"- 視窗：{win['app']} — {win['title']}")
    epath.write_text("")
    (out / "live.pid").write_text(str(os.getpid()))

    def event(msg):
        with open(epath, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
        print(msg, flush=True)

    proc = subprocess.Popen([wincap(), "capture", str(win["id"])], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    chunks, lock, done = [], threading.Lock(), threading.Event()

    def reader():
        while True:
            b = proc.stdout.read(SR)  # 0.5 s of int16
            if not b:
                break
            with lock:
                chunks.append(np.frombuffer(b, dtype=np.int16).astype(np.float32) / 32768.0)
        done.set()

    threading.Thread(target=reader, daemon=True).start()
    stop = {"flag": False}
    signal.signal(signal.SIGTERM, lambda *_: stop.update(flag=True))
    signal.signal(signal.SIGINT, lambda *_: stop.update(flag=True))

    print(f"OUT_DIR={out}", flush=True)
    event(f"STARTED window={win['id']} app={win['app']}")
    buf = np.zeros(0, dtype=np.float32)
    t0 = 0.0  # seconds of audio already consumed
    lines_written = len(tpath.read_text(encoding="utf-8").splitlines())
    block_from, last_due, pending = lines_written + 1, time.time(), False
    while True:
        if (out / "STOP").exists():
            stop["flag"] = True
        with lock:
            if chunks:
                buf = np.concatenate([buf] + chunks)
                chunks.clear()
        final = stop["flag"] or done.is_set()
        if len(buf) >= a.chunk * SR or (final and len(buf) > SR):
            cut = len(buf) if final else best_cut(buf)
            piece, buf = buf[:cut], buf[cut:]
            if float(np.sqrt(np.mean(piece ** 2))) > 0.004:  # skip silence (avoids hallucinations)
                # No previous text as prompt: it caused repeated phrases.
                segs, _ = common.whisper(piece, lang=a.lang, offset=t0)
                text = common.join_text([s["text"] for s in segs])
                if text:
                    with open(tpath, "a", encoding="utf-8") as f:
                        f.write(f"[{common.ts(t0)}] {text}\n\n")
                    lines_written += 2
                    pending = True
            t0 += len(piece) / SR
        if pending and time.time() - last_due >= a.every:
            event(f"HIGHLIGHT_DUE from={block_from} to={lines_written} audio={common.ts(t0)}")
            block_from, last_due, pending = lines_written + 1, time.time(), False
        if final and len(buf) <= SR:
            break
        time.sleep(0.5)

    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
    err = proc.stderr.read().decode(errors="ignore").strip()
    if pending:
        event(f"HIGHLIGHT_DUE from={block_from} to={lines_written} audio={common.ts(t0)}")
    if "ERROR" in err:
        event(f"ERROR {err.splitlines()[-1]}")
    event(f"STOPPED audio={common.ts(t0)} transcript={tpath}")
    (out / "live.pid").unlink(missing_ok=True)
    (out / "STOP").unlink(missing_ok=True)


def print_windows(_args=None):
    for w in sorted(list_windows(), key=lambda w: (not w.get("onScreen"), w["app"])):
        if w["title"]:
            print(f"{w['id']:>6}  {'●' if w.get('onScreen') else '○'} {w['app']:<16} {w['title'][:70]}")


def stop(a):
    out = Path(a.out_dir)
    if not (out / "live.pid").exists():
        sys.exit(f"ERROR: no live session is running in {out}")
    (out / "STOP").touch()
    print("stop requested")
