from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.publish_log import PublishLog
from app.modules.publisher import PublishResult


@dataclass
class _Decision:
    allowed: bool
    used_today: int
    cap: int
    reason: str = ""


# Per-platform daily caps. Values come from settings.publish_daily_caps
# (dict[str, int]); anything missing falls back to the global default.
# Platforms absent from the dict (e.g. dry_run, wordpress, ghost) are
# effectively unlimited because they are self-hosted or non-risky.
_DEFAULT_CAP = 50

# Platforms where spamming leads to permanent bans. If user didn't override
# in settings we still enforce a conservative default.
_RISKY_DEFAULTS: dict[str, int] = {
    "vk": 5,
    "telegraph": 10,
    "devto": 3,
    "hashnode": 3,
    "digiseller": 5,
    "gumroad": 5,
    "payhip": 10,
    "etsy": 3,
    "telegram_channel": 20,
    "notion": 50,
    # Browser-automation publishers — extra conservative (every extra post
    # raises ban risk because there's no official API contract).
    "boosty": 3,
    "kwork": 2,
    "advego_store": 1,
    "etxt_store": 1,
    "textbroker": 1,
    "iwriter": 1,
    "flru": 2,
    "creativemarket": 1,
}


def _cap_for(platform: str) -> int:
    overrides = getattr(settings, "publish_daily_caps", {}) or {}
    if platform in overrides:
        return int(overrides[platform])
    if platform in _RISKY_DEFAULTS:
        return _RISKY_DEFAULTS[platform]
    return _DEFAULT_CAP


def _successful_today(db: Session, platform: str) -> int:
    since = datetime.utcnow() - timedelta(hours=24)
    stmt = select(func.count(PublishLog.id)).where(
        PublishLog.platform == platform,
        PublishLog.success.is_(True),
        PublishLog.created_at >= since,
    )
    value = db.execute(stmt).scalar() or 0
    return int(value)


def check(db: Session, platform: str) -> _Decision:
    """Check whether a publish to *platform* is allowed right now.

    ``dry_run`` and unknown platforms are always allowed (no risk).
    """

    if platform in ("dry_run", ""):
        return _Decision(allowed=True, used_today=0, cap=0)
    cap = _cap_for(platform)
    if cap <= 0:
        # explicit 0 means "disabled" — handy for temporarily freezing a channel
        return _Decision(
            allowed=False,
            used_today=0,
            cap=0,
            reason=f"{platform} daily cap is 0 (disabled via settings)",
        )
    used = _successful_today(db, platform)
    if used >= cap:
        return _Decision(
            allowed=False,
            used_today=used,
            cap=cap,
            reason=(
                f"{platform} daily cap of {cap} reached ({used} in the last 24h) — "
                "try again tomorrow or lift the cap in settings"
            ),
        )
    return _Decision(allowed=True, used_today=used, cap=cap)


def record(
    db: Session,
    *,
    platform: str,
    subject_type: str,
    subject_id: int,
    success: bool,
    error: str = "",
) -> None:
    """Write an audit row for a publish attempt."""

    db.add(
        PublishLog(
            platform=platform,
            subject_type=subject_type,
            subject_id=subject_id,
            success=success,
            error=(error or "")[:512],
        )
    )
    db.flush()


def blocked_result(platform: str, reason: str) -> PublishResult:
    """Build a PublishResult that cleanly signals a rate-limit block to UI."""

    return PublishResult(
        success=False,
        platform=platform,
        error=f"rate_limit_exceeded: {reason}",
    )
