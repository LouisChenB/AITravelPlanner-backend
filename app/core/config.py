from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AI Travel Planner API"
    app_version: str = "0.1.0"
    app_env: str = "development"
    api_prefix: str = "/api/v1"
    log_level: str = "INFO"
    allowed_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    dev_auth_enabled: bool = False
    auth_username: str = "njuse"
    auth_password: str = "njuse-human-machine"
    auth_nickname: str = "NJUSE 旅行规划师"
    local_storage_dir: str = "/tmp/ai-travel-planner"

    supabase_url: str | None = None
    supabase_anon_key: str | None = None
    supabase_service_role_key: str | None = None
    supabase_jwt_secret: str | None = None
    supabase_storage_bucket: str = "travel-exports"

    kimi_api_key: str | None = None
    kimi_base_url: str = "https://api.moonshot.cn/v1"
    kimi_model: str = "moonshot-v1-32k"
    kimi_timeout_seconds: float = 45.0

    amap_api_key: str | None = None
    amap_base_url: str = "https://restapi.amap.com"

    iflytek_app_id: str | None = None
    iflytek_api_key: str | None = None
    iflytek_api_secret: str | None = None
    iflytek_asr_url: str = "https://iat-api.xfyun.cn/v2/iat"

    task_queue_provider: str = Field(default="inprocess", pattern="^(inprocess|celery)$")
    redis_url: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]

    @property
    def supabase_configured(self) -> bool:
        values = [self.supabase_url, self.supabase_anon_key]
        if not all(values):
            return False
        placeholders = ("your-project", "replace-me", "example")
        return not any(any(token in value for token in placeholders) for value in values if value)

    @property
    def supabase_service_key(self) -> str | None:
        return self.supabase_service_role_key or self.supabase_anon_key

    @property
    def kimi_configured(self) -> bool:
        return bool(self.kimi_api_key and "replace-me" not in self.kimi_api_key)

    @property
    def amap_configured(self) -> bool:
        return bool(self.amap_api_key and "replace-me" not in self.amap_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
