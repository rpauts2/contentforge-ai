from app.modules.content_quality import extract_meta, score_article


def _good_article(keyword: str = "bitcoin halving", target: int = 600) -> str:
    body_words = " ".join(["слово"] * (target - 30))
    return f"""# {keyword.title()}: что меняется в 2026

> Лид с цифрой и провокацией про {keyword}.

## TL;DR

- Первый тезис про halving
- Второй тезис
- Третий тезис

## Контекст: почему {keyword} это важно

{body_words}

Hashrate и цена связаны менее очевидно, чем кажется. {keyword} меняет экономику майнинга.

## Разбор по существу

Майнеры адаптируются. {keyword} 2024 показал, что ASIC-парк ротируется быстрее.

## Что делать читателю

- Пересмотреть портфель
- Изучить hashrate-derivatives
- Поставить алерты
- Перечитать whitepaper

## Подводные камни

**Ошибка:** покупать на хайпе. **Почему дорого:** премия по {keyword}. **Что делать:** ждать.

## FAQ

**Что такое {keyword}?** Уменьшение награды майнерам вдвое каждые 210 000 блоков.
**Когда следующий?** Примерно весной 2028.
**Влияет ли на цену?** Исторически — да, но с лагом.

## Вывод

Жди фундамент, а не хайп.

===META===
TITLE: {keyword.title()} 2026: новый цикл
DESCRIPTION: Что halving Bitcoin принесёт в 2026 году — анализ для трейдеров и долгосрочных инвесторов.
SLUG: bitcoin-halving-2026
KEYWORDS: bitcoin halving, btc 2026, hashrate, mining
===END META===
"""


def test_extract_meta_parses_all_fields() -> None:
    body, meta = extract_meta(_good_article())
    assert "===META===" not in body
    assert meta.title.startswith("Bitcoin Halving")
    assert meta.description
    assert meta.slug == "bitcoin-halving-2026"
    assert "bitcoin halving" in meta.keywords


def test_extract_meta_missing_block() -> None:
    body, meta = extract_meta("# Heading\n\nNo meta block here.")
    assert body.startswith("# Heading")
    assert meta.title == ""
    assert meta.keywords == []


def test_score_high_quality_article() -> None:
    text = _good_article(target=600)
    report = score_article(text, target_word_count=600, keyword="bitcoin halving")
    assert report.score >= 70
    assert report.has_meta_block
    assert report.h2_count >= 5
    assert not report.forbidden_hits


def test_score_penalises_forbidden_phrases() -> None:
    text = """# Title
В данной статье мы рассмотрим криптовалюты.

## H2
Таким образом, биткоин — это деньги.

## H2-2
В современном мире инвестиций это важно.

## H2-3
Вывод: инвестируйте.

===META===
TITLE: T
DESCRIPTION: D
SLUG: x
KEYWORDS: a
===END META===
"""
    report = score_article(text, target_word_count=600, keyword="биткоин")
    assert report.forbidden_hits  # at least 3 hits
    assert "в данной статье" in report.forbidden_hits
    assert any("AI-штамп" in i for i in report.issues)
    assert report.score < 90


def test_score_penalises_missing_meta() -> None:
    text = "# Title\n\n## H2\n\n## H2-2\n\n## H2-3\n\nText body."
    report = score_article(text * 100, target_word_count=600, keyword="abc")
    assert not report.has_meta_block
    assert any("META" in i for i in report.issues)


def test_score_penalises_keyword_spam() -> None:
    spammy = ("crypto " * 200) + (
        "\n\n## h2\n\n## h2\n\n## h2\n\n===META===\nTITLE: t\nDESCRIPTION: d\n===END META===\n"
    )
    report = score_article(spammy, target_word_count=200, keyword="crypto")
    assert report.keyword_density > 0.025
    assert any("спам" in i for i in report.issues)


def test_score_penalises_off_target_word_count() -> None:
    short = "# Title\n\n## A\n\n## B\n\n## C\n\nshort body"
    report = score_article(short, target_word_count=1500, keyword="")
    assert any("объём" in i for i in report.issues)
