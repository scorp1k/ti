import MainServer from "./libs/MainServer.js";

// Конфигурация
const config = {
  src: {
    url: process.env.SRC_URL || "http://localhost:8040/api/read",
    timeout: parseInt(process.env.SRC_TIMEOUT) || 5000,
  },
  trg: {
    host: process.env.DB_HOST || "localhost",
    port: parseInt(process.env.DB_PORT) || 20432,
    login: process.env.DB_USER || "user",
    password: process.env.DB_PASSWORD || "password",
    db: process.env.DB_NAME || "demo_db",
  },
};

async function main() {
  const server = new MainServer();

  console.log("Запуск сервера приложений...");

  // Выполняем одну итерацию
  const result = await server.iteration(config.src, config.trg);

  if (result.success) {
    console.log("Итерация завершена успешно");
    process.exit(0);
  } else {
    console.error("Итерация завершена с ошибкой:", result.error);
    process.exit(1);
  }
}

main();
