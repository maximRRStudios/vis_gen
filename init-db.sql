-- Инициализация базы данных для VisGen
-- База данных уже создана через переменную окружения POSTGRES_DB=vis_gen
-- Этот файл может содержать дополнительные настройки

-- Включаем расширение для UUID (если нужно)
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Создаем схему, если требуется
-- CREATE SCHEMA IF NOT EXISTS vis_gen_schema;