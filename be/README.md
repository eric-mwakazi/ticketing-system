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
| `AZURE_KEY_VAULT_NAME` | none | Key Vault holding the blob settings |
| `AZURE_TENANT_ID`, `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET` | none | Service principal used to read the vault |
| `MAX_UPLOAD_MB` | `100` | Max upload size |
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

## Files (Azure Blob Storage)

Both endpoints need the `skey` header.

Each blob setting is looked up in this order: Azure Key Vault
(`read_keyVault`), then the same name in `.env`, then the default. Values are
cached in memory once all of them load.

| Vault secret / `.env` name | Default |
| -------------------------- | ------- |
| `BLOB-STORAGE-URL` / `BLOB_STORAGE_URL` | required, e.g. `https://<account>.blob.core.windows.net` |
| `BLOB-ACCOUNT-NAME` / `BLOB_ACCOUNT_NAME` | required |
| `BLOB-ACCOUNT-KEY` / `BLOB_ACCOUNT_KEY` | required, signs SAS keys |
| `BLOB-CONTAINER` / `BLOB_CONTAINER` | `attachments` (created on first upload) |
| `BLOB-SAS-EXPIRE-MINUTES` / `BLOB_SAS_EXPIRE_MINUTES` | `15` |

The vault is only queried when `AZURE_KEY_VAULT_NAME` is set; the service
principal (`AZURE_*`) needs `get` permission on secrets. If a required value
is missing everywhere, or the vault is unreachable and `.env` has no value,
the file endpoints return 503 naming the missing settings. The server keeps
running.

| Endpoint | Description |
| -------- | ----------- |
| `POST /api/files` | Multipart field `file`. Allowed: jpg, png, gif, webp, pdf, mp4, webm, mov. Returns `data.url` (blob URL, not directly readable). |
| `GET /api/files/sas?url=<blob url>` | Returns `data.sasKey`, `data.sasUrl` (open this) and `data.expiresAt`. Read-only, short-lived. |

Blobs are stored as `<container>/<userId>/<uuid>.<ext>`. Customers can only
get a SAS key for their own uploads; support and admin users can get one for
any file.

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
