import subprocess

import numpy as np
import pytest

from video_notes import cli, live


def test_best_cut_lands_in_the_quiet_part():
    buf = np.ones(live.SR * 6, dtype=np.float32)
    buf[live.SR * 4: live.SR * 4 + live.SR // 2] = 0
    assert live.SR * 4 <= live.best_cut(buf) <= live.SR * 4.5


def test_stop_needs_a_running_session(tmp_path):
    with pytest.raises(SystemExit):
        cli.main(["stop", str(tmp_path)])
    (tmp_path / "live.pid").write_text("1")
    cli.main(["stop", str(tmp_path)])
    assert (tmp_path / "STOP").exists()


def test_helper_is_compiled_once(tmp_path, monkeypatch):
    calls = []

    def fake_run(cmd, **_):
        calls.append(cmd)
        open(cmd[-1], "w").close()
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(live, "CACHE", tmp_path)
    monkeypatch.setattr(live.sys, "platform", "darwin")
    monkeypatch.setattr(live.shutil, "which", lambda _: "/usr/bin/swiftc")
    monkeypatch.setattr(live.subprocess, "run", fake_run)
    assert live.wincap() == live.wincap()
    assert len(calls) == 1
