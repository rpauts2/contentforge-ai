from __future__ import annotations

import asyncio

import httpx
from loguru import logger
from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Update,
)
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from bot.api_client import BackendClient
from bot.config import bot_settings

HELP_TEXT = (
    "🤖 *ContentForge AI*\n\n"
    "*Чтение:*\n"
    "/niches — список ниш\n"
    "/articles — последние 10 статей (со score)\n"
    "/products — последние 10 продуктов\n"
    "/news — последние новости\n"
    "/audit `<id>` — отчёт о качестве статьи\n"
    "/stats — сводная статистика\n"
    "/settings — статус AI-провайдеров и режим\n\n"
    "*Генерация:*\n"
    "/generate — пошаговая генерация статьи (выбор ниши → тема → ключ → объём)\n"
    "/product — пошаговая генерация цифрового продукта\n"
    "/scrape — запустить скрапинг новостей сейчас\n\n"
    "/cancel — отменить текущий пошаговый сценарий"
)

# Conversation state keys (kept in user_data dict).
ART_STATE = "art_state"  # one of: niche / topic / keyword / words
PROD_STATE = "prod_state"  # one of: niche / type / title / audience


def _is_admin(update: Update) -> bool:
    user = update.effective_user
    if not user:
        return False
    admins = bot_settings.admin_ids
    return not admins or user.id in admins


def _client() -> BackendClient:
    return BackendClient()


def _truncate(text: str, limit: int = 3500) -> str:
    return text if len(text) <= limit else text[: limit - 3] + "…"


# ── Read commands ──────────────────────────────────────────────────────────


