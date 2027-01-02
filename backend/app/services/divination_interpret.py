"""算什么（塔罗 / 占星 / 合盘 / 周易）内置规则解读引擎。"""

import re
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models import DivinationRecord, User
from app.schemas.divination import DivinationInterpretRequest

DISCLAIMER = "解读仅供文化娱乐与自我探索参考，不构成医疗、投资、法律或人生决策建议。"


AGE_GROUPS: dict[str, dict[str, Any]] = {
    "under18": {"label": "18 岁以下", "stage": "成长探索期", "min": 0, "max": 17},
    "18_24": {"label": "18-24 岁", "stage": "探索起步期", "min": 18, "max": 24},
    "25_34": {"label": "25-34 岁", "stage": "建立发展期", "min": 25, "max": 34},
    "35_44": {"label": "35-44 岁", "stage": "责任转型期", "min": 35, "max": 44},
    "45_54": {"label": "45-54 岁", "stage": "调整深耕期", "min": 45, "max": 54},
    "55_plus": {"label": "55 岁以上", "stage": "沉淀传承期", "min": 55, "max": 200},
}

STAGE_TEXT: dict[str, str] = {
    "under18": (
        "你正处在学习成长、认识自我和世界的阶段。这个阶段的很多选择都还在打基础，"
        "不必用一次结果给自己贴标签；把它当作了解情绪与兴趣的提示，遇到困惑时多和信任的家人、老师沟通。"
    ),
    "18_24": (
        "你正处在探索起步的阶段，学业、初入职场、人际关系和自我认同都在快速变化。"
        "试错空间相对更大，适合用小步尝试去验证方向；同时留意别被外界评价推着走，先弄清楚自己真正想要什么。"
    ),
    "25_34": (
        "你正处在建立职业方向、亲密关系与独立生活的阶段，常常需要在多个选择之间取舍。"
        "把精力聚焦在一两件最重要的事上，边行动边复盘，比反复等待“完美答案”更有帮助。"
    ),
    "35_44": (
        "你正处在责任叠加与角色转型的阶段，事业、家庭和自我期待可能同时向你提出要求。"
        "先稳住节奏和边界，再谈突破；照顾好体力和情绪，是这段时期最重要的底盘。"
    ),
    "45_54": (
        "你正处在经验沉淀与调整深耕的阶段，很多事已经有基础，更需要判断哪些值得继续投入、"
        "哪些可以适当放下。重新审视长期目标与生活节奏，给自己留出调整空间。"
    ),
    "55_plus": (
        "你正处在积累沉淀、传承与享受生活的阶段，不必再被外界的速度裹挟。"
        "把注意力放回身心状态、家庭关系与真正热爱的事上，用更从容的节奏安排接下来的生活。"
    ),
}

TONE_TIPS: dict[str, dict[str, str]] = {
    "under18": {
        "open": "这次结果整体偏顺，可以把它当作鼓励，但别因此掉以轻心，继续保持好习惯。",
        "balanced": "这次结果提醒你稳步前进：先做好眼前的小事，遇到问题及时求助。",
        "gentle": "这次结果有些提醒信号，不必紧张，把它当作放慢脚步、多和家人老师商量的提示。",
    },
    "18_24": {
        "open": "这次结果偏积极，适合把想做的事迈出第一步，抓住当下的勇气和机会。",
        "balanced": "这次结果有起有伏，适合边尝试边观察，不必急着一步到位。",
        "gentle": "这次结果提示需要慢下来，先照顾好情绪和状态，别在冲动时做决定。",
    },
    "25_34": {
        "open": "这次结果整体顺畅，是推进计划的好时机；把机会落到具体行动上，同时保留复盘。",
        "balanced": "这次结果提示稳中求进：找准重点，先推进最有把握的一步。",
        "gentle": "这次结果提醒你暂时放慢、减少消耗，先解决眼前最实际的阻碍。",
    },
    "35_44": {
        "open": "这次结果偏顺，可以在稳住基本盘的前提下适度推进想尝试的事。",
        "balanced": "这次结果提醒你平衡节奏，在稳定与调整之间小步试探。",
        "gentle": "这次结果提示要稳住边界和节奏，重要决定多评估现实责任，宁可慢一点。",
    },
    "45_54": {
        "open": "这次结果偏积极，适合把考虑已久的调整提上日程，按自己的节奏推进。",
        "balanced": "这次结果较平稳，适合整理思路、巩固已有基础，再决定下一步。",
        "gentle": "这次结果提醒你适当减负，优先照顾身心和长期稳定，不必硬撑。",
    },
    "55_plus": {
        "open": "这次结果偏顺，安心享受当下的同时，也可以多尝试让自己开心的小事。",
        "balanced": "这次结果整体平稳，按自己舒服的节奏安排生活即可。",
        "gentle": "这次结果提醒你把身心舒适放在首位，事情可缓一缓，多和信任的人商量。",
    },
}

STAGE_FOCUS_TIPS: dict[str, dict[str, str]] = {
    "under18": {
        "general": "在学习与成长中保持好奇，允许自己慢慢找到方向。",
        "love": "对感情的懵懂和好奇很正常，先学会尊重自己和他人，不要因一时情绪做极端决定。",
        "career": "现在的“事业”更多是探索兴趣与能力的过程，可以从课程、社团和小任务中积累体验。",
        "study": "学习是这一阶段的主线，把大目标拆成小步骤，遇到压力及时向家人和老师求助。",
        "social": "朋友的影响很大，学会分辨真诚与消耗，也练习把自己的感受说清楚。",
        "finance": "零花钱和消费习惯正在形成，先学会做简单预算，不冲动消费、不轻信网络赚钱信息。",
        "health": "保证睡眠、运动和规律饮食，身体和情绪的变化都值得被认真对待。",
    },
    "18_24": {
        "general": "多尝试、多复盘，用行动验证方向，而不是急着给自己定终身结论。",
        "love": "在亲密关系中学习表达需求和设立边界，别为了迎合对方而忽略自己的感受。",
        "career": "刚起步时经验比头衔更重要，选择能让你持续成长的环境，积累可迁移的能力。",
        "study": "升学、考证或技能提升都适合制定清晰计划，同时给休息留出位置，避免一味透支。",
        "social": "社交圈在扩大，学会筛选真正舒服的关系，不必强迫自己合群。",
        "finance": "开始有独立收入或第一笔储蓄时，先建立记账和应急金的习惯，谨慎对待借贷和超前消费。",
        "health": "年轻不等于可以长期熬夜，作息和情绪波动需要及早建立自己的调节方法。",
    },
    "25_34": {
        "general": "聚焦一两件真正重要的事，边做边调整，不必因别人的进度焦虑。",
        "love": "关系走向更现实的阶段，坦诚沟通彼此对未来的期待与分工，比猜心思更重要。",
        "career": "这是积累核心竞争力和做关键选择的时期，评估平台与成长空间，避免只为短期情绪跳槽。",
        "study": "继续深造或转型学习都需要平衡时间与回报，选择与长期方向一致的投入。",
        "social": "人脉的质量比数量重要，主动维护值得信任的关系，也学会得体地说“不”。",
        "finance": "收入提升的同时支出也在增加，先做好储蓄与保障规划，再考虑有风险的投资。",
        "health": "工作节奏快、压力集中，规律运动和定期体检是对自己最划算的投资。",
    },
    "35_44": {
        "general": "在多重角色之间守住边界，接纳不完美，把精力留给最重要的人和事。",
        "love": "相处久了更需要主动经营，把需求说出来而不是默默期待对方改变。",
        "career": "考虑转型或突破时，先评估现实责任和可承受的风险，稳步调整而非孤注一掷。",
        "study": "学习更偏向实用和深耕，选择能直接提升专业价值的方向，量力而行。",
        "social": "减少无效应酬，维护少数深度关系，同时给自己保留独处充电的时间。",
        "finance": "家庭责任较重，优先完善保障和长期规划，避免高杠杆和盲目跟风投资。",
        "health": "体力恢复变慢，定期体检、控制压力和保证睡眠要放在更优先的位置。",
    },
    "45_54": {
        "general": "重新梳理值得投入的事，把节奏调回自己舒服的状态。",
        "love": "关系进入更平稳的阶段，多关注陪伴质量和共同话题，别让生活琐事消耗感情。",
        "career": "凭经验做判断的同时保持学习，考虑培养新人或拓展新的价值方向。",
        "study": "学习可以更从容，按兴趣和需要选择，不必和别人比较进度。",
        "social": "人际关系宜精不宜多，珍惜老朋友，也接纳圈子的自然变化。",
        "finance": "以稳健为主，梳理养老与家庭资产安排，谨慎对待高风险项目。",
        "health": "关注慢性疲劳、睡眠和情绪变化，建立规律的运动与复查习惯。",
    },
    "55_plus": {
        "general": "把时间留给真正喜欢的人和事，保持心态舒展与生活规律。",
        "love": "陪伴与理解比争论对错重要，多表达关心，也给彼此留出空间。",
        "career": "若仍在工作或发挥余热，可把经验传下去，量力而行，不勉强自己。",
        "study": "学习新兴趣或新技能很好，享受过程即可，不必给自己设压力。",
        "social": "多与亲友见面交流，保持适当的社交，也享受独处的宁静。",
        "finance": "以安全稳健为先，重要财务决定多和家人商量，警惕针对老年人的骗局。",
        "health": "规律作息、适度运动和定期体检最重要，身体不适及时就医。",
    },
}

