from app.services.c_end_script_rooms import _snapshot_from_detail


def _detail() -> dict:
    return {
        "id": "7001",
        "title": "测试剧本",
        "coverUrl": "/uploads/script/test.jpg",
        "searchPointsPerAct": 1,
        "hostGuide": "主持说明",
        "truthContent": "完整真相",
        "roles": [
            {
                "id": "r1",
                "key": "r1",
                "name": "甲",
                "emoji": "A",
                "avatarUrl": None,
                "publicProfile": "甲简介",
                "isAnswer": True,
                "sortOrder": 20,
                "actContents": [
                    {"actNo": 2, "content": "甲第二幕"},
                    {"actNo": 1, "content": "甲第一幕"},
                ],
            },
            {
                "id": "r2",
                "key": "r2",
                "name": "乙",
                "emoji": "B",
                "avatarUrl": "",
                "publicProfile": "乙简介",
                "isAnswer": False,
                "sortOrder": 10,
                "actContents": [{"actNo": 1, "content": "乙第一幕"}],
            },
        ],
        "acts": [
            {"actNo": 2, "title": "第二幕", "publicContent": "公共二", "hostTips": "提示二"},
            {"actNo": 1, "title": "第一幕", "publicContent": "公共一", "hostTips": "提示一"},
        ],
        "clues": [
            {
                "id": "c2",
                "actNo": 2,
                "clueType": "public",
                "characterId": None,
                "title": "线索二",
                "content": "内容二",
                "searchTarget": None,
                "searchLimit": 1,
                "sortOrder": 20,
            },
            {
                "id": "c1",
                "actNo": 1,
                "clueType": "private",
                "characterId": "r1",
                "title": "私密线索",
                "content": "内容一",
                "searchTarget": None,
                "searchLimit": 1,
                "sortOrder": 10,
            },
            {
                "id": "c3",
                "actNo": 1,
                "clueType": "searchable",
                "characterId": None,
                "title": "可搜证",
                "content": "内容三",
                "imageUrls": [
                    "/uploads/script/clues/a.jpg",
                    "https://example.com/b.png",
                ],
                "searchTarget": "书房",
                "searchLimit": 2,
                "sortOrder": 5,
            },
        ],
        "tasks": [
            {
                "id": "t1",
                "actNo": 1,
                "characterId": "r1",
                "title": "任务一",
                "description": "说明",
                "sortOrder": 10,
            }
        ],
        "votes": [
            {
                "id": "v1",
                "actNo": 2,
                "title": "指认凶手",
                "description": "",
                "allowAbstain": True,
                "isCulpritVote": True,
                "sortOrder": 10,
            }
        ],
        "endings": [
            {"endingType": "correct", "title": "正确", "content": "正确内容"},
            {"endingType": "wrong", "title": "错误", "content": "错误内容"},
        ],
    }


def test_snapshot_from_detail_structure() -> None:
    snapshot = _snapshot_from_detail(_detail())
    assert snapshot["scriptId"] == "7001"
    assert snapshot["searchPointsPerAct"] == 1
    assert [role["id"] for role in snapshot["roles"]] == ["r2", "r1"]
    assert snapshot["roles"][1]["isAnswer"] is True
    assert [act["actNo"] for act in snapshot["acts"]] == [1, 2]
    act1 = snapshot["acts"][0]
    assert act1["characterContents"]["r1"] == "甲第一幕"
    assert act1["characterContents"]["r2"] == "乙第一幕"
    assert [clue["id"] for clue in act1["clues"]] == ["c3", "c1"]
    assert act1["clues"][0]["imageUrls"] == [
        "/uploads/script/clues/a.jpg",
        "https://example.com/b.png",
    ]
    assert act1["clues"][1]["imageUrls"] == []
    assert act1["tasks"][0]["characterId"] == "r1"
    assert act1["votes"] == []
    act2 = snapshot["acts"][1]
    assert act2["votes"][0]["isCulpritVote"] is True
    assert snapshot["correctEnding"]["title"] == "正确"
    assert snapshot["wrongEnding"]["title"] == "错误"
    assert snapshot["truthContent"] == "完整真相"


def test_apply_expire_rules() -> None:
    from datetime import datetime, timedelta

    from app.models import ScriptRoom
    from app.services.c_end_script_rooms import _apply_expire

    now = datetime.now()
    waiting = ScriptRoom(
        status="waiting",
        version=1,
        created_at=now - timedelta(hours=25),
        last_active_at=now,
    )
    assert _apply_expire(waiting, now) is True
    assert waiting.status == "dissolved" and waiting.version == 2

    playing = ScriptRoom(
        status="playing",
        version=3,
        created_at=now - timedelta(days=2),
        last_active_at=now - timedelta(days=8),
    )
    assert _apply_expire(playing, now) is True
    assert playing.status == "dissolved" and playing.version == 4

    fresh = ScriptRoom(
        status="waiting",
        version=1,
        created_at=now - timedelta(hours=2),
        last_active_at=now,
    )
    assert _apply_expire(fresh, now) is False
    assert fresh.status == "waiting"
