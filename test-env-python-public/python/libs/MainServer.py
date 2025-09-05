import asyncio
import os
from datetime import datetime
from json import JSONDecodeError
from logging import Logger
from typing import Dict, List, Optional, TypedDict

import asyncpg
from aiohttp import (ClientError, ClientResponseError, ClientSession,
                     ClientTimeout)


class SrcConfig(TypedDict):
    src_url: str
    timeout: Optional[int]


class DBConfig(TypedDict):
    host: str
    port: int
    user: str
    password: str
    database: str


class ServerResponse(TypedDict):
    ts: int
    group_name: str
    cnt: int


class PreparedData(TypedDict):
    group_name: str
    cnt: int
    from_ts: int
    to_ts: int


class MainServer:
    """Основной класс сервера приложений.

    Реализует обращение к источнику, обработку и запись в БД.
    """

    def __init__(self, logger: Optional[Logger] = None) -> None:
        self.logger = logger or Logger(__name__)

    def _load_last_success_time(self) -> int:
        """Загрузка времени последней успешной обработки из файла"""
        try:
            if os.path.exists("last_success_time.txt"):
                with open("last_success_time.txt", "r") as f:
                    return int(f.read().strip())
        except Exception as e:
            self.logger.error(f"Ошибка загрузки времени последней обработки: {e}")
        return 0

    def _save_last_success_time(self, timestamp: int) -> None:
        """Сохранение времени последней успешной обработки в файл"""
        try:
            with open("last_success_time.txt", "w") as f:
                f.write(str(timestamp))
        except Exception as e:
            self.logger.error(f"Ошибка сохранения времени последней обработки: {e}")

    async def get_data(
        self, src_url: str, from_ts: int, to_ts: int, timeout: Optional[int] = 30
    ) -> Optional[List[ServerResponse]]:
        """Читает данные из Web API источника с обработкой ошибок.

        Args:
            src_url: URL источника данных с параметрами фильтрации.
            from_ts: Начало периода (включая).
            to_ts: Окончание периода (не включая).
            timeout: Таймаут запроса в секундах.

        Returns:
            List[ServerResponse] или None в случае ошибки.
        """
        try:
            url_with_params = f"{src_url}?from_ts={from_ts}&to_lt={to_ts}"

            async with ClientSession() as session:
                async with session.get(
                    url_with_params, timeout=ClientTimeout(total=timeout)
                ) as response:
                    response.raise_for_status()
                    data: List[ServerResponse] = await response.json()
                    self.logger.info(f"Получено {len(data)} строк данных")
                    return data

        except ClientResponseError as e:
            self.logger.error(
                f"HTTP ошибка при получении данных: {e.status} - {e.message}"
            )
            return None
        except ClientError as e:
            self.logger.error(f"Сетевая ошибка при получении данных: {e}")
            return None
        except JSONDecodeError as e:
            self.logger.error(f"Ошибка парсинга JSON: {e}")
            return None
        except asyncio.TimeoutError:
            self.logger.error(f"Таймаут запроса к источнику: {timeout} секунд")
            return None
        except Exception as e:
            self.logger.error(f"Неожиданная ошибка при получении данных: {e}")
            return None

    async def prepare_data(
        self, raw_data: List[ServerResponse], from_ts: int, to_ts: int
    ) -> List[PreparedData]:
        """Обрабатывает прочитанные данные - группирует по group_name и суммирует cnt.

        Args:
            raw_data: Массив входящих строк данных.
            from_ts: Метка времени начала периода.
            to_ts: Метка времени окончания периода.

        Returns:
            List[PreparedData]: Список подготовленных данных.
        """
        # Группируем данные по group_name и суммируем cnt
        grouped_data: Dict[str, int] = {}
        for row in raw_data:
            group_name = row["group_name"]
            cnt = row["cnt"]
            if group_name in grouped_data:
                grouped_data[group_name] += cnt
            else:
                grouped_data[group_name] = cnt

        # Преобразуем в список PreparedData
        result: List[PreparedData] = []
        for group_name, total_cnt in grouped_data.items():
            result.append(
                {
                    "group_name": group_name,
                    "cnt": total_cnt,
                    "from_ts": from_ts,
                    "to_ts": to_ts,
                }
            )

        return result

    async def save_data(
        self, prepared_data: List[PreparedData], db_config: DBConfig
    ) -> bool:
        """Записывает обработанные данные в БД с обработкой ошибок.

        Args:
            prepared_data: Данные для сохранения в БД.
            db_config: Конфигурация базы данных.

        Returns:
            bool: True если запись успешна, False в случае ошибки.
        """
        if not prepared_data:
            self.logger.warning("Нет данных для сохранения")
            return True

        conn = None
        try:
            conn = await asyncpg.connect(
                user=db_config["user"],
                password=db_config["password"],
                database=db_config["database"],
                host=db_config["host"],
                port=db_config["port"],
            )

            # Используем executemany для пакетной вставки
            await conn.executemany(
                """INSERT INTO demo_schema.demo_data (group_name, cnt, from_ts, to_ts) 
                   VALUES ($1, $2, to_timestamp($3), to_timestamp($4))""",
                [
                    (item["group_name"], item["cnt"], item["from_ts"], item["to_ts"])
                    for item in prepared_data
                ],
            )

            self.logger.info(f"Успешно записано {len(prepared_data)} записей в БД")
            return True

        except asyncpg.PostgresError as e:
            self.logger.error(f"Ошибка при сохранении данных в БД: {e}")
            return False
        except Exception as e:
            self.logger.error(f"Неожиданная ошибка при работе с БД: {e}")
            return False
        finally:
            if conn:
                await conn.close()

    async def iteration(self, src_config: SrcConfig, db_config: DBConfig) -> bool:
        """Выполняет полную итерацию обработки данных.

        Args:
            src_config: Конфигурация источника.
            db_config: Конфигурация базы данных.

        Returns:
            bool: True если итерация выполнена успешно.
        """
        self.logger.info("Начинается обработка данных")

        last_time = self._load_last_success_time()
        current_time = int(datetime.now().timestamp())

        try:
            # Получаем данные с фильтрацией по времени
            raw_data = await self.get_data(
                src_config["src_url"],
                last_time,
                current_time,
                src_config.get("timeout", 30),
            )

            if raw_data is None:
                self.logger.error("Не удалось получить данные от источника")
                return False

            if not raw_data:
                self.logger.warning("Получен пустой массив данных")
                # Сохраняем время даже для пустого ответа
                self._save_last_success_time(current_time)
                return True

            # Подготавливаем данные (группируем и суммируем)
            prepared_data = await self.prepare_data(raw_data, last_time, current_time)

            success = await self.save_data(prepared_data, db_config)

            if success:
                self._save_last_success_time(current_time)
                self.logger.info("Данные обработаны и сохранены успешно")
            else:
                self.logger.error("Ошибка при сохранении данных")

            return success

        except Exception as e:
            self.logger.error(f"Критическая ошибка во время итерации: {e}")
            return False