FOCUS: dict[str, dict[str, Any]] = {
    "general": {
        "label": "综合",
        "lens": "不做单一领域的限定，把这次结果当作对当下整体状态的一次梳理与提醒。",
        "keywords": [],
        "advice": [
            "把解读里最触动你的一句话记下来，作为接下来一周的观察点。",
            "重要决定仍要结合现实信息与可信的人的意见，不单凭占卜结果做决定。",
        ],
    },
    "love": {
        "label": "感情",
        "lens": "在感情与关系层面，重点不只是“对方怎么想”，也包括你自己的需要、边界与表达方式。",
        "keywords": [
            "感情",
            "爱情",
            "恋爱",
            "对象",
            "伴侣",
            "男朋友",
            "女朋友",
            "喜欢",
            "暗恋",
            "复合",
            "结婚",
            "婚姻",
            "分手",
            "暧昧",
            "桃花",
            "另一半",
            "脱单",
            "相亲",
        ],
        "advice": [
            "把真实需求用具体的话说出来，少让对方猜，也少替对方下结论。",
            "先照顾好自己的情绪和边界，再决定要不要主动、要不要继续等待。",
            "关系里的重要决定，尽量在情绪平稳时再沟通，避免在冲动时摊牌。",
        ],
    },
    "career": {
        "label": "事业",
        "lens": "在事业与工作层面，除了结果好坏，更值得关注的是你的优势、节奏以及下一步可执行的行动。",
        "keywords": [
            "工作",
            "事业",
            "职业",
            "职场",
            "升职",
            "加薪",
            "跳槽",
            "创业",
            "面试",
            "同事",
            "领导",
            "老板",
            "项目",
            "offer",
            "转行",
            "副业",
            "岗位",
            "公司",
        ],
        "advice": [
            "把大目标拆成一个本周就能完成的小步骤，用行动减少焦虑。",
            "涉及跳槽、合作或投入时，先核实关键信息，再做决定。",
            "留意自己的精力分配，把时间放在最能积累价值的事情上。",
        ],
    },
    "study": {
        "label": "学业",
        "lens": "在学业与成长层面，结果更像是一面镜子，帮助你看清当前的学习状态、方法和节奏。",
        "keywords": [
            "学习",
            "考试",
            "考研",
            "考公",
            "升学",
            "留学",
            "成绩",
            "学业",
            "复习",
            "论文",
            "毕业",
            "学校",
            "专业",
            "证书",
            "中考",
            "高考",
        ],
        "advice": [
            "先定一个清晰的小目标，再安排每天可执行的学习计划。",
            "遇到卡点时主动请教老师、同学或查阅资料，不要独自硬扛。",
            "保证休息和节奏，持续稳定比短期突击更有效。",
        ],
    },
    "social": {
        "label": "人际",
        "lens": "在人际与社交层面，重点在于你与他人的边界、沟通方式以及真正让你舒服的关系。",
        "keywords": [
            "朋友",
            "人际",
            "社交",
            "同事",
            "同学",
            "沟通",
            "误会",
            "家人",
            "父母",
            "室友",
            "圈子",
            "关系",
        ],
        "advice": [
            "对让你反复消耗的关系，适当拉开距离并不是冷漠，而是保护自己。",
            "表达不同意见时就事论事，先描述事实和感受，再提出需求。",
            "主动维护一两段值得信任的关系，比追求所有人都喜欢更轻松。",
        ],
    },
    "finance": {
        "label": "财务",
        "lens": "在财务与资源层面，结果更适合用来提醒你审视收支习惯和风险意识，而不是预测具体收益。",
        "keywords": [
            "钱",
            "财务",
            "收入",
            "财运",
            "投资",
            "理财",
            "基金",
            "股票",
            "买房",
            "贷款",
            "借",
            "存钱",
            "花销",
            "工资",
        ],
        "advice": [
            "任何投资或借贷都先看清风险与条款，不轻信“稳赚”承诺。",
            "梳理最近一个月的收支，先留出应急备用金再考虑其他安排。",
            "大宗消费给自己一个冷静期，避免在情绪高涨或低落时做决定。",
        ],
    },
    "health": {
        "label": "健康",
        "lens": "在身心健康层面，结果只能作为关注自己的提醒，不能替代专业医疗意见。",
        "keywords": [
            "健康",
            "身体",
            "睡眠",
            "失眠",
            "焦虑",
            "情绪",
            "压力",
            "体检",
            "生病",
            "减肥",
            "运动",
            "疲惫",
            "心理",
        ],
        "advice": [
            "先保证睡眠和规律饮食，身体状态稳定了，情绪也会更有弹性。",
            "如果持续不适或情绪困扰影响到生活，请及时咨询专业医生或心理咨询师。",
            "每天留出一点放松时间，散步、拉伸或深呼吸都比硬撑更有用。",
        ],
    },
}

POSITION_HINTS: dict[str, str] = {
    "今日指引": "代表今天值得留意的一个提醒或行动方向。",
    "过去": "对应事情的前因或已经发生的影响。",
    "现在": "对应目前的处境与你当下的状态。",
    "未来": "对应事情接下来可能的发展趋势，并非定论。",
    "你的状态": "对应你在这件事里的状态与真实感受。",
    "你的感受": "对应你在这段关系里的真实感受。",
    "对方的状态": "对应对方可能的立场与感受，仅供参考，不能代替直接沟通。",
    "对方的感受": "对应对方可能的感受，仅供参考，不能代替直接沟通。",
    "关系走向": "对应关系接下来的互动趋势。",
    "关系现状": "对应两人目前的关系氛围。",
    "发展建议": "给出推进这段关系可以尝试的方向。",
    "现状": "对应目前的处境与主要问题。",
    "阻碍": "提示需要留意的阻力或盲点。",
    "建议": "给出可以尝试的行动方向。",
    "目标": "提示这件事值得朝向的方向。",
    "根源": "对应问题背后更深层的原因。",
    "自身态度": "对应你面对这件事时的心态与姿态。",
    "外界影响": "对应周围环境与他人带来的影响。",
    "希望与恐惧": "对应你内心的期待与担忧。",
    "结果": "对应事情可能走向的结果，并非定论。",
    "当前状态": "对应事情目前的整体状态。",
    "优势资源": "提示你可以依靠的优势与可用资源。",
    "潜在挑战": "提示需要提前留意的风险与难点。",
    "下一步建议": "给出接下来可以采取的行动方向。",
    "选项 A 发展": "对应选择 A 可能带来的发展。",
    "选项 B 发展": "对应选择 B 可能带来的发展。",
    "选择 A 的建议": "对应选择 A 时可以留意的建议。",
    "选择 B 的建议": "对应选择 B 时可以留意的建议。",
}

SUIT_THEME: dict[str, dict[str, str]] = {
    "权杖": {"theme": "行动力、热情与推进", "advice": "把想法拆成可执行的小步骤，用行动带动状态。"},
    "圣杯": {"theme": "情感、关系与感受", "advice": "照顾自己的情绪，也把真实需求坦诚地表达出来。"},
    "宝剑": {"theme": "思考、沟通与抉择", "advice": "先把信息和事实理清，再做判断；沟通时尽量就事论事。"},
    "星币": {"theme": "现实、资源与稳定", "advice": "关注时间、预算和身体等现实条件，把基础安排稳妥。"},
}

ELEMENT_TRAITS: dict[str, str] = {
    "火象": "热情、行动力与自我表达",
    "土象": "务实、稳定与落地能力",
    "风象": "思考、沟通与连接",
    "水象": "感受、共情与直觉",
}

ELEMENT_ADVICE: dict[str, str] = {
    "火象": "保持行动热情的同时，记得给节奏留一点缓冲，避免一时冲动。",
    "土象": "稳扎稳打是你的优势，也别忘了偶尔尝试一点新的变化。",
    "风象": "多和信任的人交流想法，同时把重要的想法落到具体行动上。",
    "水象": "照顾好自己的情绪，也练习把感受直接说给重要的人听。",
}

ELEMENT_PRACTICE: dict[str, str] = {
    "火象": "主动运动和表达自己，给自己设定小目标。",
    "土象": "规律作息、做预算或整理生活空间，让计划落地。",
    "风象": "多阅读、写作或和不同的人交流，整理思路。",
    "水象": "写情绪日记、听音乐或和信任的人聊聊感受。",
}

