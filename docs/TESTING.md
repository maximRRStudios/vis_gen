# Тестирование

В этом документе описаны подходы к тестированию в проекте VisGen, инструкции по запуску тестов и рекомендации по написанию новых тестов.

## Обзор

Проект использует pytest для тестирования с поддержкой асинхронных тестов через pytest-asyncio. Тестовое покрытие включает:

- **API тесты** - тестирование HTTP эндпоинтов FastAPI
- **Репозитории** - тестирование работы с базой данных
- **Исключения** - тестирование иерархии пользовательских исключений
- **Retry логика** - тестирование механизма повторных попыток
- **Unit-тесты** - тестирование отдельных компонентов

## Структура тестов

```
tests/
├── conftest.py              # Общие фикстуры и настройки
├── test_api.py              # Тесты API эндпоинтов
├── test_exceptions.py       # Тесты исключений
├── test_repositories.py     # Тесты репозиториев
├── test_retry.py           # Тесты retry логики
└── .pytest_cache/          # Кэш pytest
```

## Запуск тестов

### Базовый запуск

```bash
# Запуск всех тестов
pytest

# Запуск с подробным выводом
pytest -v

# Запуск конкретного файла тестов
pytest tests/test_api.py

# Запуск конкретного тестового класса
pytest tests/test_api.py::TestHealthEndpoints

# Запуск конкретного теста
pytest tests/test_api.py::TestHealthEndpoints::test_health_endpoint
```

### Запуск с покрытием кода

Проект настроен на автоматический сбор покрытия кода через pytest-cov:

```bash
# Запуск с отчетом о покрытии
pytest --cov=src --cov-report=term-missing

# Генерация HTML отчета
pytest --cov=src --cov-report=html
```

Отчет будет сохранен в директории `htmlcov/`. Откройте `htmlcov/index.html` в браузере для просмотра детального отчета.

### Запуск определенных категорий тестов

```bash
# Только API тесты
pytest -k "api"

# Только тесты репозиториев
pytest -k "repository"

# Исключить интеграционные тесты
pytest -k "not integration"
```

## Конфигурация тестов

### Переменные окружения

Тесты автоматически устанавливают переменную окружения `TESTING=true`, что позволяет приложению переключаться в тестовый режим. В этом режиме:

- Используется in-memory SQLite база данных вместо PostgreSQL
- Rate limiting отключен или имеет увеличенные лимиты
- Аутентификация может быть отключена для определенных тестов

### База данных для тестов

Тесты используют SQLite in-memory базу данных для изоляции и скорости. Все таблицы создаются перед каждым тестом и удаляются после него.

**Фикстура `test_db_session`** предоставляет свежую сессию базы данных для каждого теста.

### Моки и патчи

Для изоляции тестов от внешних зависимостей используются моки:

- **Fal.ai API** - мокируется через `mock_fal_client`
- **Репозитории** - мокируются через `mock_user_repository`, `mock_task_repository`, `mock_webhook_repository`
- **Провайдеры** - мокируется `provider_manager`

## Фикстуры

### Основные фикстуры

| Фикстура | Назначение | Область видимости |
|----------|------------|-------------------|
| `test_db_session` | Сессия базы данных для тестов | function |
| `test_client` | FastAPI TestClient с подмененными зависимостями | function |
| `mock_fal_client` | Мок Fal.ai клиента и provider_manager | function |
| `mock_user_repository` | Мок репозитория пользователей | function |
| `mock_task_repository` | Мок репозитория задач генерации | function |
| `mock_webhook_repository` | Мок репозитория вебхуков | function |
| `test_api_key` | Тестовый API ключ | function |
| `test_user_data` | Тестовые данные пользователя | function |
| `test_generation_task_data` | Тестовые данные задачи генерации | function |
| `test_webhook_data` | Тестовые данные вебхука | function |

### Использование фикстур в тестах

```python
import pytest

class TestExample:
    def test_with_fixtures(self, test_client, mock_fal_client):
        # test_client - HTTP клиент для тестирования API
        # mock_fal_client - мок внешнего API
        response = test_client.get("/health")
        assert response.status_code == 200
    
    @pytest.mark.asyncio
    async def test_async_with_db(self, test_db_session):
        # test_db_session - асинхронная сессия базы данных
        async with test_db_session.begin():
            # Работа с базой данных
            pass
```

## Написание новых тестов

### Структура тестового файла

```python
"""Модуль тестов для [компонента]"""

import pytest
from unittest.mock import AsyncMock, patch

class TestComponent:
    """Тесты для компонента [название]"""
    
    def test_sync_function(self):
        """Тест синхронной функции"""
        # Arrange
        # Act
        # Assert
        pass
    
    @pytest.mark.asyncio
    async def test_async_function(self):
        """Тест асинхронной функции"""
        # Arrange
        # Act
        # Assert
        pass
```

### Тестирование API эндпоинтов

```python
import pytest

class TestUserEndpoints:
    """Тесты пользовательских эндпоинтов"""
    
    def test_get_user_balance(self, test_client, mock_user_repository):
        # Настройка мока
        mock_user_repository.get_by_api_key.return_value = AsyncMock(
            id="123", external_user_id="test", balance=1000
        )
        
        # Вызов API
        response = test_client.get(
            "/api/v1/user/balance",
            headers={"X-API-Key": "test-key"}
        )
        
        # Проверки
        assert response.status_code == 200
        assert response.json()["balance"] == 1000
```

