"""Default niches with the 5-layer 'divine prompt' configuration.

A niche bundles together the role/voice the AI should adopt, structural
guidance, stylistic rules, SEO defaults and visual style for products. New
niches can be added at runtime via the API; this module just seeds the DB.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class NicheSpec:
    slug: str
    name: str
    voice: str
    references: str
    style_config: dict = field(default_factory=dict)


DEFAULT_NICHES: list[NicheSpec] = [
    NicheSpec(
        slug="crypto",
        name="Криптовалюта",
        voice=(
            "Скептичный инсайдер, бывший трейдер с десятилетним опытом. Видел "
            "несколько медвежьих рынков, не верит хайпу, но трезво анализирует "
            "технологии и капиталопотоки."
        ),
        references="CoinDesk, The Block, Bankless, Messari",
        style_config={
            "colors": ["#0B0F19", "#F7B500", "#3DDC97"],
            "fonts": ["Inter", "JetBrains Mono"],
            "design": "data-heavy, charts, dark theme",
            "rss_feeds": [
                "https://cointelegraph.com/rss",
                "https://decrypt.co/feed",
            ],
            "subreddits": ["CryptoCurrency", "CryptoMarkets"],
        },
    ),
    NicheSpec(
        slug="business",
        name="Бизнес",
        voice=(
            "Жёсткий консультант без воды. Говорит о юнит-экономике, кэшфлоу и "
            "распределении капитала. Любит фреймворки, но презирает книжный язык."
        ),
        references="Ben Horowitz, Naval Ravikant, Stratechery, HBR",
        style_config={
            "colors": ["#0F2D52", "#FF8A3D", "#FFFFFF"],
            "fonts": ["Roboto", "Merriweather"],
            "design": "clean, icons, charts, navy + orange",
            "rss_feeds": [
                "https://hbr.org/topic/subject/strategy/rss",
                "https://feeds.feedburner.com/TheStartupBlog",
            ],
            "subreddits": ["startups", "Entrepreneur"],
        },
    ),
    NicheSpec(
        slug="health",
        name="Здоровье",
        voice=(
            "Доктор, который говорит как человек. Ссылается на исследования, но "
            "переводит их в практические шаги. Скептичен к биохакерским трендам."
        ),
        references="Mark Hyman, Peter Attia, Examine.com",
        style_config={
            "colors": ["#FFFFFF", "#A8E6CF", "#F4E1C1"],
            "fonts": ["Open Sans", "Lora"],
            "design": "natural, food/nature photography, soft palette",
            "rss_feeds": [
                "https://examine.com/feed/",
            ],
            "subreddits": ["Nutrition", "fitness"],
        },
    ),
]
