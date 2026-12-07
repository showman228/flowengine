# AGENTS.md — FlowEngine

## 1. О проекте

**FlowEngine** — асинхронный движок автоматизации рабочих процессов (аналог n8n) на Python.
Проект строится поэтапно: сначала пишется и тестируется изолированное ядро выполнения DAG-графов (`app/engine/`), затем поверх него подключаются FastAPI, PostgreSQL, планировщик (`cron`) и распределённые воркеры через RabbitMQ.

### Стек (из `pyproject.toml`)
- **Язык и менеджер пакетов:** Python `>=3.14,<4`, Poetry (`pyproject.toml`, `poetry.lock`).
- **Ядро движка:** `asyncio`, `pydantic` v2, `httpx`.
- **Бэкенд и хранение (следующий этап):** `fastapi`, `uvicorn`, `sqlalchemy` (async) + `asyncpg` + `alembic`, `pydantic-settings`, `redis`.
- **Очереди и воркеры (будущий этап):** `aio-pika` / `pika` (RabbitMQ).
- **Тестирование:** `pytest`, `pytest-asyncio`.

---

## 2. Архитектура и границы слоёв

### Главные архитектурные правила
1. **Изоляция ядра (`app/engine/`):**
   - `app/engine/` — независимое ядро бизнес-логики. Внутри него **запрещены** прямые импорты `fastapi`, `sqlalchemy`, `asyncpg`, `aio_pika` и других инфраструктурных слоёв.
   - Внешние слои (`routers`, `services`, воркеры) вызывают `engine`, а не наоборот.
2. **Разделение шаблона и запуска:**
   - **Определение (`WorkflowDef`, `TaskDef`)** — неизменяемый чертёж графа (узлы, `type`, `config`, `depends_on`).
   - **Запуск (`WorkflowRun`, `TaskRun`)** — конкретное выполнение шаблона с собственными статусами (`pending -> running -> success / failed / skipped`), результатами (`output`) и ошибками.
3. **Разделение управления и исполнения:**
   - `Orchestrator` отвечает только за граф, порядок запуска, переходы состояний и передачу контекста. Он не выполняет HTTP-запросы и не отправляет сообщения напрямую.
   - `Executor` и `handlers/` отвечают за выполнение конкретной операции по ключу `type`. Позже локальный `Executor` можно заменить на отправку команд в RabbitMQ без переписывания логики графа.

### Поток данных внутри движка
`Workflow JSON -> WorkflowDef (schemas.py) -> Валидация графа (dag.py) -> Orchestrator (orchestrator.py) <-> Context / Resolver / Mapper -> Executor (executor.py) -> HandlerRegistry (handlers/registry.py) -> Конкретный Handler`

---

## 3. Структура проекта и назначение файлов

```text
flowengine/
├── AGENTS.md                 # Этот файл: архитектура, структура и правила проекта
├── pyproject.toml            # Зависимости и конфигурация Poetry
├── poetry.lock               # Зафиксированные версии зависимостей
├── docker-compose.yml        # Инфраструктура локального запуска (PostgreSQL, Redis, RabbitMQ)
├── LICENSE                   # Лицензия MIT
├── alembic/                  # Миграции базы данных PostgreSQL (Alembic)
├── tests/                    # Юнит- и интеграционные тесты (pytest / pytest-asyncio)
└── app/
    ├── core/                 # Конфигурация приложения (settings, логирование, общие утилиты)
    ├── routers/              # HTTP-маршруты FastAPI (CRUD workflow, ручной запуск, webhook)
    ├── schemas/              # Pydantic-схемы для HTTP API (запросы и ответы FastAPI)
    ├── services/             # Прикладной слой: связывает routers, repository и engine
    ├── repository/           # Слой работы с PostgreSQL (запросы через SQLAlchemy)
    ├── models/               # ORM-модели таблиц БД (Workflow, WorkflowRun, TaskRun, Trigger)
    └── engine/               # Изолированное ядро движка выполнения DAG
        ├── __init__.py
        ├── schemas.py        # Доменные модели движка: RunStatus, TaskDef, WorkflowDef, TaskRun, WorkflowRun
        ├── dag.py            # Построение и валидация графа (циклы, дубликаты, зависимости, готовые узлы)
        ├── orchestrator.py   # Главный асинхронный цикл выполнения DAG и переходов состояний
        ├── executor.py       # Точка вызова обработчика задачи (обёртка с таймаутами/ошибками)
        ├── context.py        # Хранилище результатов (output) выполненных задач в рамках WorkflowRun
        ├── resolver.py       # Разрешение выражений вида {{ tasks.<id>.output.<field> }} в config задачи
        ├── mapper.py         # Извлечение нужных полей из сырого output (Output Mapping / JSONPath)
        ├── scheduler.py      # Планировщик временных триггеров (cron, interval, once)
        └── handlers/         # Реализации конкретных типов узлов (нод)
            ├── __init__.py
            ├── base.py       # Базовый интерфейс/контракт BaseHandler (async def execute(config))
            ├── registry.py   # Реестр обработчиков: регистрация и получение handler по полю task.type
            ├── http.py       # Обработчик HTTP-запросов (http_request через httpx)
            ├── transform.py  # Преобразование и объединение данных (merge_data / transform)
            ├── template.py   # Генерация текста/сообщений по шаблону (template)
            └── telegram.py   # Отправка уведомлений в Telegram (telegram)
```

