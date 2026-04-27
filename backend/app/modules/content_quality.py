"""Content quality scoring + META block extraction.

Scoring is deliberately rule-based and deterministic so we can run it on every
generation, log it to the DB, and fail loudly when an AI provider degrades.
The score (0-100) is the sum of weighted checks; failures are returned as a
list of human-readable strings so the dashboard can show "what's wrong".
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Phrases the prompt forbids. If any of these survive into the output, the AI
# clearly didn't follow the style layer. Match case-insensitively, word-boundary
# where reasonable.
FORBIDDEN_PHRASES: tuple[str, ...] = (
    "в данной статье",
    "в этой статье",
    "in this article",
    "таким образом",
    "in conclusion",
    "подводя итог",
    "необходимо отметить",
    "стоит отметить",
    "it's worth noting",
    "хотелось бы рассказать",
    "давайте разберёмся",
    "давайте разберемся",
    "в современном мире",
    "в наше время",
    "in today's world",
    "не секрет, что",
    "как известно",
    "откройте для себя",
    "раскройте потенциал",
    "unlock the potential",
)


META_BLOCK_RE = re.compile(
    r"===META===\s*(.*?)\s*===END\s*META===", re.DOTALL | re.IGNORECASE
)
META_FIELD_RE = re.compile(r"^([A-Z]+)\s*:\s*(.+?)\s*$", re.MULTILINE)


@dataclass
class ParsedMeta:
    title: str = ""
    description: str = ""
    slug: str = ""
    keywords: list[str] = field(default_factory=list)


@dataclass
class QualityReport:
    score: int  # 0-100
    word_count: int
    keyword_density: float  # fraction of total words; 0 if no keyword
    has_meta_block: bool
    h2_count: int
    h3_count: int
    forbidden_hits: list[str] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)
    meta: ParsedMeta = field(default_factory=ParsedMeta)


def extract_meta(text: str) -> tuple[str, ParsedMeta]:
    """Strip the META block from the body and return (body_without_meta, parsed_meta)."""
    match = META_BLOCK_RE.search(text)
    if not match:
        return text, ParsedMeta()
    inner = match.group(1)
    meta = ParsedMeta()
    for field_match in META_FIELD_RE.finditer(inner):
        key = field_match.group(1).upper()
        value = field_match.group(2).strip()
        if key == "TITLE":
            meta.title = value
        elif key == "DESCRIPTION":
            meta.description = value
        elif key == "SLUG":
            meta.slug = _slugify(value)
        elif key == "KEYWORDS":
            meta.keywords = [k.strip() for k in value.split(",") if k.strip()]
    body = (text[: match.start()] + text[match.end():]).rstrip() + "\n"
    return body, meta


def score_article(
    text: str,
    *,
    target_word_count: int = 1500,
    keyword: str = "",
) -> QualityReport:
    """Returns a deterministic 0-100 score plus actionable issues."""
    body, meta = extract_meta(text)
    words = re.findall(r"\b[\w'’-]+\b", body, flags=re.UNICODE)
    word_count = len(words)
    h2_count = len(re.findall(r"^##\s+", body, flags=re.MULTILINE))
    h3_count = len(re.findall(r"^###\s+", body, flags=re.MULTILINE))

    forbidden_hits = _find_forbidden(body)

    keyword_density = 0.0
    if keyword and word_count:
        kw_lower = keyword.lower()
        body_lower = body.lower()
        # Count whole-word occurrences. Don't worry about Unicode word boundary
        # quirks — naive split is good enough for density estimation.
        occurrences = body_lower.count(kw_lower)
        keyword_density = occurrences / word_count

    issues: list[str] = []
    score = 100

    # Length: target ±15% is full credit; outside ±35% drops 25 points.
    target = max(target_word_count, 100)
    delta = abs(word_count - target) / target
    if delta > 0.35:
        score -= 25
        issues.append(
            f"объём {word_count} слов сильно отличается от целевых {target} (>35%)"
        )
    elif delta > 0.15:
        score -= 10
        issues.append(f"объём {word_count} слов отклоняется от {target} на 15-35%")

    # Heading structure: need H2s.
    if h2_count < 3:
        score -= 15
        issues.append(f"мало H2-секций ({h2_count}, ждём ≥3)")

    # Forbidden phrases: -5 per hit, capped at -25.
    if forbidden_hits:
        penalty = min(25, 5 * len(forbidden_hits))
        score -= penalty
        issues.append(f"найдены AI-штампы: {', '.join(sorted(set(forbidden_hits)))}")

    # META block presence.
    if not meta.title or not meta.description:
        score -= 15
        issues.append("META-блок отсутствует или неполный (нужны TITLE + DESCRIPTION)")

    # Keyword density: warn if too sparse or too spammy when keyword is set.
    if keyword and word_count > 0:
        if keyword_density == 0:
            score -= 10
            issues.append(f"ключ «{keyword}» не встречается в тексте")
        elif keyword_density > 0.025:
            score -= 10
            issues.append(
                f"плотность ключа {keyword_density:.1%} — спам-зона (>2.5%)"
            )

    score = max(0, min(100, score))

    return QualityReport(
        score=score,
        word_count=word_count,
        keyword_density=round(keyword_density, 4),
        has_meta_block=bool(meta.title or meta.description),
        h2_count=h2_count,
        h3_count=h3_count,
        forbidden_hits=forbidden_hits,
        issues=issues,
        meta=meta,
    )


def _find_forbidden(text: str) -> list[str]:
    lower = text.lower()
    hits: list[str] = []
    for phrase in FORBIDDEN_PHRASES:
        if phrase in lower:
            hits.append(phrase)
    return hits


_SLUG_RE = re.compile(r"[^a-z0-9-]+")


def _slugify(value: str) -> str:
    s = value.strip().lower().replace(" ", "-")
    s = _SLUG_RE.sub("-", s).strip("-")
    return s[:80]
