"""Точка входа: бот (aiogram, polling) + API для Mini App (aiohttp) в одном процессе."""
import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.types import BotCommand, MenuButtonWebApp, WebAppInfo
from aiohttp import web

from app import config
from app.api import build_app
from app.bot import router
from app.db import DB
from app.store import make_store

log = logging.getLogger("ascend")


async def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if not config.BOT_TOKEN:
        raise SystemExit("Задай BOT_TOKEN (в .env или в панели хостинга)")
    if not config.WEBAPP_URL.startswith("https://"):
        raise SystemExit("WEBAPP_URL должен начинаться с https:// — Telegram открывает Mini App только по HTTPS")

    db = DB()
    await db.init(config.DB_PATH)

    runner = web.AppRunner(build_app(db, make_store(config.REDIS_URL)))
    await runner.setup()
    await web.TCPSite(runner, config.HOST, config.PORT).start()
    log.info("API слушает %s:%s · сайт игры: %s · CORS: %s", config.HOST, config.PORT, config.WEBAPP_URL,
             ", ".join(sorted(config.ALLOWED_ORIGINS)))

    bot = Bot(config.BOT_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
    await bot.set_my_commands([
        BotCommand(command="start", description="Играть"),
        BotCommand(command="profile", description="Профиль"),
        BotCommand(command="help", description="Как драться"),
    ])
    await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="Играть", web_app=WebAppInfo(url=config.WEBAPP_URL)))
    dp = Dispatcher(db=db)
    dp.include_router(router)
    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        await runner.cleanup()
        await db.close()


if __name__ == "__main__":
    asyncio.run(main())