MODALITY_TRAITS: dict[str, str] = {
    "基本宫": "开创与启动",
    "固定宫": "坚持与稳定",
    "变动宫": "灵活与适应",
}

FOCUS_PLANETS: dict[str, list[str]] = {
    "general": ["sun", "moon"],
    "love": ["venus"],
    "career": ["sun", "mars", "saturn"],
    "study": ["mercury", "jupiter"],
    "social": ["venus", "mercury"],
    "finance": ["venus", "jupiter", "saturn"],
    "health": ["moon", "mars", "saturn"],
}

FOCUS_HOUSES: dict[str, list[int]] = {
    "general": [1, 10],
    "love": [5, 7],
    "career": [6, 10],
    "study": [3, 9],
    "social": [7, 11],
    "finance": [2, 8],
    "health": [6, 12],
}

LINE_POSITION_TIPS: dict[int, str] = {
    1: "初爻：事情还在起步阶段，提醒打好基础、谨慎开局。",
    2: "二爻：多与自身状态和内部关系有关，宜守正、寻求可信的支持。",
    3: "三爻：处在内卦之极的过渡点，注意避免急躁，做好衔接。",
    4: "四爻：开始进入外部环境，宜审时度势、注意沟通方式。",
    5: "五爻：接近核心或关键位置，常与重要决策有关，宜把握主线、保持中正。",
    6: "上爻：事情接近收尾或极点，提醒适时收束，物极必反。",
}

SYNASTRY_GENERAL_LENS = "合盘重点在于两个人的互动模式：差异本身不是问题，如何理解、表达和协商差异才是。"

ICHING_FOCUS: dict[str, dict[str, str]] = {
    "general": {
        "lens": "从整体处境看，卦象不替你下结论，而是提示你留意事情的节奏、变化方向与自己的应对方式。",
        "reflect": "把「{kw}」当作这段时间的整体关键词，观察它在工作、关系与生活里如何出现。",
        "changed_reflect": "变卦关键词「{ckw}」提示后续的变化方向，不妨把它当作调整策略的参考。",
        "moving": "有动爻说明事情正在变化，适合边观察反馈边调整做法，不必一次定论。",
        "steady": "本次无动爻，局面相对稳定，适合守住方向、按部就班推进。",
        "caution": "卦象解读仅供文化学习与自我探索参考。",
    },
    "love": {
        "lens": (
            "从感情与关系来看，卦象更像一面镜子，帮助你看见彼此的感受、边界与沟通方式；对方的心意仍需通过真实交流确认。"
        ),
        "reflect": "在感情里，可以把「{kw}」当作观察彼此互动的线索：最近的关系氛围是否也有类似的感受？",
        "changed_reflect": (
            "在关系中，变卦关键词「{ckw}」提示互动模式或关注点可能变化，适合把真实需求说出来，而不是靠猜。"
        ),
        "moving": "动爻往往对应关系里的转折点：先稳住情绪，再选择沟通的时机与方式。",
        "steady": "无动爻时关系节奏相对稳定，适合在日常相处中慢慢积累信任。",
        "caution": "感情结果只能作为自我梳理的参考，不能替代两个人的直接沟通。",
    },
    "career": {
        "lens": "从事业与工作来看，卦象关注的是你的优势、节奏、外部环境以及下一步可执行的行动，而不是替你决定去留。",
        "reflect": "在工作里，可以把「{kw}」当作近期做事方式的提示：哪些任务或选择正需要这种态度？",
        "changed_reflect": (
            "在事业上，变卦关键词「{ckw}」提示工作重点、环境或目标可能调整，提前准备可迁移的能力会更从容。"
        ),
        "moving": "动爻提示工作中存在变化因素，适合把大目标拆成小步骤，边走边校准。",
        "steady": "无动爻时工作节奏相对稳定，适合把手上的事做扎实、积累成果。",
        "caution": "事业决策请结合现实信息与专业意见，不宜只凭卦象决定。",
    },
    "study": {
        "lens": "从学业与成长来看，卦象更像是对当前学习状态、方法和节奏的提醒，而不是对考试结果的预测。",
        "reflect": "在学习上，可以把「{kw}」当作调整状态与方法的提示：当前的节奏是否呼应这个词？",
        "changed_reflect": "在学业上，变卦关键词「{ckw}」提示学习方法或目标可能需要调整，适合复盘后再优化计划。",
        "moving": "动爻提示学习过程中有需要调整的环节，适合定期复盘、及时向老师同学请教。",
        "steady": "无动爻时学习状态相对稳定，适合按计划持续积累，不必频繁更换方法。",
        "caution": "学业结果取决于持续行动，卦象只作为调整心态与节奏的参考。",
    },
    "social": {
        "lens": "从人际与社交来看，卦象提示你关注与他人的边界、沟通方式以及真正让你舒服的关系。",
        "reflect": "在人际相处里，可以把「{kw}」当作理解自己和他人边界的线索：哪些关系需要更坦诚，哪些需要留出空间？",
        "changed_reflect": "在人际上，变卦关键词「{ckw}」提示关系格局或沟通方式可能变化，保持真诚、就事论事会更稳妥。",
        "moving": "动爻提示人际互动中可能有新的变化，适合先观察再回应，避免在情绪中表态。",
        "steady": "无动爻时人际状态相对平稳，适合维护值得信任的关系、把误会及时说开。",
        "caution": "人际建议仅供参考，重要沟通仍要尊重事实与对方的感受。",
    },
    "finance": {
        "lens": "从财务与资源来看，卦象只适合用来提醒你审视收支习惯、风险意识与决策节奏，不预测具体收益。",
        "reflect": "在财务上，可以把「{kw}」当作审视收支与风险态度的提醒：最近的消费或投资决定是否过于急躁？",
        "changed_reflect": (
            "在财务上，变卦关键词「{ckw}」提示外部条件或你的计划可能变化，建议提前留出应急空间、量力而行。"
        ),
        "moving": "动爻提示财务相关情况可能有波动，重要支出与投资决定宜多看一步、保留余地。",
        "steady": "无动爻时财务状况相对稳定，适合梳理预算、坚持储蓄与风险控制。",
        "caution": "卦象不预测收益，任何投资借贷请以现实信息和风险承受能力为准。",
    },
    "health": {
        "lens": "从身心健康来看，卦象只能作为关注自己状态的一个提醒，不能替代专业医疗意见。",
        "reflect": "在身心状态上，可以把「{kw}」当作关注自己节奏与情绪的提示：最近是否忽略了休息和身体的信号？",
        "changed_reflect": (
            "在身心方面，变卦关键词「{ckw}」提示生活节奏或压力来源可能变化，适合及时调整作息与放松方式。"
        ),
        "moving": "动爻提示状态正在变化，若感到疲惫或不适，宜适当减负、规律作息，必要时寻求专业帮助。",
        "steady": "无动爻时状态相对平稳，适合保持规律作息和适度运动，把基础打好。",
        "caution": "如有身体不适或持续情绪困扰，请及时就医或咨询专业医生/心理咨询师。",
    },
}


FORTUNE_FOCUS_READ: dict[str, str] = {
    "general": "把「{kw}」当作这段时间的整体提示，观察它在工作、关系与生活里如何出现。",
    "love": "放到感情里看，可以把「{kw}」当作理解彼此状态与互动节奏的线索，重点在真实沟通而不是猜测。",
    "career": "放到事业里看，可以把「{kw}」当作近期做事方式与机会判断的提示，先稳住节奏再求突破。",
    "study": "放到学业里看，可以把「{kw}」当作调整学习状态、方法与计划的提醒，持续比突击更重要。",
    "social": "放到人际里看，可以把「{kw}」当作理解边界与沟通方式的线索，真诚而有分寸。",
    "finance": "放到财务里看，可以把「{kw}」当作审视收支习惯与风险节奏的提醒，卦签不预测具体收益。",
    "health": "放到身心状态里看，可以把「{kw}」当作关注作息与情绪的提示，不能替代专业医疗意见。",
}

FORTUNE_LEVEL_TIPS: dict[str, str] = {
    "open": "这支签签等偏吉，整体是鼓励你积极把握机会，但别把好运当成躺赢，仍要把机会落到具体行动上。",
    "balanced": "这支签属中签，提醒你稳中求进：先处理好眼前最关键的一步，再图后续发展。",
    "gentle": "这支签属下签，不必气馁，它更像一个提醒：放慢脚步、避开锋芒，先调整好状态，等待转机。",
}

