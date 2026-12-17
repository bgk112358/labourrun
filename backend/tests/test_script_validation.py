import pytest

from app.core.exceptions import AppError
from app.schemas.script import ScriptSaveRequest
from app.services.script_validation import validate_publish_detail, validate_save_payload


def _multi_detail() -> dict:
    return {
        "gameMode": "multi",
        "title": "测试剧本",
        "summary": "简介",
        "coverUrl": "/uploads/script/test.jpg",
        "difficulty": "medium",
        "durationMinutes": 90,
        "minPlayers": 2,
        "maxPlayers": 2,
        "searchPointsPerAct": 1,
        "truthContent": "完整真相",
        "roles": [
            {
                "key": "r1",
                "name": "甲",
                "publicProfile": "简介甲",
                "isAnswer": True,
                "actContents": [{"actNo": 1, "content": "甲的内容"}],
            },
            {
                "key": "r2",
                "name": "乙",
                "publicProfile": "简介乙",
                "isAnswer": False,
                "actContents": [{"actNo": 1, "content": "乙的内容"}],
            },
        ],
        "acts": [
            {"actNo": 1, "title": "第一幕", "publicContent": "公共剧情"},
        ],
        "clues": [
            {
                "actNo": 1,
                "clueType": "public",
                "characterKey": None,
                "title": "公共线索",
                "content": "内容",
                "searchTarget": None,
                "searchLimit": 1,
            },
            {
                "actNo": 1,
                "clueType": "searchable",
                "characterKey": None,
                "title": "可搜证线索",
                "content": "内容",
                "searchTarget": "书房",
                "searchLimit": 1,
            },
            {
                "actNo": 1,
                "clueType": "private",
                "characterKey": "r1",
                "title": "私密线索",
                "content": "内容",
                "searchTarget": None,
                "searchLimit": 1,
            },
        ],
        "tasks": [
            {
                "actNo": 1,
                "characterKey": "r1",
                "title": "任务",
                "description": "说明",
            }
        ],
        "votes": [
            {
                "actNo": 1,
                "title": "指认凶手",
                "description": "",
                "allowAbstain": True,
                "isCulpritVote": True,
            }
        ],
        "endings": [
            {"endingType": "correct", "title": "正确结局", "content": "内容"},
            {"endingType": "wrong", "title": "错误结局", "content": "内容"},
        ],
    }


def _solo_detail() -> dict:
    return {
        "gameMode": "solo",
        "title": "单人测试",
        "summary": "简介",
        "coverUrl": "/uploads/script/solo.jpg",
        "difficulty": "easy",
        "durationMinutes": 15,
        "minPlayers": 1,
        "maxPlayers": 1,
        "background": "案情背景",
        "truthContent": "完整真相",
        "soloClues": [{"title": "线索一", "content": "内容", "sortOrder": 10}],
        "soloQuestions": [
            {
                "questionType": "single",
                "prompt": "单选",
                "options": [
                    {"key": "A", "text": "选项A"},
                    {"key": "B", "text": "选项B"},
                ],
                "correctAnswer": "A",
                "explanation": "解析",
                "score": 50,
                "sortOrder": 10,
            },
            {
                "questionType": "multiple",
                "prompt": "多选",
                "options": [
                    {"key": "A", "text": "选项A"},
                    {"key": "B", "text": "选项B"},
                ],
                "correctAnswer": ["A", "B"],
                "explanation": "解析",
                "score": 25,
                "sortOrder": 20,
            },
            {
                "questionType": "judge",
                "prompt": "判断",
                "options": [],
                "correctAnswer": "true",
                "explanation": "解析",
                "score": 25,
                "sortOrder": 30,
            },
        ],
    }


def test_publish_multi_valid() -> None:
    assert validate_publish_detail(_multi_detail()) == []


def test_publish_multi_missing_fields() -> None:
    data = _multi_detail()
    data["coverUrl"] = None
    data["truthContent"] = ""
    data["roles"][0]["isAnswer"] = False
    data["acts"][0]["publicContent"] = ""
    data["votes"][0]["actNo"] = 2
    data["endings"] = []
    errors = validate_publish_detail(data)
    joined = "；".join(errors)
    assert "请上传剧本封面" in joined
    assert "请填写完整真相复盘" in joined
    assert "必须且只能标记1个答案角色" in joined
    assert "第1幕缺少公共剧情" in joined
    assert "最后一幕必须且只能配置1道指认凶手投票题" in joined or "所属幕不存在" in joined
    assert "缺少正确结局" in joined


def test_publish_solo_valid() -> None:
    assert validate_publish_detail(_solo_detail()) == []


def test_publish_solo_invalid_questions() -> None:
    data = _solo_detail()
    data["soloClues"] = []
    data["soloQuestions"][0]["correctAnswer"] = "C"
    data["soloQuestions"][1]["correctAnswer"] = ["A"]
    data["soloQuestions"][2]["correctAnswer"] = "yes"
    data["soloQuestions"][1]["explanation"] = ""
    errors = validate_publish_detail(data)
    joined = "；".join(errors)
    assert "至少需要配置1条案情线索" in joined
    assert "第1题正确答案不在选项中" in joined
    assert "第2题多选题正确答案至少选择2项" in joined
    assert "第2题缺少答案解析" in joined
    assert "第3题判断题答案必须为正确或错误" in joined


def test_save_payload_multi_references() -> None:
    payload = ScriptSaveRequest(
        title="草稿",
        minPlayers=2,
        maxPlayers=2,
        roles=[
            {"key": "r1", "name": "甲"},
            {"key": "r2", "name": "乙"},
        ],
        acts=[{"actNo": 1, "title": "第一幕", "publicContent": "剧情"}],
        clues=[
            {
                "actNo": 1,
                "clueType": "private",
                "characterKey": "missing",
                "title": "线索",
                "content": "内容",
            }
        ],
    )
    with pytest.raises(AppError) as exc:
        validate_save_payload("multi", payload)
    assert "私密线索必须关联已配置的角色" in exc.value.message

    payload2 = ScriptSaveRequest(
        title="草稿",
        minPlayers=2,
        maxPlayers=2,
        roles=[{"key": "r1", "name": "甲"}, {"key": "r1", "name": "乙"}],
        acts=[{"actNo": 1}],
    )
    with pytest.raises(AppError) as exc2:
        validate_save_payload("multi", payload2)
    assert "角色标识重复" in exc2.value.message


def test_save_payload_solo_rejects_multi_content_and_bad_answer_type() -> None:
    payload = ScriptSaveRequest(
        title="单人草稿",
        roles=[{"key": "r1", "name": "甲"}],
    )
    with pytest.raises(AppError) as exc:
        validate_save_payload("solo", payload)
    assert "单人推理剧本不能包含" in exc.value.message

    payload2 = ScriptSaveRequest(
        title="单人草稿",
        soloQuestions=[
            {
                "questionType": "single",
                "prompt": "题干",
                "options": [{"key": "A", "text": "选项"}],
                "correctAnswer": ["A"],
            }
        ],
    )
    with pytest.raises(AppError) as exc2:
        validate_save_payload("solo", payload2)
    assert "单选题/判断题答案必须为单个选项" in exc2.value.message
