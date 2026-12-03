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
| `JWT_SECRET`   | none (required)              | Secret used to sign tokens  |
| `JWT_EXPIRE_MINUTES` | `60`                  | Token lifetime              |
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

## Auth

| Endpoint | Auth | Description |
| -------- | ---- | ----------- |
| `POST /api/auth/signup` | none | Body `{name, email, password}` (password 8-72 chars). Creates a `customer` user. |
| `POST /api/auth/login` | none | Body `{email, password}`. Returns `data.idToken`. |
| `POST /api/auth/logout` | `skey` header | Revokes the token (stored in `revoked_tokens` until it expires). |

Send the `idToken` in a request header named `skey` (no `Bearer` prefix).

Generate a `JWT_SECRET` with
`python -c "import secrets; print(secrets.token_urlsafe(48))"`.

## Database schema

Tables are created automatically on every start if they don't exist.
Existing tables are not altered.

### Relations

```mermaid
erDiagram
    USERS ||--o{ TICKETS : "creates (created_by_id)"
    USERS |o--o{ TICKETS : "is assigned (assigned_to_id)"
    TICKETS ||--o{ TICKET_STATUS_HISTORY : "has"
    USERS ||--o{ TICKET_STATUS_HISTORY : "changed_by_id"

    USERS {
        int id PK
        string name
        string email UK
        string password_hash
        string role "customer | support | admin"
        bool is_available
        datetime created_at
    }
    TICKETS {
        int id PK
        string title
        text description
        string status "todo | in_progress | in_review | closed"
        int created_by_id FK
        int assigned_to_id FK "nullable"
        datetime created_at
        datetime updated_at
        datetime closed_at "nullable"
    }
    TICKET_STATUS_HISTORY {
        int id PK
        int ticket_id FK
        string from_status "nullable"
        string to_status
        int changed_by_id FK
        datetime changed_at
    }
```

### Ticket flow

```mermaid
flowchart LR
    A([User logs in]) --> B[Files a ticket]
    B --> C{Available<br/>support person?}
    C -- yes --> D[Assign to support user<br/>assigned_to_id set]
    C -- no --> E[Stays unassigned]
    D --> F[todo]
    E --> F
    F --> G[in_progress]
    G --> H[in_review]
    H --> I[closed]
    H -. changes needed .-> G
```

Every status change adds a row to `ticket_status_history`.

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