---

## 4. Детальное назначение модулей ядра (`app/engine/`)

| Файл | За что отвечает |
| :--- | :--- |
| `engine/schemas.py` | Базовые Pydantic-модели ядра (`RunStatus`, `TaskDef`, `WorkflowDef`, `TaskRun`, `WorkflowRun`). Уже содержит стартовую реализацию. |
| `engine/dag.py` | Проверяет уникальность `task.id`, отсутствие самоссылок, существование всех `depends_on` и отсутствие циклов. Вычисляет узлы, готовые к запуску на текущем шаге. |
| `engine/context.py` | Хранит `output` всех успешно завершённых задач текущего `WorkflowRun` и предоставляет доступ к вложенным полям по пути (`tasks.<id>.output...`). |
| `engine/resolver.py` | Рекурсивно проходит `task.config` перед запуском задачи и подставляет значения из `context.py` вместо шаблонов `{{ ... }}`. |
| `engine/mapper.py` | Преобразует сырой ответ хендлера в структурированный `output` по правилам маппинга (например, JSONPath), чтобы отсекать лишние поля. |
| `engine/executor.py` | Принимает задачу с уже подготовленным `resolved_config`, находит нужный хендлер в `registry.py` и безопасно выполняет его. |
| `engine/orchestrator.py` | Запускает независимые ветки графа конкурентно (`asyncio`), принимает результаты, обновляет `WorkflowRun`/`TaskRun`, пропускает потомков при падении родителя (`SKIPPED`). |
| `engine/scheduler.py` | Отбирает расписания с наступившим `next_run_at` и инициирует запуск workflow (не знает о внутреннем устройстве DAG). |
| `engine/handlers/base.py` | Задаёт единый контракт для всех нод (`BaseHandler`). |
| `engine/handlers/registry.py` | Связывает строковый тип задачи (например, `"http_request"`) с объектом обработчика. |
| `engine/handlers/{http,transform,template,telegram}.py` | Конкретные ноды: сетевые вызовы, трансформация/слияние JSON, рендер текстовых шаблонов, отправка в Telegram. |

---

## 5. Этапы развития проекта

1. **MVP ядра (текущий фокус):**
   - `engine/schemas.py` -> `dag.py` -> `handlers/` (`base`, `registry` + базовые ноды) -> `context.py` + `resolver.py` -> `executor.py` -> `orchestrator.py` -> тесты в `tests/`.
2. **API и персистентность:**
   - `app/models/`, `app/repository/`, `app/services/`, `app/schemas/`, `app/routers/`, миграции в `alembic/`.
3. **Данные и триггеры:**
   - `mapper.py` (Output Mapping), валидация схем, условное ветвление, `scheduler.py` (`cron`), webhook-триггеры.
4. **Распределённое исполнение:**
   - Разделение оркестратора и воркеров через RabbitMQ (`aio-pika`), ретраи, таймауты, идемпотентность, `docker-compose.yml`.

---

## 6. Команды разработки

- Запуск тестов: `poetry run pytest`
- Установка/обновление зависимостей: `poetry add <package>`
