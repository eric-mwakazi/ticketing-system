# Ticketing System - Backend

FastAPI service using SQLAlchemy ORM. Defaults to SQLite for local development.

## Prerequisites

- Python 3.12+
- make (optional, for the shortcuts below)

## Setup

```bash
cd be
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
```

## Configuration

Settings are read from `.env` (loaded with `python-dotenv`) via `os.getenv`.

| Variable       | Default                      | Description                 |
| -------------- | ---------------------------- | --------------------------- |
| `APP_HOST`     | `0.0.0.0`                    | Host the server binds to    |
| `APP_PORT`     | `8000`                       | Port the server listens on  |
| `DATABASE_URL` | `sqlite:///./ticketing.db`   | SQLAlchemy database URL (required) |
| `LOG_LEVEL`    | `INFO`                       | Logging level               |

To use PostgreSQL instead, set:

```
DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/dbname
```

## Run

```bash
make run          # runs style/type checks, then starts the server
# or
python run.py     # starts the server without checks
```

The server checks the database connection on startup and exits if it fails.

Verify it is up:

```bash
curl http://localhost:8000/api/healthz
# {"status":"server up"}
```

Swagger UI: http://localhost:8000/ (ReDoc: http://localhost:8000/redoc)

## Style and type checks

Ruff (lint + format, 80 char lines) and mypy (strict):

```bash
make check
ruff format .     # auto-format
```

## Layout

```
be/
├── app/
│   ├── main.py       # app + startup DB check
│   ├── config.py     # env settings
│   ├── database.py   # engine, session, Base
│   └── api/health.py # /api/healthz
├── run.py            # server entrypoint
├── Makefile
└── pyproject.toml    # ruff + mypy config
```
