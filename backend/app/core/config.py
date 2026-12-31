from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        # 容器内通过 compose 注入环境变量；本地开发可读 backend/.env 或项目根 .env
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Labour Activities API"
    app_version: str = "0.1.0"
    app_env: Literal["dev", "test", "prod"] = "dev"
    debug: bool = False
    log_level: str = "INFO"

    api_v1_prefix: str = "/api/v1"
    admin_api_prefix: str = "/admin/v1"

    database_url: str = (
        "mysql+aiomysql://app:app@127.0.0.1:3306/labour_activities?charset=utf8mb4"
    )
    db_echo: bool = False
    db_pool_size: int = 10
    db_max_overflow: int = 20

    jwt_secret: str = "dev-only-change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 120
    admin_token_expire_minutes: int = 480

    cors_origins: list[str] = Field(default_factory=lambda: ["*"])

    snowflake_worker_id: int = Field(default=1, ge=0, le=1023)

    # 本地上传目录；容器内相对工作目录为 /app/uploads
    upload_dir: str = "uploads"

    # 微信小程序登录/手机号
    wechat_appid: str = ""
    wechat_secret: str = ""
    wechat_api_timeout: int = 10
    wechat_remind_template_id: str = ""
    wechat_notice_template_id: str = ""
    wechat_subscribe_miniprogram_state: str = "formal"
    # 是否允许微信开发者工具 dev: 模拟登录（生产默认关闭，仅本地/内网调试时开启）
    dev_login_enabled: bool = False

    admin_init_username: str = "admin"
    admin_init_password: str | None = None
    admin_init_real_name: str = "超级管理员"

    @property
    def is_prod(self) -> bool:
        return self.app_env == "prod"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