### Тестирование репозиториев

```python
import pytest
from src.domain.entities.user import User

class TestUserRepository:
    """Тесты репозитория пользователей"""
    
    @pytest.mark.asyncio
    async def test_create_user(self, test_db_session):
        from src.infrastructure.repositories.user_repository_impl import UserRepositoryImpl
        
        repo = UserRepositoryImpl(test_db_session)
        user = User(external_user_id="test", email="test@example.com")
        
        # Создание пользователя
        created = await repo.create(user)
        
        # Проверки
        assert created.id is not None
        assert created.external_user_id == "test"
```

### Тестирование асинхронного кода

Используйте декоратор `@pytest.mark.asyncio` для асинхронных тестов:

```python
import pytest

@pytest.mark.asyncio
async def test_async_operation():
    result = await some_async_function()
    assert result == expected
```

### Параметризованные тесты

```python
import pytest

@pytest.mark.parametrize("input_value,expected", [
    (1, 2),
    (2, 4),
    (3, 6),
])
def test_multiply_by_two(input_value, expected):
    assert input_value * 2 == expected
```

## Пропуск тестов

Иногда тесты нужно пропустить:

```python
@pytest.mark.skip(reason="Тест требует внешнего API")
def test_external_api():
    pass

@pytest.mark.skipif(os.environ.get("CI") == "true", reason="Не запускать в CI")
def test_local_only():
    pass
```

## Best Practices

### 1. Изоляция тестов
- Каждый тест должен быть независимым
- Используйте транзакции или откат изменений после теста
- Мокируйте все внешние зависимости

### 2. Читаемость
- Используйте понятные имена тестов
- Разделяйте тест на секции Arrange-Act-Assert
- Добавляйте docstrings к тестовым классам и методам

### 3. Покрытие кода
- Стремитесь к высокому покрытию критических компонентов
- Тестируйте как happy path, так и edge cases
- Тестируйте обработку ошибок и исключительных ситуаций

### 4. Производительность
- Используйте in-memory базу данных для unit-тестов
- Избегайте ненужных сетевых вызовов
- Группируйте тесты по категориям для параллельного запуска

## Интеграционные тесты

Для интеграционных тестов с реальными сервисами создайте отдельную директорию `tests/integration/`:

```python
# tests/integration/test_external_api.py
import pytest

@pytest.mark.integration
class TestExternalAPI:
    """Интеграционные тесты с внешним API"""
    
    def test_real_api_call(self):
        # Тесты с реальными вызовами API
        # Запускаются только при наличии соответствующих переменных окружения
        pass
```

Запуск интеграционных тестов:

```bash
# Запуск только интеграционных тестов
pytest -m integration

# Пропуск интеграционных тестов
pytest -m "not integration"
```

## Отладка тестов

### Логирование в тестах

```python
import logging

def test_with_logging(caplog):
    caplog.set_level(logging.INFO)
    
    # Выполнение теста
    result = some_function()
    
    # Проверка логов
    assert "Expected log message" in caplog.text
```

### Отладка с pdb

```python
def test_with_debugger():
    import pdb; pdb.set_trace()  # Точка останова
    # Выполнение теста
```

### Просмотр детального вывода

```bash
pytest -v --tb=short  # Короткий traceback
pytest -v --tb=long   # Подробный traceback
pytest -v --tb=none   # Без traceback
```

## CI/CD интеграция

Тесты автоматически запускаются в CI/CD пайплайне. Конфигурация включает:

1. **Установка зависимостей** через uv
2. **Запуск линтеров** (ruff, black, mypy)
3. **Запуск тестов** с покрытием кода
4. **Проверка покрытия** (минимальный порог 80%)

Пример конфигурации GitHub Actions:

```yaml
name: Tests
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v3
      - run: uv sync --dev
      - run: uv run pytest --cov=src --cov-fail-under=80
```

## Полезные команды

```bash
# Запуск тестов с генерацией JUnit отчета
pytest --junitxml=test-results.xml

# Запуск тестов в параллельном режиме
pytest -n auto

# Запуск тестов с профилированием
pytest --profile

# Просмотр доступных фикстур
pytest --fixtures

# Запуск тестов и сортировка по времени выполнения
pytest --durations=10
```

## Решение проблем

### 1. Ошибка "Event loop is closed"
Убедитесь, что используете `@pytest.mark.asyncio` для асинхронных тестов и правильную фикстуру `event_loop`.

### 2. Ошибка "Database is locked" (SQLite)
Используйте `connect_args={"check_same_thread": False}` в конфигурации engine.

### 3. Ошибка "Fixture not found"
Проверьте, что фикстура определена в `conftest.py` или импортирована правильно.

### 4. Медленные тесты
- Используйте моки для внешних API
- Оптимизируйте создание/удаление тестовых данных
- Рассмотрите использование кэширования фикстур

## Дополнительные ресурсы

- [Документация pytest](https://docs.pytest.org/)
- [pytest-asyncio](https://pytest-asyncio.readthedocs.io/)
- [pytest-cov](https://pytest-cov.readthedocs.io/)
- [Testing FastAPI](https://fastapi.tiangolo.com/tutorial/testing/)