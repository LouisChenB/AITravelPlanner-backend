from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AI Travel Planner API"
    app_version: str = "0.1.0"
    api_prefix: str = "/api/v1"
    log_level: str = "INFO"
    log_format: str = "text"
    log_file_path: str | None = "logs/app.log"
    allowed_origins: str = ""
    disable_auth: bool = False

    auth_token_ttl_seconds: int = 86400
    auth_user_cache_ttl_seconds: float = 5.0

    supabase_url: str | None = None
    supabase_anon_key: str | None = None
    supabase_service_role_key: str | None = None
    supabase_storage_bucket: str = "travel-exports"

    kimi_api_key: str | None = None
    kimi_base_url: str = "https://api.moonshot.cn/v1"
    kimi_model: str = "moonshot-v1-32k"
    kimi_timeout_seconds: float = 45.0

    llm_provider: str = "kimi"
    qwen_api_key: str | None = None
    qwen_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    qwen_model: str = "qwen-max"
    qwen_timeout_seconds: float = 45.0

    amap_api_key: str | None = None
    amap_base_url: str = "https://restapi.amap.com"

    iflytek_app_id: str | None = None
    iflytek_api_key: str | None = None
    iflytek_api_secret: str | None = None
    iflytek_iat_url: str = "wss://iat-api.xfyun.cn/v2/iat"
    iflytek_iat_timeout_seconds: float = 30.0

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
        values = [self.supabase_url, self.supabase_anon_key, self.supabase_service_role_key]
        return all(values)

    @property
    def kimi_configured(self) -> bool:
        return bool(self.kimi_api_key)

    @property
    def llm_configured(self) -> bool:
        if self.llm_provider.lower() == "qwen":
            return bool(self.qwen_api_key)
        return bool(self.kimi_api_key)

    @property
    def llm_api_key(self) -> str | None:
        if self.llm_provider.lower() == "qwen":
            return self.qwen_api_key
        return self.kimi_api_key

    @property
    def llm_base_url(self) -> str:
        if self.llm_provider.lower() == "qwen":
            return self.qwen_base_url
        return self.kimi_base_url

    @property
    def llm_model(self) -> str:
        if self.llm_provider.lower() == "qwen":
            return self.qwen_model
        return self.kimi_model

    @property
    def llm_timeout_seconds(self) -> float:
        if self.llm_provider.lower() == "qwen":
            return self.qwen_timeout_seconds
        return self.kimi_timeout_seconds

    @property
    def amap_configured(self) -> bool:
        return bool(self.amap_api_key)

    @property
    def iflytek_configured(self) -> bool:
        values = [self.iflytek_app_id, self.iflytek_api_key, self.iflytek_api_secret]
        return all(values)


@lru_cache
def get_settings() -> Settings:
    return Settings()
