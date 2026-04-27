from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class BotSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    telegram_bot_token: str = ""
    telegram_admin_user_ids: str = ""
    backend_url: str = "http://backend:8000"
    admin_api_token: str = ""

    @property
    def admin_ids(self) -> set[int]:
        if not self.telegram_admin_user_ids:
            return set()
        return {int(x) for x in self.telegram_admin_user_ids.split(",") if x.strip()}


bot_settings = BotSettings()
