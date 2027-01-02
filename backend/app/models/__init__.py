from app.db.base import Base
from app.models.activity import Activity, ActivitySession, ActivityStaff
from app.models.admin import AdminUser, Permission, Role
from app.models.blacklist import BlacklistEntry
from app.models.buzzer import (
    BuzzerAnswer,
    BuzzerChannel,
    BuzzerDestroyConfirm,
    BuzzerMember,
    BuzzerParticipation,
    BuzzerRound,
)
from app.models.category import Category
from app.models.content import Banner, Notice
from app.models.divination import (
    AstroAspect,
    AstroHouse,
    AstroPlanet,
    AstroSign,
    DivinationCulture,
    DivinationRecord,
    DreamEntry,
    FortuneSign,
    IChingHexagram,
    TarotCard,
    TarotSpread,
)
from app.models.english import EnglishPassage, EnglishQuestion, EnglishVocab
from app.models.form import Form, FormField
from app.models.lottery import LotteryDraw
from app.models.payment import PaymentOrder
from app.models.personality import PersonalityQuestion, PersonalityResult, PersonalityType
from app.models.registration import AuditRecord, CheckIn, Registration
from app.models.relay import RelayEntry, RelayProject
from app.models.script import (
    Script,
    ScriptAct,
    ScriptCharacter,
    ScriptCharacterAct,
    ScriptClue,
    ScriptEnding,
    ScriptRoom,
    ScriptRoomPlayer,
    ScriptRoomSearch,
    ScriptRoomTask,
    ScriptRoomVote,
    ScriptSoloAttempt,
    ScriptSoloClue,
    ScriptSoloQuestion,
    ScriptTask,
    ScriptVote,
)
from app.models.survey import Survey, SurveyAnswer, SurveyQuestion, SurveyResponse
from app.models.system import (
    MessageBatch,
    MessageSubscription,
    MessageTemplate,
    OperationLog,
    SubscribeMessage,
    SystemConfig,
)
from app.models.thinking import ThinkingTrainingRecord
from app.models.user import User

__all__ = [
    "Base",
    "AdminUser",
    "Role",
    "Permission",
    "BlacklistEntry",
    "Category",
    "BuzzerChannel",
    "BuzzerMember",
    "BuzzerRound",
    "BuzzerParticipation",
    "BuzzerAnswer",
    "BuzzerDestroyConfirm",
    "Banner",
    "Notice",
    "Activity",
    "ActivitySession",
    "ActivityStaff",
    "EnglishPassage",
    "EnglishQuestion",
    "EnglishVocab",
    "DivinationRecord",
    "DivinationCulture",
    "FortuneSign",
    "DreamEntry",
    "TarotCard",
    "TarotSpread",
    "AstroSign",
    "AstroPlanet",
    "AstroHouse",
    "AstroAspect",
    "IChingHexagram",
    "Form",
    "FormField",
    "LotteryDraw",
    "Registration",
    "AuditRecord",
    "CheckIn",
    "PaymentOrder",
    "OperationLog",
    "MessageTemplate",
    "MessageSubscription",
    "MessageBatch",
    "SubscribeMessage",
    "SystemConfig",
    "User",
    "Survey",
    "SurveyQuestion",
    "SurveyResponse",
    "SurveyAnswer",
    "RelayProject",
    "RelayEntry",
    "PersonalityQuestion",
    "PersonalityType",
    "PersonalityResult",
    "ThinkingTrainingRecord",
    "Script",
    "ScriptCharacter",
    "ScriptAct",
    "ScriptCharacterAct",
    "ScriptClue",
    "ScriptTask",
    "ScriptVote",
    "ScriptEnding",
    "ScriptSoloClue",
    "ScriptSoloQuestion",
    "ScriptSoloAttempt",
    "ScriptRoom",
    "ScriptRoomPlayer",
    "ScriptRoomSearch",
    "ScriptRoomTask",
    "ScriptRoomVote",
]
