from __future__ import annotations

from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

AIMode = Literal["free", "paid", "auto"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Backend
    backend_host: str = "0.0.0.0"
    backend_port: int = 8000
    log_level: str = "INFO"
    secret_key: str = "change-me-in-production"
    # Admin token gates write endpoints (generate, scrape, mode switch).
    # If empty, write endpoints are open (dev mode).
    admin_api_token: str = ""

    # Database
    database_url: str = Field(
        default="postgresql+psycopg://contentforge:contentforge@localhost:5432/contentforge"
    )

    # AI providers
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    groq_api_key: str = ""
    cerebras_api_key: str = ""
    gemini_api_key: str = ""
    custom_openai_base_url: str = ""
    custom_openai_api_key: str = ""
    custom_openai_model: str = ""
    ai_mode: AIMode = "auto"

    # Telegram
    telegram_bot_token: str = ""
    telegram_admin_user_ids: str = ""

    # External integrations
    newsapi_key: str = ""
    google_news_api_key: str = ""
    # Etsy v3 API. Access token + shop ID required for real calls;
    # otherwise EtsyPublisher falls back to dry-run.
    etsy_api_key: str = ""
    etsy_api_secret: str = ""
    etsy_access_token: str = ""
    etsy_shop_id: str = ""
    # WordPress REST API (self-hosted). App Password, не обычный пароль!
    # См. https://wordpress.org/documentation/article/application-passwords/
    wordpress_url: str = ""
    wordpress_username: str = ""
    wordpress_app_password: str = ""

    # Gumroad v2 API. Access token from https://gumroad.com/settings/advanced
    # Works from Russia (payouts via Payoneer/Wise). 10% fee on sales.
    gumroad_access_token: str = ""

    # Payhip v2 API. API key from https://payhip.com/dashboard/api
    # 5% fee. Accepts Russian sellers.
    payhip_api_key: str = ""

    # Digiseller XML API for Russian/CIS market.
    # https://my.digiseller.com/inside/api_keys.asp
    digiseller_api_key: str = ""
    digiseller_seller_id: str = ""

    # Dev.to cross-posting for articles (tech/business niche).
    # https://dev.to/settings/extensions
    devto_api_key: str = ""

    # Hashnode cross-posting for technical articles.
    # Personal access token from https://hashnode.com/settings/developer
    # Publication ID from Dashboard → publication settings URL.
    hashnode_api_key: str = ""
    hashnode_publication_id: str = ""

    # Ghost blog (self-hosted) — alternative to WordPress, API-first CMS.
    # Content API key from Admin → Integrations → «Add custom integration».
    ghost_url: str = ""
    ghost_admin_api_key: str = ""

    # Telegram channel auto-posting. Bot must be admin of the channel.
    # Chat ID starts with -100... (get via @getidsbot).
    telegram_channel_id: str = ""

    # Telegra.ph — anonymous publishing, no registration.
    # Token auto-created once on first use and cached in DB? For now,
    # we accept a pre-created token: https://telegra.ph/api#createAccount
    telegraph_access_token: str = ""
    telegraph_author_name: str = "ContentForge"

    # VK (ВКонтакте) wall posting. Access token with wall+groups scopes
    # from https://vkhost.github.io/ or official OAuth flow.
    # OWNER_ID: negative for group (e.g. -12345), positive for user page.
    vk_access_token: str = ""
    vk_owner_id: str = ""
    vk_api_version: str = "5.199"

    # Notion — publish articles as database pages (staging / knowledge base).
    # Integration token: https://www.notion.so/my-integrations
    # Database ID: 32-char hex from the DB URL, after /, before ?v=...
    notion_api_key: str = ""
    notion_database_id: str = ""

    # Medium: public posting API deprecated in 2024; cross-posting via RSS
    # import only. Left out intentionally.

    # Storage
    s3_endpoint: str = ""
    s3_bucket: str = ""
    s3_region: str = "auto"
    s3_access_key: str = ""
    s3_secret_key: str = ""
    s3_public_base_url: str = ""  # used to build public URLs for objects (e.g. CDN front)
    storage_local_dir: str = "storage"
    storage_public_base_url: str = "/static"  # if local backend, pages serve from here

    # Stripe billing — `stripe_price_id` is the recurring price ID for the paid plan.
    # Webhook secret is the `whsec_…` shown in Stripe Dashboard for the endpoint.
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    stripe_price_id: str = ""
    # Where the dashboard runs (used to build Stripe success/cancel return URLs).
    frontend_url: str = "http://localhost:3000"
    # Free-plan generation cap. None / 0 means unlimited.
    free_plan_generation_quota: int = 30

    # Auto-generation scheduler.
    # When true, the daily article/product cron jobs actually call the AI engine.
    # Default false so the scheduler doesn't burn API credits unsupervised.
    auto_generate_enabled: bool = False
    # How many fresh articles per niche the cron job creates per run.
    auto_generate_articles_per_niche: int = 1
    # How often (hours) the same niche can be re-generated for. Prevents flooding.
    auto_generate_min_gap_hours: int = 18

    # -------------- AI-content detection pre-check --------------
    # Before publishing to platforms that actively ban AI content (Advego,
    # Etxt, TextBroker, iWriter etc.), call an external detector to make
    # sure the generated text still reads as human. If the score exceeds
    # ai_detection_max_score, the publish is blocked and the article is
    # marked for regeneration.
    #
    # Provider: "originality" (paid, accurate) or "gptzero" (has free tier).
    # Leave empty to disable the check entirely (default).
    ai_detection_provider: str = ""
    originality_api_key: str = ""
    gptzero_api_key: str = ""

    # CSV list of platform IDs to gate. Example:
    #   AI_DETECTION_PLATFORMS="advego_store,textbroker,iwriter"
    ai_detection_platforms: str = ""

    # Threshold (0..1). A text with ai_score >= this value is blocked.
    # 0.3 is a reasonable default for strict RU text exchanges; raise to
    # 0.5 if you're hitting too many false positives on your own style.
    ai_detection_max_score: float = 0.3

    # -------------- Browser-automation publishers (Playwright) --------------
    # Sessions persist here so login happens once and publish flows don't
    # need to re-authenticate. Each platform gets its own <platform>.json.
    browser_state_dir: str = "/home/ubuntu/.browser_data_dir/publishers"
    browser_headless: bool = True
    browser_persist_state: bool = True
    browser_timeout_ms: int = 30000

    # Boosty (https://boosty.to/<blog_name>): the blog name part of the URL.
    boosty_blog_name: str = ""

    # Kwork/Advego price localization — convert USD to RUB at this rate.
    usd_to_rub_rate: float = 100.0

    # Per-platform daily publish caps (anti-ban safety net). Format:
    # PUBLISH_DAILY_CAPS='{"vk": 3, "telegraph": 10, "devto": 2}'. Platforms
    # missing from this dict fall back to conservative defaults in
    # app.modules.publish_limits._RISKY_DEFAULTS. Set to 0 to disable a
    # channel entirely without touching creds.
    publish_daily_caps: dict[str, int] = Field(default_factory=dict)

    @field_validator("publish_daily_caps", mode="before")
    @classmethod
    def _parse_caps(cls, v: object) -> object:
        # Pydantic-settings already parses JSON for dict fields when the env
        # value looks like JSON, but guard against simple empty-string envs.
        if isinstance(v, str) and not v.strip():
            return {}
        return v

    # Image generation (covers, infographics)
    huggingface_api_key: str = ""
    # FLUX.1-schnell — быстрая, бесплатная, поддерживается HF Inference router.
    # SDXL-base-1.0 задеприкейчен HF в 2024.
    image_model: str = "black-forest-labs/FLUX.1-schnell"

    @property
    def admin_user_ids(self) -> list[int]:
        if not self.telegram_admin_user_ids:
            return []
        return [int(x) for x in self.telegram_admin_user_ids.split(",") if x.strip()]


settings = Settings()
