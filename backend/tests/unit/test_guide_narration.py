import hashlib
import json
from unittest.mock import Mock

import pytest

from tools import generate_guide_narration as tool


def read(subject):
    return json.loads((tool.RESOURCES / f"guide_narration/vi.{subject}.json").read_bytes())


@pytest.mark.parametrize("subject", tool.SUBJECTS)
def test_draft_matches_recipe(subject):
    assert len(set(tool.SUBJECTS)) == 15
    doc = read(subject)
    assert doc["subject_id"] == subject
    assert tool.Review.model_validate(doc["review"]).status == "DRAFT"
    raw = (tool.RESOURCES / f"drawing_recipes/vi.{subject}.simple.json").read_bytes()
    assert doc["recipe_sha256"] == hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()
    tool.validate(doc)
    for step in doc["steps"]:
        text = step["text_vi"]
        assert text.endswith(".") and text.count(".") == 1


def test_review_gate_and_manifest(monkeypatch):
    doc = read("cat")
    synth = Mock()
    assert tool.generate_path(synth) == {}
    assert tool.generate(doc, synth) == {}
    synth.synthesize_many.assert_not_called()
    doc["review"].update(status="APPROVED", author="writer", reviewer="reader",
                         reviewed_at="2026-12-13T00:00:00Z", approved_sha256=tool.text_digest(doc))
    texts = [step["text_vi"] for step in doc["steps"]]
    synth.synthesize_many.return_value = [text.encode() for text in texts]
    clips = tool.generate(doc, synth, lambda data: data)
    synth.synthesize_many.assert_called_once_with(texts)
    first = f"cat.{doc['recipe_sha256'][:12]}.01"
    assert list(clips)[0] == first
    assert len(clips) == len(texts)
    digest = hashlib.sha256(clips[first]).hexdigest()
    with pytest.raises(ValueError, match="clip approval"):
        tool.publish(clips, {first: "0" * 64})
    # Exercise publishing without creating audio or touching the app.
    output = Mock()
    monkeypatch.setattr(tool, "MOBILE", output)
    output.__truediv__ = Mock(return_value=output)
    tool.publish(clips, {first: digest})
    output.write_bytes.assert_called_once_with(clips[first])
    source = output.write_text.call_args.args[0]
    assert f"/{first}.m4a" in source and digest in source
    assert source.count("require(") == 1
    doc["steps"][0]["text_vi"] = "Đã sửa."
    with pytest.raises(ValueError, match="approval"):
        tool.generate(doc, synth)
    synth.synthesize_many.assert_called_once()
