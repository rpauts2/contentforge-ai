# ContentForge AI

> Двойная фабрика контента: AI-фабрика статей + AI-фабрика цифровых продуктов из одного дашборда.

ContentForge AI — это монорепозиторий, который объединяет два независимых конвейера контента:

1. **ArticleForge** — генерация и (в будущих итерациях) автопубликация статей под разные ниши.
2. **ProductForge** — генерация цифровых продуктов (PDF-гайды, чек-листы, обложки) и автопубликация на Etsy/Creative Market.

Обе системы работают параллельно, используют общий AI Engine с ротацией провайдеров (Anthropic, OpenAI, Groq, Gemini и любые OpenAI-совместимые), общую БД (PostgreSQL) и общий планировщик задач (APScheduler).

## Состав репозитория

```
contentforge-ai/
├── backend/        FastAPI + SQLAlchemy + Alembic + APScheduler
├── bot/            Telegram-бот (python-telegram-bot)
├── web/            Next.js 14 дашборд (App Router, TypeScript)
├── docker-compose.yml
└── .github/workflows/ci.yml
```

## Текущий статус — MVP-скелет (Этап 1 из ТЗ)

Что **уже работает в этом скелете**:

- Структура монорепо (backend / bot / web).
- Модели БД для всех сущностей из ТЗ: `niches`, `articles`, `products`, `news`, `tasks`, `analytics`.
- AI Engine с единым интерфейсом и провайдерами Anthropic / OpenAI / Groq / Gemini, режимы `free` и `paid`, ротация при ошибках.
- 5-слойные «божественные» промпты + 3 ниши из ТЗ (крипта / бизнес / здоровье).
- FastAPI-эндпоинты для ручной генерации статьи и продукта.
- Скелет планировщика APScheduler с задачами из ТЗ (новости, генерация, публикация, аналитика).
- Скелет Telegram-бота с командами `/start /articles /products /niches /news /stats`.
- Скелет Next.js-дашборда (страницы articles / products / niches / analytics).
- Docker Compose: postgres + backend + bot + web.
- CI: lint (ruff) + typecheck (mypy для backend, tsc для web).

Что **намеренно оставлено заглушками** (наращиваем в следующих итерациях):

- `NewsScraper` — есть интерфейс, но реальные источники (Google News, NewsAPI, RSS, Twitter/X, Reddit) не подключены.
- `Publisher` для TextBroker / Advego / Etsy — интерфейс есть, реальные интеграции отложены (см. раздел «Юридические замечания»).
- Реальная генерация PDF и обложек через Stable Diffusion — есть только заглушки.
- Веб-дашборд показывает данные, но без авторизации и с минимальным UI.

## Юридические и практические замечания

Перед включением реальной автопубликации нужно учесть:

- **TextBroker / Advego / Кворк** не имеют публичного API для авторов и запрещают AI-сгенерированный контент в правилах. Любая автоматизация через Selenium/Playwright идёт против ToS, аккаунты регулярно банят. Для production-режима нужны прокси, ротация аккаунтов и/или ручной апрув.
- **Etsy** с 2024 года требует, чтобы цифровые продукты были созданы продавцом. Массовая публикация AI-контента приводит к волнам банов. Etsy API доступен (приложение нужно ревьюить), но политика жёсткая.
- **Medium** закрыл публичный API для постинга — остался только RSS-импорт.
- «Сгенерированные, но реалистичные» цитаты экспертов — это фабрикация; для серьёзных площадок безопаснее парсить настоящие публичные цитаты.

## Быстрый старт (локально)

```bash
cp .env.example .env
# заполни нужные ключи (хотя бы один AI-провайдер)
docker compose up --build
```

После запуска:

- API: http://localhost:8000 (Swagger: http://localhost:8000/docs)
- Web-дашборд: http://localhost:3000
- Postgres: localhost:5432

### Без Docker (для разработки)

```bash
# backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload

# bot
cd bot
pip install -r requirements.txt
python -m bot.main

# web
cd web
npm install
npm run dev
```

## Конфигурация AI-провайдеров

В `.env` указываешь любые ключи — ContentForge сам выберет доступного провайдера по приоритету:

| Режим | Провайдер | Переменная | Бесплатно? |
|-------|-----------|-----------|------------|
| paid  | Anthropic Claude | `ANTHROPIC_API_KEY` | нет |
| paid  | OpenAI GPT       | `OPENAI_API_KEY`    | нет |
| free  | Groq (Llama 3)   | `GROQ_API_KEY`      | да (бесплатный tier) |
| free  | Google Gemini    | `GEMINI_API_KEY`    | да (бесплатный tier) |
| any   | OpenAI-совместимый кастомный | `CUSTOM_OPENAI_BASE_URL` + `CUSTOM_OPENAI_API_KEY` | зависит |

Режим переключается в `.env` через `AI_MODE=free|paid|auto`.

## Деплой в прод

См. [`deploy/README.md`](deploy/README.md) — три поддерживаемых варианта:

- **Hetzner VPS + Docker Compose** (€4.50/мес, нужен домен): `curl -fsSL https://raw.githubusercontent.com/rpauts2/contentforge-ai/main/deploy/hetzner-setup.sh | bash`
- **Fly.io** (free-tier достаточно для MVP): `fly deploy -c deploy/fly/backend.toml --dockerfile backend/Dockerfile --context backend`
- **Railway** (1-click из дашборда Railway, ~$15/мес)

Шаблон prod-окружения — [`.env.prod.example`](.env.prod.example).

## Лицензия

MIT — см. [LICENSE](LICENSE).
