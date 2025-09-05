import fs from "fs";
import path from "path";
import pg from "pg";

const { Client } = pg;

export default class MainServer {
  constructor() {
    this.lastSuccessfulTime = this.loadLastSuccessfulTime();
  }

  // Загрузка времени последнего успешного выполнения
  loadLastSuccessfulTime() {
    const timeFile = path.resolve("./last_successful_time.txt");
    try {
      if (fs.existsSync(timeFile)) {
        return parseInt(fs.readFileSync(timeFile, "utf8"));
      }
    } catch (error) {
      console.error("Ошибка чтения файла времени:", error.message);
    }
    return 0;
  }

  // Сохранение времени последнего успешного выполнения
  saveLastSuccessfulTime(time) {
    const timeFile = path.resolve("./last_successful_time.txt");
    try {
      fs.writeFileSync(timeFile, time.toString());
    } catch (error) {
      console.error("Ошибка записи файла времени:", error.message);
    }
  }

  // Чтение данных из Web API источника
  async getData(srcUrl, timeout = 1000) {
    const currentTime = Math.floor(Date.now() / 1000);
    const params = new URLSearchParams({
      from_ge: this.lastSuccessfulTime.toString(),
      to_lt: currentTime.toString(),
    });

    const urlWithParams = `${srcUrl}?${params.toString()}`;

    console.log(
      `[${new Date().toISOString()}] Запрос данных из: ${urlWithParams}`
    );

    try {
      const response = await fetch(urlWithParams, {
        timeout,
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
        },
      });

      if (!response.ok) {
        throw new Error(
          `HTTP ошибка: ${response.status} ${response.statusText}`
        );
      }

      const data = await response.json();
      console.log(
        `[${new Date().toISOString()}] Получено ${data.length} строк данных`
      );
      return data;
    } catch (error) {
      console.error(
        `[${new Date().toISOString()}] Ошибка получения данных:`,
        error.message
      );
      throw error;
    }
  }

  // Обработка прочитанных данных
  prepareData(dataIn, from_ts, to_ts) {
    if (!dataIn || !Array.isArray(dataIn)) {
      console.log(`[${new Date().toISOString()}] Нет данных для обработки`);
      return [];
    }

    // Группировка данных по group_name и суммирование cnt
    const groupedData = dataIn.reduce((acc, row) => {
      if (!row || !row.group_name || row.cnt === undefined) {
        console.warn(
          `[${new Date().toISOString()}] Пропущена некорректная строка:`,
          row
        );
        return acc;
      }

      const key = row.group_name;
      if (!acc[key]) {
        acc[key] = {
          group_name: key,
          cnt: 0,
          from_ts: from_ts,
          to_ts: to_ts,
        };
      }
      acc[key].cnt += parseInt(row.cnt) || 0;
      return acc;
    }, {});

    const result = Object.values(groupedData);
    console.log(
      `[${new Date().toISOString()}] Обработано ${result.length} групп данных`
    );
    return result;
  }

  // Запись обработанных данных в БД
  async saveData(trgConfig, dataIn) {
    console.log("Данные для записи в БД: ", dataIn);
    if (!dataIn || dataIn.length === 0) {
      console.log(`[${new Date().toISOString()}] Нет данных для записи в БД`);
      return 0;
    }

    const client = new Client({
      host: trgConfig.host,
      port: trgConfig.port,
      user: trgConfig.login,
      password: trgConfig.password,
      database: trgConfig.db,
    });

    try {
      await client.connect();
      console.log(`[${new Date().toISOString()}] Подключение к БД установлено`);

      let insertedCount = 0;

      // Пакетная вставка данных
      for (const row of dataIn) {
        const query = `
          INSERT INTO demo_schema.demo_data (from_ts, to_ts, group_name, cnt)
          VALUES (to_timestamp($1), to_timestamp($2), $3, $4)
        `;

        const values = [row.from_ts, row.to_ts, row.group_name, row.cnt];

        await client.query(query, values);
        insertedCount++;
      }

      console.log(
        `[${new Date().toISOString()}] Вставлено ${insertedCount} строк в БД`
      );
      return insertedCount;
    } catch (error) {
      console.error(
        `[${new Date().toISOString()}] Ошибка записи в БД:`,
        error.message
      );
      throw error;
    } finally {
      await client.end();
    }
  }

  // Выполнение итерации обработки
  async iteration(srcConfig, trgConfig) {
    const startTime = new Date();
    console.log(`\n[${startTime.toISOString()}] Начало выполнения итерации`);

    try {
      const currentTime = Math.floor(Date.now() / 1000);

      // Чтение данных
      const dataRaw = await this.getData(srcConfig.url, srcConfig.timeout);

      // Подготовка данных
      const dataPrepared = this.prepareData(
        dataRaw,
        this.lastSuccessfulTime,
        currentTime
      );

      // Запись данных
      const insertedCount = await this.saveData(trgConfig, dataPrepared);

      // Сохранение времени успешного выполнения
      this.saveLastSuccessfulTime(currentTime);
      this.lastSuccessfulTime = currentTime;

      const endTime = new Date();
      const duration = (endTime - startTime) / 1000;

      console.log(`[${endTime.toISOString()}] Завершение выполнения итерации`);
      console.log(
        `[${endTime.toISOString()}] Время выполнения: ${duration.toFixed(
          2
        )} секунд`
      );
      console.log(
        `[${endTime.toISOString()}] Обработано строк: ${dataRaw.length}`
      );
      console.log(
        `[${endTime.toISOString()}] Вставлено групп: ${insertedCount}`
      );

      return {
        success: true,
        processed: dataRaw.length,
        inserted: insertedCount,
        duration: duration,
      };
    } catch (error) {
      const errorTime = new Date();
      console.error(
        `[${errorTime.toISOString()}] Ошибка выполнения итерации:`,
        error.message
      );

      return {
        success: false,
        error: error.message,
        processed: 0,
        inserted: 0,
      };
    }
  }
}
