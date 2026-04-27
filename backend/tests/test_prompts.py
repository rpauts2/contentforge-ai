from app.prompts.builder import (
    ArticleBrief,
    build_article_system_prompt,
    build_article_user_prompt,
)
from app.prompts.niches import DEFAULT_NICHES


def test_default_niches_have_required_fields() -> None:
    assert len(DEFAULT_NICHES) >= 3
    for niche in DEFAULT_NICHES:
        assert niche.slug
        assert niche.name
        assert niche.voice
        assert niche.references


def test_system_prompt_contains_all_layers() -> None:
    prompt = build_article_system_prompt(
        niche_name="Криптовалюта",
        voice="Скептичный инсайдер",
        references="CoinDesk",
        keyword="bitcoin halving",
        news_snippets=["Hashrate hit ATH — CoinDesk"],
    )
    assert "Криптовалюта" in prompt
    assert "СТРУКТУРА И ТЕМП" in prompt
    assert "СТИЛЬ" in prompt
    assert "SEO-ОПТИМИЗАЦИЯ" in prompt
    assert "АКТУАЛЬНОСТЬ" in prompt
    assert "bitcoin halving" in prompt
    assert "Hashrate hit ATH" in prompt
    # Quality self-check + output format layers must always be present.
    assert "ПЕРЕД ОТВЕТОМ ПРОВЕРЬ" in prompt
    assert "===META===" in prompt
    # Anti-cliché list anchors
    assert "В данной статье" in prompt


def test_system_prompt_handles_missing_news() -> None:
    prompt = build_article_system_prompt(
        niche_name="Бизнес",
        voice="Жёсткий консультант",
        references="HBR",
        keyword="",
        news_snippets=None,
    )
    assert "Свежих новостей" in prompt


def test_user_prompt_minimal() -> None:
    out = build_article_user_prompt(ArticleBrief(topic="Как масштабировать SaaS"))
    assert "Как масштабировать SaaS" in out
    assert "H1" in out
    assert "META" in out
