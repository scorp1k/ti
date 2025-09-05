import asyncio
import logging
import os
import sys

from libs.MainServer import DBConfig, MainServer, SrcConfig

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(
            "app_server.log",
            encoding="utf-8",
        ),
    ],
)

logger = logging.getLogger(__name__)

SOURCE_URL = os.getenv("SOURCE_URL", "")
DATABASE_HOST = os.getenv("DATABASE_HOST", "localhost")
DATABASE_PORT = int(os.getenv("DATABASE_PORT", 20433))
DATABASE_USERNAME = os.getenv("DATABASE_USERNAME", "user")
DATABASE_PASSWORD = os.getenv("DATABASE_PASSWORD", "password")
DATABASE_NAME = os.getenv("DATABASE_NAME", "demo_db")


async def main():
    try:
        server_instance = MainServer(logger=logger)
        logger.info("Сервер запущен")

        while True:
            src_config = SrcConfig(src_url=SOURCE_URL, timeout=30)
            db_config = DBConfig(
                host=DATABASE_HOST,
                port=DATABASE_PORT,
                user=DATABASE_USERNAME,
                password=DATABASE_PASSWORD,
                database=DATABASE_NAME,
            )
            await server_instance.iteration(src_config, db_config)
            await asyncio.sleep(60)

    except KeyboardInterrupt:
        logger.info("Сервер остановлен пользователем")
    except Exception as e:
        logger.error(f"Произошла ошибка: {e}")


if __name__ == "__main__":
    asyncio.run(main())
