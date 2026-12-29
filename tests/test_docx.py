import json
import shutil
from pathlib import Path

from docx import Document

from video_notes.docx_report import render

DEMO = Path(__file__).parent.parent / "examples" / "demo"


def copy_demo(tmp_path, **changes):
    out = tmp_path / "demo"
    shutil.copytree(DEMO, out, ignore=shutil.ignore_patterns("*.docx"))
    notes = json.loads((out / "notes.json").read_text(encoding="utf-8")) | changes
    (out / "notes.json").write_text(json.dumps(notes, ensure_ascii=False), encoding="utf-8")
    return out


def test_demo_renders_with_traditional_transcript(tmp_path):
    path = render(copy_demo(tmp_path))
    assert path.name == "冷泡茶怎麼泡.docx"
    doc = Document(path)
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "一句話看懂" in text and "附錄：完整文字版" in text
    assert "準備茶葉" in text and "准备" not in text
    assert "**" not in text and "==" not in text
    assert len(doc.tables[0].rows) == 4


def test_links_and_fixes(tmp_path):
    path = render(copy_demo(tmp_path, url="https://youtu.be/abc?t=5", fixes=[["冷開水", "冷水"]]))
    doc = Document(path)
    targets = {r.target_ref for r in doc.part.rels.values() if r.is_external}
    assert "https://youtu.be/abc?t=80" in targets
    assert "冷開水" not in "\n".join(p.text for p in doc.paragraphs)


def test_optional_parts_can_be_missing(tmp_path):
    out = copy_demo(tmp_path)
    (out / "notes.json").write_text(json.dumps({"title": "T", "one_line": "x", "key_points": [{"point": "p"}]}), encoding="utf-8")
    assert render(out).exists()
