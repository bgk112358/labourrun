from typing import Any

from app.core.exceptions import AppError
from app.schemas.script import ScriptSaveRequest

MULTI_TOP_KEYS = ("roles", "acts", "clues", "tasks", "votes", "endings")


def _text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _ref(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _validate_solo_question_shape(index: int, item: dict[str, Any]) -> None:
    label = f"第{index}题"
    question_type = item.get("questionType")
    options = item.get("options") or []
    keys = [_text(option.get("key")) for option in options]
    if len([key for key in keys if key]) != len(set(key for key in keys if key)):
        raise AppError(40003, f"单人推理{label}选项标识不能重复")
    answer = item.get("correctAnswer")
    if question_type in {"single", "judge"}:
        if isinstance(answer, list) and answer:
            raise AppError(40003, f"单人推理{label}单选题/判断题答案必须为单个选项")
    elif question_type == "multiple":
        if isinstance(answer, str) and answer.strip():
            raise AppError(40003, f"单人推理{label}多选题答案必须为选项数组")


def validate_save_payload(game_mode: str, payload: ScriptSaveRequest) -> None:
    """保存草稿时的结构校验：只检查键、引用、唯一性和类型，不要求内容完整。"""
    data = payload.model_dump()

    if game_mode == "solo":
        if any(data.get(key) for key in MULTI_TOP_KEYS):
            raise AppError(40003, "单人推理剧本不能包含角色、分幕、线索、任务、投票或结局数据")
        for index, question in enumerate(data.get("soloQuestions") or [], start=1):
            _validate_solo_question_shape(index, question)
        return

    if data.get("soloClues") or data.get("soloQuestions"):
        raise AppError(40003, "多人剧本不能包含单人推理线索或题目")
    if data["minPlayers"] > data["maxPlayers"]:
        raise AppError(40003, "最少人数不能大于最多人数")

    role_keys: set[str] = set()
    role_names: set[str] = set()
    roles = data.get("roles") or []
    for index, role in enumerate(roles, start=1):
        key = _ref(role.get("key"))
        if key in role_keys:
            raise AppError(40003, f"角色标识重复：{key}")
        role_keys.add(key)
        name = _text(role.get("name"))
        if not name:
            raise AppError(40003, f"第{index}个角色缺少角色名称")
        if name in role_names:
            raise AppError(40003, f"角色名称重复：{name}")
        role_names.add(name)

    act_nos: set[int] = set()
    for act in data.get("acts") or []:
        act_no = int(act.get("actNo"))
        if act_no in act_nos:
            raise AppError(40003, f"幕序号不能重复：第{act_no}幕")
        act_nos.add(act_no)

    for role in roles:
        seen: set[int] = set()
        for item in role.get("actContents") or []:
            act_no = int(item.get("actNo"))
            if act_no in seen:
                raise AppError(40003, f"角色「{_text(role.get('name'))}」第{act_no}幕内容重复")
            seen.add(act_no)
            if act_no not in act_nos:
                raise AppError(40003, f"角色本所属幕不存在：第{act_no}幕")

    for clue in data.get("clues") or []:
        act_no = int(clue.get("actNo"))
        if act_no not in act_nos:
            raise AppError(40003, f"线索所属幕不存在：第{act_no}幕")
        clue_type = clue.get("clueType")
        character_key = _ref(clue.get("characterKey"))
        if clue_type == "private":
            if not character_key or character_key not in role_keys:
                raise AppError(40003, "私密线索必须关联已配置的角色")
        elif character_key:
            raise AppError(40003, "公共线索和可搜证线索不能绑定角色")

    for task in data.get("tasks") or []:
        act_no = int(task.get("actNo"))
        if act_no not in act_nos:
            raise AppError(40003, f"任务所属幕不存在：第{act_no}幕")
        character_key = _ref(task.get("characterKey"))
        if not character_key or character_key not in role_keys:
            raise AppError(40003, "角色任务必须关联已配置的角色")

    culprit_votes = 0
    for vote in data.get("votes") or []:
        act_no = int(vote.get("actNo"))
        if act_no not in act_nos:
            raise AppError(40003, f"投票题所属幕不存在：第{act_no}幕")
        if vote.get("isCulpritVote"):
            culprit_votes += 1
    if culprit_votes > 1:
        raise AppError(40003, "指认凶手投票题只能配置一道")

    ending_types: set[str] = set()
    for ending in data.get("endings") or []:
        ending_type = ending.get("endingType")
        if ending_type in ending_types:
            raise AppError(40003, "结局类型不能重复")
        ending_types.add(ending_type)


def _validate_multi_publish(data: dict[str, Any], errors: list[str]) -> None:
    min_players = data.get("minPlayers")
    max_players = data.get("maxPlayers")
    if not isinstance(min_players, int) or not isinstance(max_players, int):
        errors.append("请填写有效的人数范围")
    else:
        if not (2 <= min_players <= max_players <= 12):
            errors.append("多人剧本人数范围必须为2～12且最少人数不大于最多人数")

    roles = data.get("roles") or []
    if len(roles) < 2 or len(roles) > 12:
        errors.append("角色数量必须为2～12个")
    elif (
        isinstance(min_players, int)
        and isinstance(max_players, int)
        and not (min_players <= len(roles) <= max_players)
    ):
        errors.append(f"角色数量（{len(roles)}）必须在最少人数和最多人数之间")

    role_keys: set[str] = set()
    role_names: set[str] = set()
    answers = 0
    for index, role in enumerate(roles, start=1):
        key = _ref(role.get("key") or role.get("id"))
        role_keys.add(key)
        name = _text(role.get("name"))
        if not name:
            errors.append(f"第{index}个角色缺少角色名称")
        elif name in role_names:
            errors.append(f"角色名称重复：{name}")
        else:
            role_names.add(name)
        if not _text(role.get("publicProfile")):
            errors.append(f"角色「{name or index}」缺少公开简介")
        if bool(role.get("isAnswer")):
            answers += 1
        has_content = any(
            _text(item.get("content")) for item in (role.get("actContents") or [])
        )
        if not has_content:
            errors.append(f"角色「{name or index}」缺少角色本内容")
    if roles and answers != 1:
        errors.append("必须且只能标记1个答案角色")

    acts = data.get("acts") or []
    act_nos: list[int] = []
    if not acts:
        errors.append("至少需要配置1幕剧情")
    for index, act in enumerate(acts, start=1):
        act_no = act.get("actNo")
        if isinstance(act_no, int):
            act_nos.append(act_no)
        if not _text(act.get("title")):
            errors.append(f"第{index}幕缺少幕标题")
        if not _text(act.get("publicContent")):
            errors.append(f"第{index}幕缺少公共剧情")
    act_set = set(act_nos)
    if acts and (len(act_set) != len(act_nos) or sorted(act_set) != list(range(1, len(act_nos) + 1))):
        errors.append("幕序号必须从1开始连续且不重复")
    final_act_no = max(act_set) if act_set else None

    for index, clue in enumerate(data.get("clues") or [], start=1):
        title = _text(clue.get("title"))
        if not title:
            errors.append(f"第{index}条线索缺少线索标题")
        if not _text(clue.get("content")):
            errors.append(f"线索「{title or index}」缺少线索内容")
        if clue.get("actNo") not in act_set:
            errors.append(f"线索「{title or index}」所属幕不存在")
        clue_type = clue.get("clueType")
        if clue_type == "private":
            ref = _ref(clue.get("characterKey") or clue.get("characterId"))
            if not ref or ref not in role_keys:
                errors.append(f"私密线索「{title or index}」未绑定有效角色")
        elif clue_type == "searchable":
            if not _text(clue.get("searchTarget")):
                errors.append(f"可搜证线索「{title or index}」缺少搜查对象")
            limit = clue.get("searchLimit")
            if not isinstance(limit, int) or not (1 <= limit <= 20):
                errors.append(f"可搜证线索「{title or index}」搜查上限必须为1～20")
        elif clue_type != "public":
            errors.append(f"线索「{title or index}」类型不合法")

    for index, task in enumerate(data.get("tasks") or [], start=1):
        title = _text(task.get("title"))
        if not title:
            errors.append(f"第{index}条任务缺少任务标题")
        if task.get("actNo") not in act_set:
            errors.append(f"任务「{title or index}」所属幕不存在")
        ref = _ref(task.get("characterKey") or task.get("characterId"))
        if not ref or ref not in role_keys:
            errors.append(f"任务「{title or index}」未绑定有效角色")

    culprit_votes: list[dict[str, Any]] = []
    for index, vote in enumerate(data.get("votes") or [], start=1):
        title = _text(vote.get("title"))
        if not title:
            errors.append(f"第{index}道投票题缺少标题")
        if vote.get("actNo") not in act_set:
            errors.append(f"投票题「{title or index}」所属幕不存在")
        if bool(vote.get("isCulpritVote")):
            culprit_votes.append(vote)
    if final_act_no is not None:
        if len(culprit_votes) != 1:
            errors.append("最后一幕必须且只能配置1道指认凶手投票题")
        elif culprit_votes[0].get("actNo") != final_act_no:
            errors.append("指认凶手投票题必须配置在最后一幕")

    endings = {
        item.get("endingType"): item for item in (data.get("endings") or [])
    }
    for ending_type, label in (("correct", "正确结局"), ("wrong", "错误结局")):
        item = endings.get(ending_type)
        if not item:
            errors.append(f"缺少{label}")
            continue
        if not _text(item.get("title")):
            errors.append(f"{label}缺少标题")
        if not _text(item.get("content")):
            errors.append(f"{label}缺少内容")
    if not _text(data.get("truthContent")):
        errors.append("请填写完整真相复盘")

    search_points = data.get("searchPointsPerAct")
    if not isinstance(search_points, int) or not (1 <= search_points <= 5):
        errors.append("每幕搜证次数必须为1～5")


def _validate_solo_publish(data: dict[str, Any], errors: list[str]) -> None:
    if data.get("minPlayers") != 1 or data.get("maxPlayers") != 1:
        errors.append("单人推理人数必须为1")
    if not _text(data.get("background")):
        errors.append("请填写案情背景")
    if not _text(data.get("truthContent")):
        errors.append("请填写完整真相")

    clues = data.get("soloClues") or []
    if not clues:
        errors.append("至少需要配置1条案情线索")
    for index, clue in enumerate(clues, start=1):
        if not _text(clue.get("title")):
            errors.append(f"第{index}条案情线索缺少标题")
        if not _text(clue.get("content")):
            errors.append(f"案情线索「{_text(clue.get('title')) or index}」缺少内容")

    questions = data.get("soloQuestions") or []
    if not questions:
        errors.append("至少需要配置1道题目")
    for index, question in enumerate(questions, start=1):
        label = f"第{index}题"
        question_type = question.get("questionType")
        if not _text(question.get("prompt")):
            errors.append(f"{label}缺少题干")
        score = question.get("score")
        if not isinstance(score, int) or not (1 <= score <= 100):
            errors.append(f"{label}分值必须为1～100")
        if not _text(question.get("explanation")):
            errors.append(f"{label}缺少答案解析")

        options = question.get("options") or []
        keys = [_text(option.get("key")) for option in options]
        texts = [_text(option.get("text")) for option in options]
        if question_type in {"single", "multiple"}:
            if len(options) < 2:
                errors.append(f"{label}至少需要2个选项")
            if any(not key for key in keys):
                errors.append(f"{label}选项标识不能为空")
            if len(set(keys)) != len(keys):
                errors.append(f"{label}选项标识不能重复")
            if any(not text for text in texts):
                errors.append(f"{label}选项内容不能为空")

        answer = question.get("correctAnswer")
        if question_type == "single":
            if not isinstance(answer, str) or not answer.strip():
                errors.append(f"{label}缺少正确答案")
            elif answer.strip() not in keys:
                errors.append(f"{label}正确答案不在选项中")
        elif question_type == "multiple":
            if not isinstance(answer, list) or len(answer) < 2:
                errors.append(f"{label}多选题正确答案至少选择2项")
            else:
                cleaned = [_text(item) for item in answer]
                if any(not item for item in cleaned):
                    errors.append(f"{label}多选题正确答案不能为空")
                if len(set(cleaned)) != len(cleaned):
                    errors.append(f"{label}多选题正确答案不能重复")
                if any(item not in keys for item in cleaned):
                    errors.append(f"{label}多选题正确答案不在选项中")
        elif question_type == "judge":
            if answer not in ("true", "false"):
                errors.append(f"{label}判断题答案必须为正确或错误")
        else:
            errors.append(f"{label}题型不合法")


def validate_publish_detail(data: dict[str, Any]) -> list[str]:
    """发布前完整性校验，返回全部错误原因。"""
    errors: list[str] = []
    game_mode = data.get("gameMode") or data.get("game_mode") or "multi"

    if not _text(data.get("title")):
        errors.append("请填写剧本名称")
    if not _text(data.get("summary")):
        errors.append("请填写剧本简介")
    if not _text(data.get("coverUrl") or data.get("cover_url")):
        errors.append("请上传剧本封面")
    difficulty = data.get("difficulty")
    if difficulty not in {"easy", "medium", "hard"}:
        errors.append("难度配置不合法")
    duration = data.get("durationMinutes")
    if not isinstance(duration, int):
        if "duration_minutes" in data:
            duration = data.get("duration_minutes")
    if game_mode == "multi":
        if not isinstance(duration, int) or duration < 30:
            errors.append("多人剧本预计时长不能少于30分钟")
        _validate_multi_publish(data, errors)
    elif game_mode == "solo":
        if not isinstance(duration, int) or duration < 5:
            errors.append("单人推理预计时长不能少于5分钟")
        _validate_solo_publish(data, errors)
    else:
        errors.append("剧本类型不合法")
    return errors
