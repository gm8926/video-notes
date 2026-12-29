import pytest

from video_notes import common
from video_notes.from_url import parse_srt, pick_sub
from video_notes.links import time_url


@pytest.mark.parametrize("url, expected", [
    ("https://youtu.be/abc", "https://youtu.be/abc?t=60"),
    ("https://youtu.be/abc?t=5", "https://youtu.be/abc?t=60"),
    ("https://www.youtube.com/watch?t=5s&v=abc", "https://www.youtube.com/watch?v=abc&t=60"),
    ("https://www.bilibili.com/video/BV1x?p=3&spm_id_from=1", "https://www.bilibili.com/video/BV1x?p=3&t=60"),
    ("https://notyoutube.com/watch?v=abc", ""),
    ("", ""),
    (None, ""),
])
def test_time_url(url, expected):
    assert time_url(url, 60.9) == expected


def test_parse_srt_strips_tags_and_rolling_repeats():
    srt = """1
00:00:01,000 --> 00:00:02,500
<i>Hello</i> there

2
00:00:02,500 --> 00:00:03,000
Hello there

3
01:00:00,000 --> 01:00:01,000
Bye
"""
    assert parse_srt(srt) == [
        {"start": 1.0, "end": 2.5, "text": "Hello there"},
        {"start": 3600.0, "end": 3601.0, "text": "Bye"},
    ]


def test_pick_sub_prefers_manual_then_original_auto():
    info = {"subtitles": {"danmaku": [], "en": [], "zh-TW": []}, "automatic_captions": {"en-orig": []}}
    assert pick_sub(info, None) == ("zh-TW", False)
    assert pick_sub(info, "en") == ("en", False)
    assert pick_sub({"subtitles": {"danmaku": []}, "automatic_captions": {"fr": [], "en-orig": []}}, None) == ("en-orig", True)
    # A machine-translated track is never used.
    assert pick_sub({"automatic_captions": {"fr": []}}, None) == (None, False)


def test_clean_segments_drops_noise():
    def seg(text, **kw):
        return {"start": 0, "end": 1, "text": text, **kw}

    segs = [seg("你好"), seg("你好"), seg(" "), seg("謝謝觀看"), seg("嗯", no_speech_prob=0.9, avg_logprob=-2), seg("再見")]
    assert [s["text"] for s in common.clean_segments(segs)] == ["你好", "再見"]


def test_join_and_merge():
    assert common.join_text(["今天天氣很好", "我們出門吧"]) == "今天天氣很好，我們出門吧。"
    assert common.join_text(["hello", "world."]) == "hello world."
    assert common.join_text(["that is all"]) == "that is all."
    assert common.join_text(["One.", "Two."]) == "One. Two."
    segs = [{"start": i * 10, "end": i * 10 + 10, "text": f"第{i}句"} for i in range(4)]
    assert [b[0] for b in common.merge_blocks(segs, 30)] == [0, 30]


def test_safe_name():
    assert common.safe_name('a/b:c?"d"') == "a b c d"
    assert common.safe_name("///") == "untitled"