DREAM_FOCUS_READ: dict[str, str] = {
    "general": "把这次梦境当作近期状态的缩影：不用纠结吉凶，重点看看哪些情绪或念头在梦里被放大了。",
    "love": "从感情角度看，梦里的人物与互动可能映射你对亲密关系的期待或担忧，可以想想最近在关系里最在意什么。",
    "career": "从事业角度看，梦中的场景可能反映你对工作压力、目标或人际的潜意识感受，适合借此梳理近期最挂心的事。",
    "study": "从学业角度看，梦境常把考试、追赶等压力放大，提醒你关注学习节奏与休息。",
    "social": "从人际角度看，梦中出现的他人或冲突可能对应现实中的边界与沟通感受，值得留意最近让你在意的人际互动。",
    "finance": "从财务角度看，梦里的得失更多反映你对安全感的关注，并不代表现实中的财运或投资收益。",
    "health": "从身心角度看，梦境可能与睡眠质量、压力和情绪有关；若持续失眠、焦虑或身体不适，请及时寻求专业帮助。",
}

DREAM_LEVEL_TIPS: dict[str, str] = {
    "open": "梦里的意象整体偏积极，可以把它当作近期状态的鼓励，保持现在的节奏和好习惯。",
    "balanced": "梦里的意象有起有伏，不必过度解读，把它当作一次了解情绪与压力的机会。",
    "gentle": "梦里的提醒信号偏多，先别紧张；它更可能是压力或疲惫在梦里被放大，照顾好身心最重要。",
}


