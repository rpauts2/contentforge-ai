from __future__ import annotations

import asyncio

from loguru import logger
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from bot.api_client import BackendClient
from bot.config import bot_settings


def _is_admin(update: Update) -> bool:
    user = update.effective_user
    if not user:
        return False
    admins = bot_settings.admin_ids
    return not admins or user.id in admins


async def cmd_start(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message is None:
        return
    await update.message.reply_text(
        "ContentForge AI ready.\n\n"
        "/niches — список ниш\n"
        "/articles — последние статьи\n"
        "/products — последние продукты\n"
        "/news — последние новости (заглушка)\n"
        "/stats — сводная статистика (заглушка)\n"
        "/settings — статус подключённых AI-провайдеров"
    )


async def cmd_niches(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_admin(update) or update.message is None:
        return
    items = await BackendClient().list_niches()
    if not items:
        await update.message.reply_text("Ниши пока не созданы.")
        return
    await update.message.reply_text(
        "\n".join(f"#{n['id']} {n['name']} ({n['slug']})" for n in items)
    )


async def cmd_articles(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_admin(update) or update.message is None:
        return
    items = await BackendClient().list_articles(limit=10)
    if not items:
        await update.message.reply_text("Статей пока нет. Сгенерируй через /articles_new или Web-дашборд.")
        return
    await update.message.reply_text(
        "\n".join(f"#{a['id']} [{a['status']}] {a['title']}" for a in items)
    )


async def cmd_products(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_admin(update) or update.message is None:
        return
    items = await BackendClient().list_products(limit=10)
    if not items:
        await update.message.reply_text("Продуктов пока нет.")
        return
    await update.message.reply_text(
        "\n".join(f"#{p['id']} [{p['status']}] {p['title']} ({p['type']})" for p in items)
    )


async def cmd_news(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message is None:
        return
    await update.message.reply_text("NewsScraper находится в режиме заглушки в этой сборке.")


async def cmd_stats(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message is None:
        return
    await update.message.reply_text("Аналитика подключается на следующей итерации.")


async def cmd_settings(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_admin(update) or update.message is None:
        return
    info = await BackendClient().system_info()
    providers = info.get("providers_configured", [])
    if not providers:
        await update.message.reply_text(
            "AI-провайдеры не настроены. Заполни ANTHROPIC_API_KEY / OPENAI_API_KEY / "
            "GROQ_API_KEY / GEMINI_API_KEY в .env."
        )
        return
    lines = [f"AI mode: {info.get('ai_mode')}"]
    lines += [f"- {p['name']} [{p['tier']}] → {p['default_model']}" for p in providers]
    await update.message.reply_text("\n".join(lines))


async def amain() -> None:
    if not bot_settings.telegram_bot_token:
        logger.error("TELEGRAM_BOT_TOKEN is empty — bot will exit.")
        return
    application = Application.builder().token(bot_settings.telegram_bot_token).build()
    application.add_handler(CommandHandler("start", cmd_start))
    application.add_handler(CommandHandler("niches", cmd_niches))
    application.add_handler(CommandHandler("articles", cmd_articles))
    application.add_handler(CommandHandler("products", cmd_products))
    application.add_handler(CommandHandler("news", cmd_news))
    application.add_handler(CommandHandler("stats", cmd_stats))
    application.add_handler(CommandHandler("settings", cmd_settings))
    logger.info("ContentForge bot starting...")
    await application.run_polling(close_loop=False)


def main() -> None:
    asyncio.run(amain())


if __name__ == "__main__":
    main()
