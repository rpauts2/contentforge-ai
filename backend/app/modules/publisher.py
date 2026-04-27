"""Publisher — интерфейс публикации статей и продуктов.

ВАЖНО (см. README → «Юридические замечания»):
- TextBroker / Advego / Кворк не имеют публичного API и запрещают AI-контент;
  Selenium-автоматизация ведёт к банам.
- Etsy API доступен, но политика запрещает массовый AI-контент.

Поэтому в MVP реализован только ``DryRunPublisher`` — он сохраняет результат
публикации в БД со статусом ``pending_manual_review`` и ничего никуда не
постит. Это safe-default. Реальные адаптеры подключаются позже под ответственность
владельца аккаунтов.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class PublishResult:
    success: bool
    platform: str
    external_id: str = ""
    url: str = ""
    error: str = ""
    needs_manual_review: bool = False


class Publisher(ABC):
    platform: str = "unknown"

    @abstractmethod
    def publish_article(self, *, title: str, content: str, meta: dict) -> PublishResult: ...

    @abstractmethod
    def publish_product(self, *, title: str, description: str, files: list[str], meta: dict) -> PublishResult: ...


class DryRunPublisher(Publisher):
    """Default publisher: ничего не отправляет, только помечает на ручной апрув."""

    platform = "dry_run"

    def publish_article(self, *, title: str, content: str, meta: dict) -> PublishResult:
        return PublishResult(
            success=True,
            platform=self.platform,
            needs_manual_review=True,
            error="dry-run: requires manual review before posting",
        )

    def publish_product(self, *, title: str, description: str, files: list[str], meta: dict) -> PublishResult:
        return PublishResult(
            success=True,
            platform=self.platform,
            needs_manual_review=True,
            error="dry-run: requires manual review before posting",
        )


def get_publisher(platform: str) -> Publisher:
    """Factory. В MVP всегда возвращаем DryRunPublisher."""
    return DryRunPublisher()