def _clean(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _clean_meaning(text: Any) -> str:
    return re.sub(r"^(正位|逆位)[：:]\s*", "", _clean(text))


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        text = _clean(item)
        if not text or text in seen:
            continue
        seen.add(text)
        out.append(text)
    return out


def _first_keywords(text: Any, count: int = 2) -> str:
    parts = [part.strip() for part in re.split(r"[、,，;；\s]+", _clean(text)) if part.strip()]
    return "、".join(parts[:count])


def _detect_focus(question: str | None) -> str | None:
    text = (question or "").strip().lower()
    if not text:
        return None
    best: str | None = None
    best_hits = 0
    for key, meta in FOCUS.items():
        if key == "general":
            continue
        hits = sum(1 for word in meta["keywords"] if word in text)
        if hits > best_hits:
            best_hits = hits
            best = key
    return best


def _age_group_from_age(age: int | None) -> str | None:
    if age is None or age < 0:
        return None
    for key, meta in AGE_GROUPS.items():
        if meta["min"] <= age <= meta["max"]:
            return key
    return None


def _age_from_birth(birth_date: str | None, today: date | None = None) -> int | None:
    raw = (birth_date or "").strip()
    if not raw:
        return None
    try:
        y, m, d = (int(part) for part in raw.split("-"))
        born = date(y, m, d)
    except (TypeError, ValueError):
        return None
    today = today or date.today()
    years = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
    if years < 0 or years > 120:
        return None
    return years


def _age_info_selected(group: str | None) -> dict[str, Any]:
    if group and group in AGE_GROUPS:
        meta = AGE_GROUPS[group]
        return {
            "editable": True,
            "source": "selected",
            "group": group,
            "label": meta["label"],
            "stage": meta["stage"],
            "age": None,
            "display": f"{meta['label']} · {meta['stage']}",
            "lensTitle": f"年龄视角 · {meta['stage']}",
            "people": [],
        }
    return {
        "editable": True,
        "source": "none",
        "group": None,
        "label": "",
        "stage": "",
        "age": None,
        "display": "未选择年龄段（按通用视角）",
        "lensTitle": "年龄视角",
        "people": [],
    }


def _age_info_birth(age: int | None) -> dict[str, Any]:
    group = _age_group_from_age(age)
    if age is not None and group:
        meta = AGE_GROUPS[group]
        return {
            "editable": False,
            "source": "birth",
            "group": group,
            "label": meta["label"],
            "stage": meta["stage"],
            "age": age,
            "display": f"按出生日期计算：{age} 岁 · {meta['label']} · {meta['stage']}",
            "lensTitle": f"年龄视角 · {meta['stage']}",
            "people": [],
        }
    return {
        "editable": False,
        "source": "none",
        "group": None,
        "label": "",
        "stage": "",
        "age": age,
        "display": "未获取到出生日期（按通用视角）",
        "lensTitle": "年龄视角",
        "people": [],
    }


def _age_info_people(age_a: int | None, age_b: int | None) -> dict[str, Any]:
    people: list[dict[str, Any]] = []
    parts: list[str] = []
    for name, age in (("A", age_a), ("B", age_b)):
        group = _age_group_from_age(age)
        meta = AGE_GROUPS.get(group) if group else None
        people.append(
            {
                "name": name,
                "age": age,
                "group": group,
                "label": meta["label"] if meta else "",
                "stage": meta["stage"] if meta else "",
            }
        )
        if age is not None and meta:
            parts.append(f"{name}：{age} 岁（{meta['label']} · {meta['stage']}）")
        elif age is not None:
            parts.append(f"{name}：{age} 岁")
    return {
        "editable": False,
        "source": "birth" if parts else "none",
        "group": None,
        "label": "",
        "stage": "",
        "age": None,
        "display": " ｜ ".join(parts) if parts else "未获取到出生日期（按通用视角）",
        "lensTitle": "年龄视角 · 双方阶段",
        "people": people,
    }


def _age_lens(age_info: dict[str, Any], focus: str, tone: str) -> list[str]:
    source = age_info.get("source")
    if source == "none":
        return ["本次没有选择年龄段，以下按通用视角解读。选择年龄段后，可以看到更贴合自己所处阶段的提醒。"]
    group = age_info.get("group")
    if group and group in AGE_GROUPS:
        paragraphs: list[str] = []
        if source == "birth" and age_info.get("age") is not None:
            meta = AGE_GROUPS[group]
            paragraphs.append(
                f"根据出生日期计算，你目前约 {age_info['age']} 岁，处于「{meta['label']} · {meta['stage']}」阶段。"
            )
        paragraphs.append(STAGE_TEXT[group])
        paragraphs.append(STAGE_FOCUS_TIPS[group][focus])
        paragraphs.append(TONE_TIPS[group][tone])
        return paragraphs
    people = [p for p in (age_info.get("people") or []) if p.get("group") in AGE_GROUPS]
    if not people:
        return ["未获取到可用的出生日期，以下按通用视角解读。"]
    paragraphs = []
    for person in people:
        meta = AGE_GROUPS[person["group"]]
        stage_body = STAGE_TEXT[person["group"]]
        if stage_body.startswith("你"):
            stage_body = stage_body[1:]
        paragraphs.append(f"{person['name']} 约 {person['age']} 岁（{meta['label']} · {meta['stage']}），{stage_body}")
    if len(people) >= 2:
        ga, gb = people[0]["group"], people[1]["group"]
        if ga == gb:
            paragraphs.append(
                f"两人大致处于相近的人生阶段（{AGE_GROUPS[ga]['stage']}），节奏和关注点更容易同步，也别忘了把各自的期待说清楚。"
            )
        else:
            paragraphs.append(
                f"两人分别处于「{AGE_GROUPS[ga]['stage']}」与「{AGE_GROUPS[gb]['stage']}」，"
                "对节奏、规划和关系的期待可能不同，提前沟通比事后猜测更有帮助。"
            )
        paragraphs.append(TONE_TIPS[ga][tone])
    else:
        paragraphs.append(STAGE_FOCUS_TIPS[people[0]["group"]][focus])
        paragraphs.append(TONE_TIPS[people[0]["group"]][tone])
    return paragraphs


def _question_paragraph(question: str | None) -> str | None:
    text = _clean(question)
    if not text:
        return None
    return (
        f"你写下的问题是「{text}」。解读不替你下结论，而是帮助你把注意力放回自己的感受与选择上，"
        "请结合现实情况理性参考。"
    )


def _focus_overview(focus: str, question: str | None) -> list[str]:
    paragraphs = [FOCUS[focus]["lens"]]
    detected = _detect_focus(question)
    if focus == "general" and detected:
        label = FOCUS[detected]["label"]
        paragraphs.append(f"你提出的问题更接近「{label}」方向，可点击上方「{label}」标签查看更聚焦的解读。")
    return paragraphs


# ---------------- 塔罗牌 ----------------


def _build_tarot(
    result: dict[str, Any], question: str | None, focus: str, age_info: dict[str, Any]
) -> tuple[list[str], list[dict[str, Any]], list[str], list[str], str]:
    cards = [c for c in (result.get("cards") or []) if isinstance(c, dict)]
    total = len(cards)
    reversed_count = sum(1 for c in cards if c.get("orientation") == "reversed")
    major_count = sum(1 for c in cards if c.get("arcana") == "major")
    suits: dict[str, int] = {}
    for card in cards:
        suit = _clean(card.get("suitCn"))
        if suit:
            suits[suit] = suits.get(suit, 0) + 1

    if total == 0:
        tone = "balanced"
    else:
        rev_ratio = reversed_count / total
        if rev_ratio >= 0.6:
            tone = "gentle"
        elif rev_ratio <= 0.25:
            tone = "open"
        else:
            tone = "balanced"

    overview: list[str] = []
    spread_name = _clean(result.get("spreadName")) or "塔罗牌阵"
    orientation_text = ""
    if total:
        if reversed_count == 0:
            orientation_text = "牌面全部为正位，整体能量比较顺畅、直接。"
        elif reversed_count == total:
            orientation_text = "牌面全部为逆位，提示当前能量可能偏内化或受阻，更适合先向内梳理、放慢节奏。"
        elif reversed_count * 2 > total:
            orientation_text = "逆位牌偏多，说明当下可能有一些停滞、反复或需要调整的地方。"
        else:
            orientation_text = "正位牌居多，整体趋势偏积极，少量逆位提示个别环节需要留意。"
    arcana_text = ""
    if total:
        if major_count == 0:
            arcana_text = "小阿卡纳占多数，提示这次的课题更多落在具体日常与可操作的事务上。"
        elif major_count * 2 > total:
            arcana_text = "大阿卡纳占多数，说明这件事可能涉及比较重要的阶段课题或内在转变。"
        else:
            arcana_text = "大小阿卡纳搭配出现，既有现实层面的具体因素，也有更深一层的成长含义。"
    overview.append(
        f"本次牌阵为「{spread_name}」，共 {total} 张牌，其中正位 {total - reversed_count} 张、"
        f"逆位 {reversed_count} 张，大阿卡纳 {major_count} 张、小阿卡纳 {total - major_count} 张。"
        f"{orientation_text}{arcana_text}"
    )

    suit_advice = ""
    if suits:
        top_count = max(suits.values())
        top_suits = [name for name, count in suits.items() if count == top_count]
        parts = []
        for name in top_suits:
            meta = SUIT_THEME.get(name)
            if meta:
                parts.append(f"「{name}」共 {suits[name]} 张，主题与{meta['theme']}有关")
        if parts:
            overview.append("小阿卡纳中" + "；".join(parts) + "。")
        first_meta = SUIT_THEME.get(top_suits[0])
        if first_meta:
            suit_advice = first_meta["advice"]
    else:
        suit_advice = "这件事可能触及更深的成长课题，给自己留一点沉淀和复盘的时间。"

    overview.extend(_focus_overview(focus, question))
    question_text = _question_paragraph(question)
    if question_text:
        overview.append(question_text)

    details: list[dict[str, Any]] = []
    for card in cards:
        position = _clean(card.get("position")) or "牌位"
        name_cn = _clean(card.get("nameCn")) or "未知牌"
        reversed_flag = card.get("orientation") == "reversed"
        orientation_text = _clean(card.get("orientationText")) or ("逆位" if reversed_flag else "正位")
        keyword = _clean(card.get("keywords") or card.get("keyword"))
        meaning = _clean_meaning(card.get("meaning"))
        lines: list[str] = []
        hint = POSITION_HINTS.get(position)
        if hint:
            lines.append(hint)
        if keyword:
            lines.append(f"关键词：{keyword}。")
        if meaning:
            lines.append(f"牌意：{meaning}")
        if reversed_flag:
            lines.append("这张牌以逆位出现，提示相关能量可能受阻、内化或需要换个角度处理，宜先放慢并检视现状。")
        details.append({"title": f"{position} · {name_cn}（{orientation_text}）", "lines": lines})

    if tone == "gentle":
        base_advice = "先放慢节奏，找出最影响你的一个具体问题，再决定下一步。"
    elif tone == "open":
        base_advice = "顺着当前的积极势头，尽快把关键的一步落实到行动上。"
    else:
        base_advice = "稳中求进，先推进最有把握的一件事，再观察变化。"
    advice = [base_advice, suit_advice]
    advice.extend(FOCUS[focus]["advice"][:2])
    if age_info.get("group") == "under18":
        advice.append("遇到拿不准的事，多和信任的家人或老师聊聊。")
    advice = _dedupe(advice)[:4]

    age_lens = _age_lens(age_info, focus, tone)
    return overview, details, age_lens, advice, tone


# ---------------- 占星术（本命盘） ----------------


def _element_sentence(elements: dict[str, Any]) -> tuple[str, str, str | None]:
    valid = {name: int(elements.get(name) or 0) for name in ("火象", "土象", "风象", "水象")}
    dominant = max(valid, key=valid.get)
    missing = next((name for name in ("火象", "土象", "风象", "水象") if valid[name] == 0), None)
    parts = "、".join(f"{name} {count}" for name, count in valid.items())
    sentence = f"元素分布为：{parts}。其中{dominant}能量最突出，常与{ELEMENT_TRAITS[dominant]}有关。"
    if missing:
        sentence += f"{missing}元素暂时没有行星落入，相关特质可能需要你有意识地练习。"
    return sentence, dominant, missing


def _build_astrology(
    result: dict[str, Any], question: str | None, focus: str
) -> tuple[dict[str, Any], list[str], list[dict[str, Any]], list[str], list[str], str]:
    birth = result.get("birth") or {}
    age = _age_from_birth(birth.get("birthDate"))
    age_info = _age_info_birth(age)

    planets = [p for p in (result.get("planets") or []) if isinstance(p, dict)]
    by_code = {p.get("code"): p for p in planets}
    sun = by_code.get("sun")
    moon = by_code.get("moon")
    asc = (result.get("angles") or {}).get("asc") or {}
    asc_sign = asc.get("sign") or {}
    sun_sign = ((sun or {}).get("sign") or {}).get("name", "")
    moon_sign = ((moon or {}).get("sign") or {}).get("name", "")
    asc_name = asc_sign.get("name", "")

    aspects = [a for a in (result.get("aspects") or []) if isinstance(a, dict)]
    harmonious = sum(1 for a in aspects if a.get("nature") == "和谐")
    challenging = sum(1 for a in aspects if a.get("nature") == "挑战")
    sorted_aspects = sorted(aspects, key=lambda a: float(a.get("orb") or 99))
    if challenging > harmonious and challenging >= 2:
        tone = "gentle"
    elif harmonious > challenging:
        tone = "open"
    else:
        tone = "balanced"

    overview: list[str] = []
    overview.append(
        f"你的太阳落在{sun_sign or '未知星座'}，月亮在{moon_sign or '未知星座'}，上升{asc_name or '未知星座'}。"
        "这组配置是性格底色：太阳对应自我核心，月亮对应情绪需求，上升是你给外界的第一印象。"
    )
    element_text, dominant_element, missing_element = _element_sentence(result.get("elements") or {})
    modalities = result.get("modalities") or {}
    valid_modalities = {name: int(modalities.get(name) or 0) for name in ("基本宫", "固定宫", "变动宫")}
    dominant_modality = max(valid_modalities, key=valid_modalities.get)
    modality_text = "、".join(f"{name} {count}" for name, count in valid_modalities.items())
    overview.append(
        f"{element_text}模式分布为：{modality_text}，{dominant_modality}特质较明显，常与{MODALITY_TRAITS[dominant_modality]}有关。"
    )
    if aspects:
        top_titles = [
            f"{_clean(a.get('point1Name'))}与{_clean(a.get('point2Name'))}呈{_clean(a.get('aspectName'))}"
            for a in sorted_aspects[:3]
        ]
        overview.append(
            f"主要相位中和谐相位 {harmonious} 个、挑战相位 {challenging} 个；较紧密的相位有："
            + "；".join(top_titles)
            + "。和谐相位带来顺手的支持，挑战相位则提示需要练习和磨合的地方。"
        )
    else:
        overview.append("盘面暂未发现主要相位，整体张力较小，个人节奏相对容易保持稳定。")

    overview.append(FOCUS[focus]["lens"])
    focus_planets = [by_code[c] for c in FOCUS_PLANETS.get(focus, []) if c in by_code]
    focus_note_parts = []
    for planet in focus_planets[:2]:
        p_sign = (planet.get("sign") or {}).get("name", "")
        focus_note_parts.append(
            f"{_clean(planet.get('name'))}落在{p_sign}、第{planet.get('house')}宫（{_clean(planet.get('houseName'))}）"
        )
    focus_houses = FOCUS_HOUSES.get(focus, [])
    if focus_note_parts:
        overview.append(
            f"放在「{FOCUS[focus]['label']}」主题下看，可重点参考："
            + "；".join(focus_note_parts)
            + f"。同时可留意第{'、'.join(str(h) for h in focus_houses)}宫相关的领域。"
        )
    detected = _detect_focus(question)
    if focus == "general" and detected:
        label = FOCUS[detected]["label"]
        overview.append(f"你提出的问题更接近「{label}」方向，可点击上方「{label}」标签查看更聚焦的解读。")
    question_text = _question_paragraph(question)
    if question_text:
        overview.append(question_text)

    details: list[dict[str, Any]] = []
    big_three_lines: list[str] = []
    if sun:
        big_three_lines.append(
            f"太阳{_clean((sun.get('sign') or {}).get('name'))}：{_clean(sun.get('interpretation'))}"
        )
    if moon:
        big_three_lines.append(
            f"月亮{_clean((moon.get('sign') or {}).get('name'))}：{_clean(moon.get('interpretation'))}"
        )
    if asc:
        asc_element = asc_sign.get("element", "")
        big_three_lines.append(
            f"上升{asc_name}：你在外界面前的第一反应与处事风格常带有{asc_name}的特质"
            + (f"，并与{ELEMENT_TRAITS[asc_element]}有关" if asc_element in ELEMENT_TRAITS else "")
            + "，这是他人认识你的入口，也会随成长逐渐融合。"
        )
    if big_three_lines:
        details.append({"title": "日月升：核心性格底色", "lines": big_three_lines})

    if sorted_aspects:
        aspect_lines = []
        for aspect in sorted_aspects[:5]:
            aspect_lines.append(
                f"{_clean(aspect.get('point1Name'))} {_clean(aspect.get('symbol'))} {_clean(aspect.get('point2Name'))}"
                f"（{_clean(aspect.get('aspectName'))} · {_clean(aspect.get('nature'))} · "
                f"容许度 {aspect.get('orb')}°）："
                f"{_clean(aspect.get('description'))}"
            )
        details.append({"title": "主要相位：互动与张力", "lines": aspect_lines})
    else:
        details.append({"title": "主要相位：互动与张力", "lines": ["暂未发现主要相位，盘面整体较为平顺。"]})

    house_count: dict[int, int] = {}
    house_planets: dict[int, list[str]] = {}
    for planet in planets:
        if planet.get("code") == "north_node":
            continue
        house_no = planet.get("house")
        if not isinstance(house_no, int):
            continue
        house_count[house_no] = house_count.get(house_no, 0) + 1
        house_planets.setdefault(house_no, []).append(_clean(planet.get("name")))
    house_meta = {
        int(h.get("house")): h
        for h in (result.get("houses") or [])
        if isinstance(h, dict) and isinstance(h.get("house"), int)
    }
    house_lines: list[str] = []
    if house_count:
        top_count = max(house_count.values())
        top_houses = sorted(h for h, count in house_count.items() if count == top_count)
        for house_no in top_houses:
            meta = house_meta.get(house_no, {})
            names = "、".join(house_planets.get(house_no, []))
            house_lines.append(
                f"第{house_no}宫（{_clean(meta.get('name')) or '宫位'}）聚集了 {top_count} 颗行星（{names}），"
                f"是星盘中较需要留意的生活领域"
                + (f"，主题与{_clean(meta.get('keywords'))}有关。" if meta.get("keywords") else "。")
            )
    for house_no in focus_houses:
        meta = house_meta.get(house_no)
        if meta and house_count.get(house_no, 0) == 0:
            house_lines.append(
                f"与「{FOCUS[focus]['label']}」相关的第{house_no}宫（{_clean(meta.get('name'))}）没有行星落入，"
                "相关领域需要你更主动地去经营。"
            )
    if not house_lines:
        house_lines.append("各宫位行星分布较均匀，没有特别集中的单一领域。")
    details.append({"title": "宫位重点：能量落在哪里", "lines": house_lines})

    element_lines = [
        f"元素分布：火象 {int((result.get('elements') or {}).get('火象') or 0)}、"
        f"土象 {int((result.get('elements') or {}).get('土象') or 0)}、"
        f"风象 {int((result.get('elements') or {}).get('风象') or 0)}、"
        f"水象 {int((result.get('elements') or {}).get('水象') or 0)}。"
        f"主导元素为{dominant_element}，常与{ELEMENT_TRAITS[dominant_element]}有关。",
        f"模式分布：基本宫 {valid_modalities['基本宫']}、固定宫 {valid_modalities['固定宫']}、"
        f"变动宫 {valid_modalities['变动宫']}。"
        f"主导模式为{dominant_modality}，常与{MODALITY_TRAITS[dominant_modality]}有关。",
    ]
    if missing_element:
        element_lines.append(f"{missing_element}元素缺失，可以有意识地补充：{ELEMENT_PRACTICE[missing_element]}")
    details.append({"title": "元素与模式：你的能量配比", "lines": element_lines})

    if tone == "gentle":
        base_advice = "近期若感到拉扯，先把节奏放慢，优先处理最实际的一件事。"
    elif tone == "open":
        base_advice = "盘面和谐能量较多，可以更主动地推进想做的事，同时保持沟通。"
    else:
        base_advice = "优势与挑战并存，稳住节奏、边走边调整会更适合你。"
    advice = [base_advice, ELEMENT_ADVICE[dominant_element]]
    if missing_element:
        advice.append(f"有意识地补充{missing_element}能量：{ELEMENT_PRACTICE[missing_element]}")
    advice.extend(FOCUS[focus]["advice"][:2])
    if age_info.get("group") == "under18":
        advice.append("遇到拿不准的事，多和信任的家人或老师聊聊。")
    advice = _dedupe(advice)[:4]

    age_lens = _age_lens(age_info, focus, tone)
    return age_info, overview, details, age_lens, advice, tone


# ---------------- 占星术（双人合盘） ----------------


def _synastry_element_sentence(person_a: dict[str, Any], person_b: dict[str, Any]) -> str:
    elem_a_map = person_a.get("elements") or {}
    elem_b_map = person_b.get("elements") or {}
    elem_a = max(("火象", "土象", "风象", "水象"), key=lambda n: int(elem_a_map.get(n) or 0))
    elem_b = max(("火象", "土象", "风象", "水象"), key=lambda n: int(elem_b_map.get(n) or 0))
    if elem_a == elem_b:
        return (
            f"两人的主导元素相同（{elem_a}），节奏和表达方式容易互相理解，"
            "也可能放大同类盲点，需要留意彼此都需要成长的空间。"
        )
    if frozenset({elem_a, elem_b}) in {frozenset({"火象", "风象"}), frozenset({"土象", "水象"})}:
        return f"两人的主导元素（A {elem_a}、B {elem_b}）属于互补组合，容易互相吸引，也能从对方身上看到不同的视角。"
    return (
        f"两人的主导元素（A {elem_a}、B {elem_b}）差异较大，"
        "相处中需要更多耐心去理解对方的方式，把差异当作了解彼此的入口。"
    )


def _build_synastry(
    result: dict[str, Any], question: str | None, focus: str
) -> tuple[dict[str, Any], list[str], list[dict[str, Any]], list[str], list[str], str]:
    person_a = result.get("personA") or {}
    person_b = result.get("personB") or {}
    age_a = _age_from_birth((person_a.get("birth") or {}).get("birthDate"))
    age_b = _age_from_birth((person_b.get("birth") or {}).get("birthDate"))
    age_info = _age_info_people(age_a, age_b)

    score = int(result.get("score") or 0)
    score_level = _clean(result.get("scoreLevel"))
    if score >= 75:
        tone = "open"
    elif score >= 55:
        tone = "balanced"
    else:
        tone = "gentle"

    big_a = person_a.get("bigThree") or {}
    big_b = person_b.get("bigThree") or {}

    def _big_three(big: dict[str, Any]) -> str:
        sun = (big.get("sun") or {}).get("sign", "") or "未知"
        moon = (big.get("moon") or {}).get("sign", "") or "未知"
        asc = (big.get("asc") or {}).get("sign", "") or "未知"
        return f"太阳{sun}、月亮{moon}、上升{asc}"

    overview: list[str] = []
    overview.append(
        f"A：{_big_three(big_a)}；B：{_big_three(big_b)}。"
        f"合盘互动指数 {score} 分（{score_level or '参考分'}）。"
        "这个分数只反映盘面互动倾向，不代表关系好坏或最终结局。"
    )
    overview.append(_synastry_element_sentence(person_a, person_b))

    aspects = [a for a in (result.get("aspects") or []) if isinstance(a, dict)]
    harmonious_aspects = [a for a in aspects if a.get("nature") == "和谐"]
    challenging_aspects = [a for a in aspects if a.get("nature") == "挑战"]
    if aspects:
        overview.append(
            f"合盘相位中和谐相位 {len(harmonious_aspects)} 个、挑战相位 {len(challenging_aspects)} 个。"
            "和谐相位让相处更顺手，挑战相位则提示两个人需要磨合与协商的地方。"
        )
    else:
        overview.append("合盘中没有明显的相位互动，关系质量更多取决于日常的沟通与经营。")

    if focus == "general":
        overview.append(SYNASTRY_GENERAL_LENS)
    else:
        overview.append(FOCUS[focus]["lens"])
    detected = _detect_focus(question)
    if focus == "general" and detected:
        label = FOCUS[detected]["label"]
        overview.append(f"你提出的问题更接近「{label}」方向，可点击上方「{label}」标签查看更聚焦的解读。")
    question_text = _question_paragraph(question)
    if question_text:
        overview.append(question_text)

    details: list[dict[str, Any]] = []
    side_lines = []
    for name, big, person in (("A", big_a, person_a), ("B", big_b, person_b)):
        sun = big.get("sun") or {}
        moon = big.get("moon") or {}
        asc = big.get("asc") or {}
        side_lines.append(
            f"{name}：太阳{sun.get('sign', '')}（{sun.get('element', '')}）、月亮{moon.get('sign', '')}"
            f"（{moon.get('element', '')}）、上升{asc.get('sign', '')}（{asc.get('element', '')}）。"
            + (
                f"出生地：{_clean((person.get('birth') or {}).get('cityName'))}。"
                if (person.get("birth") or {}).get("cityName")
                else ""
            )
        )
    details.append({"title": "双方核心配置", "lines": side_lines})

    if harmonious_aspects:
        lines = []
        for aspect in sorted(harmonious_aspects, key=lambda a: float(a.get("orb") or 99))[:4]:
            lines.append(
                f"{_clean(aspect.get('point1Name'))}与{_clean(aspect.get('point2Name'))}呈"
                f"{_clean(aspect.get('aspectName'))}（容许度 {aspect.get('orb')}°）："
                f"{_clean(aspect.get('description'))}"
            )
        details.append({"title": "和谐相位：关系的加分项", "lines": lines})
    else:
        details.append(
            {"title": "和谐相位：关系的加分项", "lines": ["暂未发现明显的和谐相位，默契更多需要靠日常相处培养。"]}
        )

    if challenging_aspects:
        lines = []
        for aspect in sorted(challenging_aspects, key=lambda a: float(a.get("orb") or 99))[:4]:
            lines.append(
                f"{_clean(aspect.get('point1Name'))}与{_clean(aspect.get('point2Name'))}呈"
                f"{_clean(aspect.get('aspectName'))}（容许度 {aspect.get('orb')}°）："
                f"{_clean(aspect.get('description'))}"
            )
        details.append({"title": "挑战相位：需要磨合的地方", "lines": lines})
    else:
        details.append(
            {"title": "挑战相位：需要磨合的地方", "lines": ["挑战相位较少，相处中大的摩擦点不多，但仍要重视日常沟通。"]}
        )

    result_advice = _clean(result.get("advice"))
    if result_advice:
        details.append({"title": "合盘建议", "lines": [result_advice]})

    advice: list[str] = []
    if result_advice:
        advice.append(result_advice)
    if tone == "open":
        advice.append("多制造共同体验，把默契落到日常的陪伴与回应里。")
    elif tone == "gentle":
        advice.append("重要议题提前约时间沟通，避免在情绪上头时争对错。")
    else:
        advice.append("有分歧时先确认彼此的感受，再讨论解决办法。")
    advice_focus = focus if focus != "general" else "love"
    advice.extend(FOCUS[advice_focus]["advice"][:2])
    people_groups = [p.get("group") for p in age_info.get("people") or []]
    if "under18" in people_groups:
        advice.append("涉及未成年人的感情与关系，请以尊重、边界和自我保护为前提，遇到困扰可向信任的成年人求助。")
    advice = _dedupe(advice)[:4]

    focus_for_lens = focus if focus != "general" else "love"
    age_lens = _age_lens(age_info, focus_for_lens, tone)
    return age_info, overview, details, age_lens, advice, tone


# ---------------- 周易 ----------------


def _build_iching(
    result: dict[str, Any], question: str | None, focus: str, age_info: dict[str, Any]
) -> tuple[list[str], list[dict[str, Any]], list[str], list[str], str]:
    original = result.get("original") or {}
    changed = result.get("changed") if isinstance(result.get("changed"), dict) else None
    moving_lines = [int(x) for x in (result.get("movingLines") or []) if isinstance(x, int) or str(x).isdigit()]
    method_text = _clean(result.get("methodText")) or "起卦"
    moving_text = "、".join(str(x) for x in moving_lines)

    if len(moving_lines) >= 3:
        tone = "gentle"
    elif moving_lines:
        tone = "open"
    else:
        tone = "balanced"

    overview: list[str] = []
    original_name = _clean(original.get("fullName")) or "本卦"
    original_keywords = _clean(original.get("keywords"))
    overview.append(
        f"本次采用{method_text}，得到本卦「{original_name}」"
        + (f"（关键词：{original_keywords}）" if original_keywords else "")
        + "。"
    )
    if changed:
        changed_name = _clean(changed.get("fullName")) or "变卦"
        changed_keywords = _clean(changed.get("keywords"))
        overview.append(
            f"卦中共有 {len(moving_lines)} 个动爻（第 {moving_text} 爻），变卦为「{changed_name}」"
            + (f"（关键词：{changed_keywords}）" if changed_keywords else "")
            + "。从本卦到变卦，主题可能由"
            + (f"「{original_keywords}」" if original_keywords else f"「{original_name}」")
            + "向"
            + (f"「{changed_keywords}」" if changed_keywords else f"「{changed_name}」")
            + "的方向过渡；这不是注定的结果，而是提醒你留意变化、及时调整做法。"
        )
    else:
        overview.append("本次没有动爻，本卦就是主要提示：局面相对稳定，更适合守住方向、稳步推进，不必急于求成。")

    iching_focus = ICHING_FOCUS[focus]
    origin_kw_short = _first_keywords(original.get("keywords")) or original_name
    if changed:
        changed_name = _clean(changed.get("fullName")) or "变卦"
        changed_kw_short = _first_keywords(changed.get("keywords")) or changed_name
    else:
        changed_name = ""
        changed_kw_short = ""
    focus_lines = [iching_focus["lens"], iching_focus["reflect"].format(kw=origin_kw_short)]
    if changed:
        focus_lines.append(iching_focus["changed_reflect"].format(ckw=changed_kw_short))
    focus_lines.append(iching_focus["moving"] if moving_lines else iching_focus["steady"])
    if iching_focus.get("caution"):
        focus_lines.append(iching_focus["caution"])

    focus_body = (
        f"【{FOCUS[focus]['label']}角度】"
        + iching_focus["lens"]
        + iching_focus["reflect"].format(kw=origin_kw_short)
        + (iching_focus["changed_reflect"].format(ckw=changed_kw_short) if changed else "")
        + (iching_focus["moving"] if moving_lines else iching_focus["steady"])
    )
    overview.append(focus_body)
    if iching_focus.get("caution"):
        overview.append(iching_focus["caution"])
    if focus == "general":
        detected = _detect_focus(question)
        if detected:
            label = FOCUS[detected]["label"]
            overview.append(f"你提出的问题更接近「{label}」方向，可点击上方「{label}」标签查看更聚焦的解读。")
    question_text = _question_paragraph(question)
    if question_text:
        overview.append(question_text)

    details: list[dict[str, Any]] = []
    original_lines = []
    if original_keywords:
        original_lines.append(f"关键词：{original_keywords}。")
    if _clean(original.get("interpretation")):
        original_lines.append(_clean(original.get("interpretation")))
    if _clean(original.get("advice")):
        original_lines.append(f"卦意建议：{_clean(original.get('advice'))}")
    original_symbol = _clean(original.get("symbol"))
    details.append(
        {
            "title": f"本卦 · {original_name}" + (f" {original_symbol}" if original_symbol else ""),
            "lines": original_lines,
        }
    )
    if changed:
        changed_lines = []
        if _clean(changed.get("keywords")):
            changed_lines.append(f"关键词：{_clean(changed.get('keywords'))}。")
        if _clean(changed.get("interpretation")):
            changed_lines.append(_clean(changed.get("interpretation")))
        if _clean(changed.get("advice")):
            changed_lines.append(f"卦意建议：{_clean(changed.get('advice'))}")
        details.append(
            {
                "title": f"变卦 · {_clean(changed.get('fullName'))}"
                f"{(' ' + _clean(changed.get('symbol'))) if changed.get('symbol') else ''}",
                "lines": changed_lines,
            }
        )
    details.append({"title": f"关注方向 · {FOCUS[focus]['label']}", "lines": focus_lines})
    moving_hint_lines = []
    if moving_lines:
        for pos in moving_lines:
            if pos in LINE_POSITION_TIPS:
                moving_hint_lines.append(LINE_POSITION_TIPS[pos])
        if len(moving_lines) >= 3:
            moving_hint_lines.append(
                "动爻较多，说明当前变化因素复杂，不必执着单一细节，多看整体趋势并给自己留出调整空间。"
            )
        else:
            moving_hint_lines.append("动爻提示事情的关键变化点，可结合对应阶段的位置来观察进展。")
    else:
        moving_hint_lines.append("本次无动爻，以本卦卦意为主，宜守成、按部就班。")
    details.append({"title": "动爻提示", "lines": moving_hint_lines})
    details.append(
        {
            "title": "起卦信息",
            "lines": [
                f"起卦方式：{method_text}",
                f"所问之事：{_clean(question) if _clean(question) else '未填写具体问题'}",
            ],
        }
    )

    advice: list[str] = []
    advice.extend(FOCUS[focus]["advice"][:2])
    if _clean(original.get("advice")):
        advice.append(_clean(original.get("advice")))
    if changed and _clean(changed.get("advice")):
        advice.append(_clean(changed.get("advice")))
    if age_info.get("group") == "under18":
        advice.append("遇到拿不准的事，多和信任的家人或老师聊聊。")
    advice = _dedupe(advice)[:5]

    age_lens = _age_lens(age_info, focus, tone)
    return overview, details, age_lens, advice, tone


# ---------------- 玄武解签 ----------------


def _fortune_tone(level: str) -> str:
    text = _clean(level)
    if "下" in text:
        return "gentle"
    if "中" in text:
        return "balanced"
    return "open"


def _build_fortune(
    result: dict[str, Any], question: str | None, focus: str, age_info: dict[str, Any]
) -> tuple[list[str], list[dict[str, Any]], list[str], list[str], str]:
    sign_no = result.get("signNo")
    title = _clean(result.get("title")) or "无题"
    level = _clean(result.get("level")) or "中签"
    story = _clean(result.get("story"))
    poem_lines = [_clean(line) for line in (result.get("poemLines") or []) if _clean(line)]
    if not poem_lines:
        poem_lines = [line.strip() for line in str(result.get("poem") or "").splitlines() if line.strip()]
    meaning = _clean(result.get("meaning"))
    sign_advice = _clean(result.get("advice"))
    keywords = _clean(result.get("keywords"))
    tone = _fortune_tone(level)
    kw_short = _first_keywords(keywords) or title

    overview: list[str] = []
    overview.append(
        f"你抽到的是第 {sign_no} 签「{title}」，签等为「{level}」" + (f"，典故：{story}。" if story else "。")
    )
    if poem_lines:
        overview.append("签诗：" + "，".join(poem_lines) + "。")
    if meaning:
        overview.append(f"解曰：{meaning}" + (f" 断曰：{sign_advice}" if sign_advice else ""))
    overview.append(FOCUS[focus]["lens"])
    overview.append(FORTUNE_FOCUS_READ[focus].format(kw=kw_short))
    overview.append(FORTUNE_LEVEL_TIPS[tone])
    question_text = _question_paragraph(question)
    if question_text:
        overview.append(question_text)

    details: list[dict[str, Any]] = []
    poem_detail: list[str] = []
    if story:
        poem_detail.append(f"典故：{story}")
    poem_detail.extend(poem_lines)
    details.append({"title": f"签文 · 第{sign_no}签「{title}」（{level}）", "lines": poem_detail})
    if meaning or keywords:
        meaning_lines: list[str] = []
        if keywords:
            meaning_lines.append(f"关键词：{keywords}。")
        if meaning:
            meaning_lines.append(meaning)
        details.append({"title": "解曰", "lines": meaning_lines})
    if sign_advice:
        details.append({"title": "断曰与建议", "lines": [sign_advice]})
    focus_lines = [
        FOCUS[focus]["lens"],
        FORTUNE_FOCUS_READ[focus].format(kw=kw_short),
        FORTUNE_LEVEL_TIPS[tone],
    ]
    details.append({"title": f"关注方向 · {FOCUS[focus]['label']}", "lines": focus_lines})

    advice: list[str] = []
    advice.extend(FOCUS[focus]["advice"][:2])
    if sign_advice:
        advice.append(sign_advice)
    if age_info.get("group") == "under18":
        advice.append("遇到拿不准的事，多和信任的家人或老师聊聊。")
    advice = _dedupe(advice)[:4]
    age_lens = _age_lens(age_info, focus, tone)
    return overview, details, age_lens, advice, tone


# ---------------- 周公解梦 ----------------


def _dream_tone(luck_level: str) -> str:
    text = _clean(luck_level)
    if "多留意" in text:
        return "gentle"
    if "积极" in text:
        return "open"
    return "balanced"


def _build_dream(
    result: dict[str, Any], focus: str, age_info: dict[str, Any]
) -> tuple[list[str], list[dict[str, Any]], list[str], list[str], str]:
    dream_text = _clean(result.get("dreamText"))
    matched = [item for item in (result.get("matched") or []) if isinstance(item, dict) and _clean(item.get("keyword"))]
    symbols = [_clean(item.get("keyword")) for item in matched]
    luck_level = _clean(result.get("luckLevel")) or "待细品"
    summary = _clean(result.get("summary"))
    tone = _dream_tone(luck_level)

    overview: list[str] = []
    if dream_text:
        overview.append(f"你的梦境描述：「{dream_text}」")
    if matched:
        overview.append(
            summary or f"梦境中匹配到 {len(symbols)} 个梦象：{'、'.join(symbols)}，整体倾向「{luck_level}」。"
        )
    else:
        overview.append("梦境中没有匹配到常见梦象词条，下面从情绪与压力的角度做一个整体梳理。")
    overview.append("梦境常常是近期情绪、压力与记忆的整理，不必把吉凶当作现实预言；结合传统寓意与心理视角参考即可。")
    overview.append(FOCUS[focus]["lens"])
    overview.append(DREAM_FOCUS_READ[focus])
    overview.append(DREAM_LEVEL_TIPS[tone])

    details: list[dict[str, Any]] = []
    for item in matched:
        keyword = _clean(item.get("keyword"))
        lines: list[str] = []
        traditional = _clean(item.get("traditional"))
        psychology = _clean(item.get("psychology"))
        advice_text = _clean(item.get("advice"))
        if traditional:
            lines.append(f"传统解梦：{traditional}")
        if psychology:
            lines.append(f"心理视角：{psychology}")
        if advice_text:
            lines.append(f"温馨提醒：{advice_text}")
        if lines:
            details.append(
                {
                    "title": f"{_clean(item.get('title')) or ('梦见' + keyword)} · {_clean(item.get('luck')) or '平'}",
                    "lines": lines,
                }
            )
    focus_lines = [
        FOCUS[focus]["lens"],
        DREAM_FOCUS_READ[focus],
        DREAM_LEVEL_TIPS[tone],
    ]
    details.append({"title": f"关注方向 · {FOCUS[focus]['label']}", "lines": focus_lines})

    advice: list[str] = []
    advice.extend(FOCUS[focus]["advice"][:2])
    for item in matched[:2]:
        item_advice = _clean(item.get("advice"))
        if item_advice:
            advice.append(item_advice)
    if age_info.get("group") == "under18":
        advice.append("如果梦让你感到害怕或困扰，可以和信任的家人、老师聊聊。")
    advice = _dedupe(advice)[:4]
    age_lens = _age_lens(age_info, focus, tone)
    return overview, details, age_lens, advice, tone


# ---------------- 入口 ----------------


async def interpret_record(session: AsyncSession, user: User, payload: DivinationInterpretRequest) -> dict[str, Any]:
    try:
        record_id = int(payload.recordId)
    except (TypeError, ValueError) as exc:
        raise AppError(40401, "记录不存在") from exc

    record = (
        await session.execute(
            select(DivinationRecord).where(
                DivinationRecord.id == record_id,
                DivinationRecord.user_id == user.id,
            )
        )
    ).scalar_one_or_none()
    if record is None:
        raise AppError(40401, "记录不存在")

    result = record.result_json if isinstance(record.result_json, dict) else {}
    question = (record.question or result.get("question") or "").strip() or None
    focus = payload.focus
    category_text = "占星术"

    if record.category == "tarot":
        age_info = _age_info_selected(payload.ageGroup)
        overview, details, age_lens, advice, tone = _build_tarot(result, question, focus, age_info)
        category_text = "塔罗牌"
    elif record.category == "astrology" and result.get("kind") == "synastry":
        age_info, overview, details, age_lens, advice, tone = _build_synastry(result, question, focus)
        category_text = "占星术 · 双人合盘"
    elif record.category == "astrology":
        age_info, overview, details, age_lens, advice, tone = _build_astrology(result, question, focus)
        category_text = "占星术"
    elif record.category == "iching":
        age_info = _age_info_selected(payload.ageGroup)
        overview, details, age_lens, advice, tone = _build_iching(result, question, focus, age_info)
        category_text = "周易"
    elif record.category == "fortune":
        age_info = _age_info_selected(payload.ageGroup)
        overview, details, age_lens, advice, tone = _build_fortune(result, question, focus, age_info)
        category_text = "玄武解签"
    elif record.category == "dream":
        age_info = _age_info_selected(payload.ageGroup)
        overview, details, age_lens, advice, tone = _build_dream(result, focus, age_info)
        category_text = "周公解梦"
    else:
        raise AppError(40003, "暂不支持该类型解读")

    return {
        "recordId": str(record.id),
        "category": record.category,
        "categoryText": category_text,
        "kind": result.get("kind") or "",
        "title": record.title,
        "question": question,
        "focus": focus,
        "focusText": FOCUS[focus]["label"],
        "age": age_info,
        "tone": tone,
        "overview": overview,
        "details": details,
        "ageLens": age_lens,
        "advice": advice,
        "disclaimer": DISCLAIMER,
    }
