import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from config import settings
from database.db import init_db
from middlewares.role_check import RoleMiddleware
from handlers import start, search, digest, admin, tasks, reminders, notes, calculator, translator, chat, nav, voice, photo, stats, watchlist
from scheduler.tasks import setup_scheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def main():
    logger.info("Запуск Ai Alex бота...")

    await init_db()
    logger.info("База данных инициализирована")

    bot = Bot(token=settings.BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())

    dp.message.outer_middleware(RoleMiddleware())
    dp.callback_query.outer_middleware(RoleMiddleware())

    dp.include_router(start.router)
    dp.include_router(nav.router)      # reply-кнопки — до LLM чата
    dp.include_router(search.router)
    dp.include_router(digest.router)
    dp.include_router(admin.router)
    dp.include_router(tasks.router)
    dp.include_router(reminders.router)
    dp.include_router(notes.router)
    dp.include_router(calculator.router)
    dp.include_router(translator.router)
    dp.include_router(photo.router)      # фото → поиск IKEA
    dp.include_router(voice.router)     # голосовые — перед чатом
    dp.include_router(stats.router)     # статистика и экспорт
    dp.include_router(watchlist.router) # отслеживание цен
    dp.include_router(chat.router)      # свободный чат — последним

    setup_scheduler(bot)
    logger.info("Планировщик задач запущен")

    logger.info("Бот запущен и ждёт сообщений")
    await dp.start_polling(bot, skip_updates=True)


if __name__ == "__main__":
    asyncio.run(main())