async def cmd_start(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message is None:
        return
    await update.message.reply_text(HELP_TEXT, parse_mode=ParseMode.MARKDOWN)


async def cmd_niches(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_admin(update) or update.message is None:
        return
    items = await _client().list_niches()
    if not items:
        await update.message.reply_text("Ниши пока не созданы.")
        return
    lines = [f"`#{n['id']}` *{n['name']}* (`{n['slug']}`)" for n in items]
    await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN)


async def cmd_articles(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_admin(update) or update.message is None:
        return
    items = await _client().list_articles(limit=10)
    if not items:
        await update.message.reply_text("Статей пока нет. /generate чтобы сделать.")
        return
    lines = []
    for a in items:
        score = a.get("quality_score", 0)
        badge = "🟢" if score >= 80 else "🟡" if score >= 60 else "🔴" if score else "⚪"
        lines.append(f"{badge} `#{a['id']}` [{a['status']}] {a['title']} — score {score}")
    await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN)


async def cmd_products(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_admin(update) or update.message is None:
        return
    items = await _client().list_products(limit=10)
    if not items:
        await update.message.reply_text("Продуктов пока нет. /product чтобы сделать.")
        return
    lines = [f"`#{p['id']}` [{p['status']}] {p['title']} ({p['type']})" for p in items]
    await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN)


async def cmd_news(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_admin(update) or update.message is None:
        return
    items = await _client().list_news(limit=10)
    if not items:
        await update.message.reply_text("Новостей пока нет. /scrape чтобы загрузить.")
        return
    lines = [f"• {n.get('title', '')[:80]} — _{n.get('source', '')}_" for n in items]
    await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN)


async def cmd_stats(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_admin(update) or update.message is None:
        return
    info = await _client().system_info()
    arts = await _client().list_articles(limit=100)
    prods = await _client().list_products(limit=100)
    news = await _client().list_news(limit=200)
    avg_score = sum(a.get("quality_score", 0) for a in arts) / max(len(arts), 1)
    paid_quota = info.get("billing", {}).get("free_plan_quota", "—")
    text = (
        f"*Сводка*\n\n"
        f"AI mode: `{info.get('ai_mode', '?')}`\n"
        f"Free-quota: `{paid_quota}`\n"
        f"Stripe: {'✅' if info.get('billing', {}).get('stripe_enabled') else '❌'}\n\n"
        f"Статей: *{len(arts)}*, средний score: *{avg_score:.0f}*\n"
        f"Продуктов: *{len(prods)}*\n"
        f"Новостей в базе: *{len(news)}*"
    )
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


async def cmd_settings(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_admin(update) or update.message is None:
        return
    info = await _client().system_info()
    providers = info.get("providers_configured", [])
    if not providers:
        await update.message.reply_text(
            "AI-провайдеры не настроены. Заполни ANTHROPIC_API_KEY / OPENAI_API_KEY / "
            "GEMINI_API_KEY / OPENROUTER_API_KEY в .env."
        )
        return
    lines = [f"*AI mode:* `{info.get('ai_mode')}`"]
    lines += [
        f"• {p['name']} `[{p['tier']}]` → `{p.get('default_model', '?')}`" for p in providers
    ]
    pubs = info.get("publishers", {})
    lines.append("")
    lines.append(
        f"*Publishers:* WP {'✅' if pubs.get('wordpress') else '❌'} · "
        f"Etsy {'✅' if pubs.get('etsy') else '❌'}"
    )
    await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN)


async def cmd_audit(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_admin(update) or update.message is None:
        return
    args = context.args or []
    if not args or not args[0].lstrip("#").isdigit():
        await update.message.reply_text("Использование: `/audit <id>`", parse_mode=ParseMode.MARKDOWN)
        return
    article_id = int(args[0].lstrip("#"))
    try:
        report = await _client().article_audit(article_id)
    except httpx.HTTPStatusError as exc:
        await update.message.reply_text(f"Ошибка: {exc.response.status_code}")
        return
    issues = report.get("issues") or []
    forbidden = report.get("forbidden_hits") or []
    lines = [
        f"*Audit статьи #{report.get('article_id')}*",
        f"Score: *{report.get('score')}* / 100",
        f"Слов: {report.get('word_count')} · H2: {report.get('h2_count')} · H3: {report.get('h3_count')}",
        f"Плотность ключа: {report.get('keyword_density', 0):.1%}",
        f"META: {'✅' if report.get('has_meta_block') else '❌'}",
    ]
    if forbidden:
        lines.append("\n*AI-штампы:* " + ", ".join(forbidden[:6]))
    if issues:
        lines.append("\n*Проблемы:*")
        lines += [f"• {i}" for i in issues[:8]]
    await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN)


# ── Generation flows (article) ─────────────────────────────────────────────


async def cmd_generate(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_admin(update) or update.message is None:
        return
    niches = await _client().list_niches()
    if not niches:
        await update.message.reply_text("Сначала создайте нишу через дашборд.")
        return
    keyboard = [
        [InlineKeyboardButton(n["name"], callback_data=f"art_niche:{n['id']}") for n in niches[:8]]
    ]
    context.user_data[ART_STATE] = "niche"  # type: ignore[index]
    await update.message.reply_text(
        "📝 *Генерация статьи*\nВыбери нишу:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode=ParseMode.MARKDOWN,
    )


async def on_article_niche(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if query is None or query.data is None:
        return
    await query.answer()
    niche_id = int(query.data.split(":", 1)[1])
    context.user_data["art_niche_id"] = niche_id  # type: ignore[index]
    context.user_data[ART_STATE] = "topic"  # type: ignore[index]
    if query.message is not None:
        await query.message.reply_text(
            "✏️ Тема статьи (одной строкой). Например: `Лучшие AI-агенты для бизнеса в 2026`",
            parse_mode=ParseMode.MARKDOWN,
        )


async def cmd_product(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_admin(update) or update.message is None:
        return
    niches = await _client().list_niches()
    if not niches:
        await update.message.reply_text("Сначала создайте нишу через дашборд.")
        return
    keyboard = [
        [InlineKeyboardButton(n["name"], callback_data=f"prod_niche:{n['id']}") for n in niches[:8]]
    ]
    context.user_data[PROD_STATE] = "niche"  # type: ignore[index]
    await update.message.reply_text(
        "📦 *Генерация продукта*\nВыбери нишу:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode=ParseMode.MARKDOWN,
    )


async def on_product_niche(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if query is None or query.data is None:
        return
    await query.answer()
    niche_id = int(query.data.split(":", 1)[1])
    context.user_data["prod_niche_id"] = niche_id  # type: ignore[index]
    context.user_data[PROD_STATE] = "type"  # type: ignore[index]
    if query.message is None:
        return
    type_kb = [
        [
            InlineKeyboardButton("Гайд (PDF)", callback_data="prod_type:pdf"),
            InlineKeyboardButton("Чек-лист", callback_data="prod_type:checklist"),
        ],
        [InlineKeyboardButton("Планер", callback_data="prod_type:planner")],
    ]
    await query.message.reply_text(
        "Тип продукта?", reply_markup=InlineKeyboardMarkup(type_kb)
    )


async def on_product_type(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if query is None or query.data is None:
        return
    await query.answer()
    product_type = query.data.split(":", 1)[1]
    context.user_data["prod_type"] = product_type  # type: ignore[index]
    context.user_data[PROD_STATE] = "title"  # type: ignore[index]
    if query.message is not None:
        await query.message.reply_text("Заголовок продукта?")


async def on_text_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Routes free-text input into whichever multi-step flow is active."""
    if not _is_admin(update) or update.message is None or update.message.text is None:
        return
    text = update.message.text.strip()
    art_state = context.user_data.get(ART_STATE)  # type: ignore[union-attr]
    prod_state = context.user_data.get(PROD_STATE)  # type: ignore[union-attr]

    if art_state == "topic":
        context.user_data["art_topic"] = text  # type: ignore[index]
        context.user_data[ART_STATE] = "keyword"  # type: ignore[index]
        await update.message.reply_text(
            "🔑 SEO-ключ? Отправь дефис `-` чтобы пропустить."
        )
        return
    if art_state == "keyword":
        context.user_data["art_keyword"] = "" if text == "-" else text  # type: ignore[index]
        context.user_data[ART_STATE] = "words"  # type: ignore[index]
        await update.message.reply_text("Целевой объём в словах? (по умолчанию 1500, отправь `-`)")
        return
    if art_state == "words":
        words = 1500
        if text != "-":
            try:
                words = max(300, min(int(text), 5000))
            except ValueError:
                pass
        context.user_data[ART_STATE] = None  # type: ignore[index]
        await _run_article_generation(
            update,
            niche_id=int(context.user_data["art_niche_id"]),  # type: ignore[index]
            topic=str(context.user_data["art_topic"]),  # type: ignore[index]
            keyword=str(context.user_data.get("art_keyword", "")),  # type: ignore[union-attr]
            target_word_count=words,
        )
        return

    if prod_state == "title":
        context.user_data["prod_title"] = text  # type: ignore[index]
        context.user_data[PROD_STATE] = "audience"  # type: ignore[index]
        await update.message.reply_text(
            "Аудитория? (например: «начинающие крипто-инвесторы», `-` чтобы пропустить)"
        )
        return
    if prod_state == "audience":
        audience = "" if text == "-" else text
        context.user_data[PROD_STATE] = None  # type: ignore[index]
        await _run_product_generation(
            update,
            niche_id=int(context.user_data["prod_niche_id"]),  # type: ignore[index]
            product_type=str(context.user_data["prod_type"]),  # type: ignore[index]
            title=str(context.user_data["prod_title"]),  # type: ignore[index]
            target_audience=audience,
        )
        return


async def _run_article_generation(
    update: Update,
    *,
    niche_id: int,
    topic: str,
    keyword: str,
    target_word_count: int,
) -> None:
    if update.message is None:
        return
    msg = await update.message.reply_text(
        f"⏳ Генерирую статью «{topic}» ({target_word_count} слов)…\n"
        "Может занять до 90 секунд."
    )
    try:
        article = await _client().generate_article(
            niche_id=niche_id,
            topic=topic,
            keyword=keyword,
            target_word_count=target_word_count,
        )
    except httpx.HTTPStatusError as exc:
        await msg.reply_text(
            f"❌ Ошибка {exc.response.status_code}: {exc.response.text[:200]}"
        )
        return
    score = article.get("quality_score", 0)
    badge = "🟢" if score >= 80 else "🟡" if score >= 60 else "🔴"
    await msg.reply_text(
        f"{badge} Готово! `#{article['id']}` *{article['title']}*\n"
        f"Score: *{score}* · Слов: {article.get('word_count')}\n"
        f"Provider: `{article.get('provider')}` / `{article.get('model')}`",
        parse_mode=ParseMode.MARKDOWN,
    )


async def _run_product_generation(
    update: Update,
    *,
    niche_id: int,
    product_type: str,
    title: str,
    target_audience: str,
) -> None:
    if update.message is None:
        return
    msg = await update.message.reply_text(
        f"⏳ Генерирую продукт «{title}» ({product_type})…\n"
        "Это включает PDF + обложку, может занять до 2 минут."
    )
    try:
        product = await _client().generate_product(
            niche_id=niche_id,
            product_type=product_type,
            title=title,
            target_audience=target_audience,
        )
    except httpx.HTTPStatusError as exc:
        await msg.reply_text(
            f"❌ Ошибка {exc.response.status_code}: {exc.response.text[:200]}"
        )
        return
    files = product.get("files") or []
    cover = product.get("cover_url") or ""
    body_lines = [f"✅ Готово! `#{product['id']}` *{product['title']}*"]
    if files:
        body_lines.append(f"Файл: {files[0]}")
    if cover:
        body_lines.append(f"Обложка: {cover}")
    await msg.reply_text("\n".join(body_lines), parse_mode=ParseMode.MARKDOWN)


async def cmd_scrape(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_admin(update) or update.message is None:
        return
    msg = await update.message.reply_text("⏳ Скрапинг новостей…")
    try:
        result = await _client().scrape_news()
    except httpx.HTTPStatusError as exc:
        await msg.reply_text(f"❌ Ошибка {exc.response.status_code}")
        return
    saved = result.get("saved", 0)
    niches = result.get("niches", 0)
    await msg.reply_text(f"✅ Сохранено {saved} новостей по {niches} нишам.")


async def cmd_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message is None:
        return
    context.user_data[ART_STATE] = None  # type: ignore[index]
    context.user_data[PROD_STATE] = None  # type: ignore[index]
    await update.message.reply_text("Сценарий отменён.")


# ── Wiring ─────────────────────────────────────────────────────────────────


async def amain() -> None:
    if not bot_settings.telegram_bot_token:
        logger.error("TELEGRAM_BOT_TOKEN is empty — bot will exit.")
        return
    application = Application.builder().token(bot_settings.telegram_bot_token).build()

    application.add_handler(CommandHandler("start", cmd_start))
    application.add_handler(CommandHandler("help", cmd_start))
    application.add_handler(CommandHandler("niches", cmd_niches))
    application.add_handler(CommandHandler("articles", cmd_articles))
    application.add_handler(CommandHandler("products", cmd_products))
    application.add_handler(CommandHandler("news", cmd_news))
    application.add_handler(CommandHandler("stats", cmd_stats))
    application.add_handler(CommandHandler("settings", cmd_settings))
    application.add_handler(CommandHandler("audit", cmd_audit))
    application.add_handler(CommandHandler("generate", cmd_generate))
    application.add_handler(CommandHandler("product", cmd_product))
    application.add_handler(CommandHandler("scrape", cmd_scrape))
    application.add_handler(CommandHandler("cancel", cmd_cancel))

    application.add_handler(CallbackQueryHandler(on_article_niche, pattern=r"^art_niche:"))
    application.add_handler(CallbackQueryHandler(on_product_niche, pattern=r"^prod_niche:"))
    application.add_handler(CallbackQueryHandler(on_product_type, pattern=r"^prod_type:"))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text_message))

    logger.info("ContentForge bot starting...")
    await application.run_polling(close_loop=False)


def main() -> None:
    asyncio.run(amain())


if __name__ == "__main__":
    main()
