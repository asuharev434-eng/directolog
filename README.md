# Directolog MVP

Telegram-first MVP for repeated Yandex Direct setup across different business niches.

The system collects a site URL and campaign constraints in Telegram, analyzes the site, builds a Search + RSYA media plan, routes risky actions through a policy gate, and can apply approved changes through Yandex Direct API when project credentials are provided.

## Safety notes

- Rotate any Telegram or OpenAI token pasted into chat before running the app.
- Store secrets in `.env.local` or the shell environment only. `.env.local` is ignored by git.
- Yandex tokens are encrypted before they are persisted in PostgreSQL.
- LLM agents only propose actions. Yandex mutations go through `PolicyEngine` and the deterministic Direct executor.

## Local setup

```bash
cp .env.example .env.local
# fill TELEGRAM_BOT_TOKEN, OPENAI_API_KEY, APP_SECRET_KEY
docker compose up -d postgres redis
uv sync --extra dev
uv run alembic upgrade head
uv run python main.py api
uv run python main.py bot
uv run celery -A directolog.workers.celery_app worker -l info
uv run celery -A directolog.workers.celery_app beat -l info
```

If `uv` is not installed, use a virtual environment and install the project with `pip install -e ".[dev]"`.

## Runtime commands

```bash
python main.py api      # FastAPI on PORT or 8000
python main.py bot      # Telegram long polling
python main.py worker   # Celery worker
python main.py beat     # Celery beat
```

## Telegram flow

1. `/start`
2. `/new`
3. Send the site URL.
4. Answer region, budget, goal, target CPA, forbidden topics, geography.
5. Optionally provide Yandex OAuth token, client login, and Metrica counter.
6. Review the generated media plan.
7. Approve actions in Telegram before risky mutations execute.

Without Yandex credentials, the bot returns media plans and recommendations only.
