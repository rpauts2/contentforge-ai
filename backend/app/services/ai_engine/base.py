from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal

ProviderTier = Literal["free", "paid"]


@dataclass
class CompletionResult:
    text: str
    provider: str
    model: str
    tokens_in: int = 0
    tokens_out: int = 0


class AIProvider(ABC):
    """Common interface for any AI provider used by ContentForge."""

    name: str = "unknown"
    tier: ProviderTier = "paid"
    default_model: str = ""

    @abstractmethod
    def is_configured(self) -> bool: ...

    @abstractmethod
    def complete(
        self,
        *,
        system: str,
        user: str,
        model: str | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
    ) -> CompletionResult: ...
