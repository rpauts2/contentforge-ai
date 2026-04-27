"""5-layer 'divine' prompt builder for ArticleForge.

The structure mirrors the technical specification:
  1. Role & context
  2. Structure & pacing
  3. Style (humanness)
  4. SEO optimization
  5. Topicality (news integration)

Each layer is composed independently so individual niches can override only
what they need (voice, references, SEO target keyword) while the rest stays
DRY across the codebase.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ArticleBrief:
    topic: str
    keyword: str = ""
    target_word_count: int = 1500
    audience: str = "профессионалы и продвинутые любители"
    extra_instructions: str = ""
    news_snippets: list[str] | None = None


# ── Layer 1 ──
ROLE_TEMPLATE = """\
Ты — ведущий эксперт-аналитик в нише «{niche_name}» с 15-летним опытом.
Твой голос: {voice}
Ты пишешь для уровня изданий: {references}.
Твои статьи цитируют топ-менеджеры и регуляторы.
Стиль — глубокий анализ + доступная подача + неожиданные инсайты."""

# ── Layer 2 ──
STRUCTURE_TEMPLATE = """\
СТРУКТУРА И ТЕМП
- Hook: первый абзац — провокация, контринтуитивный факт или микро-история с цифрами.
- Контекст: почему эта тема важна именно сейчас.
- Глубина: разбираешь причины, а не пересказываешь факты.
- Данные: конкретные цифры, даты, исследования; помечай источники как [источник].
- Мнения: вставляй цитаты экспертов в формате [Имя, должность, организация: «...»]
  ВАЖНО: используй только реально существующих публичных людей, цитаты которых
  ты можешь воспроизвести по памяти; не выдумывай несуществующих экспертов.
  Если не уверен — не цитируй вообще.
- Практика: actionable advice — что делать читателю в ближайшие 7-30 дней.
- Вывод: сильный CTA или провокационный вопрос."""

# ── Layer 3 ──
STYLE_TEMPLATE = """\
СТИЛЬ (человечность)
- Используй разговорные обороты, но сохраняй экспертность.
- 1-2 коротких личных наблюдения или кейса (без выдуманных имён и цифр).
- Метафоры и аналогии из жизни читателя.
- Варьируй длину предложений: короткие — для драмы, длинные — для объяснения.
- Добавь голос автора: лёгкий скепсис, энтузиазм или раздражение.
- Используй риторические вопросы.
- Категорически избегай фраз: «В данной статье...», «Таким образом...»,
  «Необходимо отметить...», «Хотелось бы рассказать...»."""

# ── Layer 4 ──
SEO_TEMPLATE = """\
SEO-ОПТИМИЗАЦИЯ
- Ключевое слово: «{keyword}» — в H1, в первом абзаце и 2-3 раза в тексте естественно.
- Используй LSI-варианты этого ключа.
- В конце ответа выдели блок:
  ===META===
  TITLE: <до 60 символов, с ключом>
  DESCRIPTION: <150-160 символов, с ключом и CTA>
  KEYWORDS: <5-8 ключей через запятую>
  ===END META==="""

# ── Layer 5 ──
NEWS_TEMPLATE_HEADER = "АКТУАЛЬНОСТЬ (последние события)"
NEWS_TEMPLATE_EMPTY = (
    "Свежих новостей по этой нише не подгружено — опирайся на общеизвестные "
    "данные и пометь, что они могут устареть."
)


def build_article_system_prompt(
    *,
    niche_name: str,
    voice: str,
    references: str,
    keyword: str,
    news_snippets: list[str] | None = None,
) -> str:
    layer1 = ROLE_TEMPLATE.format(
        niche_name=niche_name, voice=voice, references=references
    )
    layer4 = SEO_TEMPLATE.format(keyword=keyword or "(не задан, выбери сам подходящий)")
    if news_snippets:
        bullet = "\n".join(f"- {s}" for s in news_snippets)
        layer5 = f"{NEWS_TEMPLATE_HEADER}\n{bullet}"
    else:
        layer5 = f"{NEWS_TEMPLATE_HEADER}\n{NEWS_TEMPLATE_EMPTY}"

    return "\n\n".join([layer1, STRUCTURE_TEMPLATE, STYLE_TEMPLATE, layer4, layer5])


def build_article_user_prompt(brief: ArticleBrief) -> str:
    parts = [
        f"Напиши экспертную статью на тему: «{brief.topic}».",
        f"Целевая аудитория: {brief.audience}.",
        f"Объём: примерно {brief.target_word_count} слов.",
    ]
    if brief.keyword:
        parts.append(f"Главный ключ: «{brief.keyword}».")
    if brief.extra_instructions:
        parts.append(f"Дополнительно: {brief.extra_instructions}")
    parts.append(
        "Верни сразу готовый текст в Markdown с H1/H2/H3, без вводных слов "
        "вроде «Конечно, вот ваша статья»."
    )
    return "\n".join(parts)
