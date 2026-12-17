import pytest
from pydantic import ValidationError

from app.schemas.script import ScriptClueIn, ScriptSoloClueIn


def test_multi_clue_image_urls_normalize_and_limit() -> None:
    clue = ScriptClueIn(
        actNo=1,
        clueType="public",
        title="线索",
        content="内容",
        imageUrls=[
            " /uploads/script/clues/a.jpg ",
            "",
            " /uploads/script/clues/a.jpg ",
            "https://example.com/b.png",
        ],
    )
    assert clue.imageUrls == [
        "/uploads/script/clues/a.jpg",
        "https://example.com/b.png",
    ]

    with pytest.raises(ValidationError):
        ScriptClueIn(
            actNo=1,
            clueType="public",
            title="线索",
            content="内容",
            imageUrls=["/1.jpg", "/2.jpg", "/3.jpg", "/4.jpg"],
        )

    with pytest.raises(ValidationError):
        ScriptClueIn(
            actNo=1,
            clueType="public",
            title="线索",
            content="内容",
            imageUrls=["/" + "a" * 500],
        )


def test_solo_clue_image_urls_default_and_limit() -> None:
    default_clue = ScriptSoloClueIn(title="线索", content="内容")
    assert default_clue.imageUrls == []

    clue = ScriptSoloClueIn(
        title="线索",
        content="内容",
        imageUrls=["/uploads/script/clues/1.jpg", "/uploads/script/clues/2.jpg", "/uploads/script/clues/3.jpg"],
    )
    assert len(clue.imageUrls) == 3

    with pytest.raises(ValidationError):
        ScriptSoloClueIn(
            title="线索",
            content="内容",
            imageUrls=["/1.jpg", "/2.jpg", "/3.jpg", "/4.jpg"],
        )
