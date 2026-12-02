from aiogram import Bot, Dispatcher
from bot.cfg import settings
from bot.handlers import router as routers

import logging
import asyncio
import shutil
import sys
import os

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s [%(asctime)s] - %(name)s - %(message)s",
    datefmt="%H:%M:%S"
)

if not settings.BOT_TOKEN:
    raise ValueError("There's no bot token")

bot = Bot(token=settings.BOT_TOKEN)

dp = Dispatcher()

dp.include_router(routers)

log = logging.getLogger("bot")

async def main():
    ffmpeg_path = shutil.which("ffmpeg")
    if ffmpeg_path is None:
        log.critical("FFmpeg not found in the system/container! Install ffmpeg before launching.")
        sys.exit(1)

    log.info(f"FFmpeg detected: {ffmpeg_path}")

    log.info("The Telegram Bot starting pooling...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        log.info("The bot work is stopping...")
    finally:
        if os.path.exists("temp"):
            shutil.rmtree("temp", ignore_errors=True)
            log.info("Folder \'Temp\' successfully cleaned on shutdown.")