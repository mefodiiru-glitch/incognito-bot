import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from handlers import start, register, chat, filters_menu, admin
from utils.storage import load_all_data
from middleware import BanCheckMiddleware, MonetizationMiddleware
from config import BOT_TOKEN

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


async def main():
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())

    # Загружаем данные при старте
    await load_all_data()

    # Регистрируем middleware
    dp.message.middleware(BanCheckMiddleware())
    dp.callback_query.middleware(BanCheckMiddleware())
    dp.message.middleware(MonetizationMiddleware(bot))
    dp.callback_query.middleware(MonetizationMiddleware(bot))

    # Регистрируем роутеры
    dp.include_router(start.router)
    dp.include_router(register.router)
    dp.include_router(admin.router)
    dp.include_router(filters_menu.router)
    dp.include_router(chat.router)

    logger.info("🤖 Бот запущен!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
