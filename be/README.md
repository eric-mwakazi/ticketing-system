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
| `AWS_REGION` | none | Region used to reach Parameter Store |
| `SSM_PARAMETER_PREFIX` | none | e.g. `/ticketing/`; enables Parameter Store lookups |
| `MAX_UPLOAD_MB` | `100` | Max upload size |
| `USE_AWS_S3_AND_SSMs` | `true` | `true`: files in AWS S3, settings from SSM. `false`: files on this server, no AWS. See [Keeping files on the server](#keeping-files-on-the-server) |
| `AWS_LOCAL_S3` | `/files/<filepath>` | Local mode only: the URL files are served from, e.g. `http://localhost:8000/files/` (`<filepath>` optional) |
| `LOCAL_UPLOAD_DIR` | `uploads` | Local mode only: folder the files are written to |
| `LOCAL_URL_EXPIRE_MINUTES` | `15` | Local mode only: how long a `getsaskey` link works |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_NAME` | none | Default admin created on startup (see [Roles and the default admin](#roles-and-the-default-admin)) |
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

## Files (AWS S3)

Both endpoints need the `skey` header.

| Endpoint | Description |
| -------- | ----------- |
| `POST /api/files/postfile` | Multipart field `file`. Allowed: jpg, png, gif, webp, pdf, mp4, webm, mov. Returns `data.url` (object URL, not directly readable). |
| `POST /api/files/getsaskey` with JSON body `{"url": "<object url>"}` | Returns `data.sasUrl` (a presigned URL, open this) and `data.expiresAt`. Read-only, short-lived. |

Objects are stored as `<userId>/<uuid>.<ext>` in the bucket. Customers can
only get a URL for their own uploads; support and admin users can get one for
any file. Keep the bucket private (Block Public Access on). The bucket must
already exist; `Infra/Provision` creates it. For connecting locally and on
EC2 see `Infra/Provision/CONNECTING.md`.

### Keeping files on the server

Set `USE_AWS_S3_AND_SSMs=false` to run without AWS, for example on a laptop.
Nothing then talks to S3 or Parameter Store, and the AWS settings below are
ignored. The API stays the same:

- `POST /api/files/postfile` saves the file in `LOCAL_UPLOAD_DIR` as
  `<userId>/<uuid>.<ext>` and returns `data.url`, built from `AWS_LOCAL_S3`
  (for example `http://localhost:8000/files/1/ab12….png`).
- `POST /api/files/getsaskey` returns `data.sasUrl`: that URL plus
  `?expires=…&sig=…`. Open it in a browser or use it as an image `src`. It
  works for `LOCAL_URL_EXPIRE_MINUTES`, then stops.
- `GET /files/<filepath>` (no `/api` prefix, no `skey` header) is what serves
  the file. The signature in the link is the permission check. A link with no
  signature, a wrong one or an expired one gets `403`; a path that tries to
  leave the upload folder gets `404`.

The same access rules apply as with S3: you can get a link for your own files,
files on a ticket you created or are assigned to, and (support and admin) any
file. Ticket attachments work the same way.

Things to know:

- `AWS_LOCAL_S3` must point at `/files/`; `<filepath>` at the end is optional
  (`http://localhost:8000/files/` is the usual value); the host and
  port are up to you. Behind a proxy, put the public address there. A wrong
  value stops the backend from starting, so it is noticed straight away.
- `USE_AWS_S3_AND_SSMs` must be `true` or `false`. Anything else stops the
  backend rather than guessing which storage to use.
- Files on disk exist only on that one server. Run a single instance, back up
  `LOCAL_UPLOAD_DIR`, and use S3 for anything shared or production. The
  `uploads/` folder is git-ignored.
- Links are signed with a key derived from `JWT_SECRET`, so changing the
  secret invalidates links that were already handed out.
- Switching between modes does not move files. URLs stored on tickets from the
  other mode will not resolve.

### Settings

Each setting is looked up in this order: SSM Parameter Store (only when
`SSM_PARAMETER_PREFIX` is set), then the same name in `.env`, then the
default. Create parameters as `<prefix>/<NAME>`, e.g. `/ticketing/S3_BUCKET`
(use `SecureString` for secrets).

| Name | Default |
| ---- | ------- |
| `S3_BUCKET` | required |
| `S3_REGION` | required (falls back to `AWS_REGION`) |
| `S3_PRESIGN_EXPIRE_MINUTES` | `15` |
| `S3_ENDPOINT_URL` | none (only for MinIO/LocalStack) |
| `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` | none; the standard AWS credential chain is used (IAM role recommended) |

The app's AWS identity needs `s3:PutObject` and `s3:GetObject` on the bucket,
and `ssm:GetParameters` (plus `kms:Decrypt` for SecureString) on the
parameters. If a required setting is missing everywhere, the file endpoints
return 503 naming it. The server keeps running. Settings are cached in memory
once loaded, so restart the server after changing them.

## Teams

Users belong to teams (at most 4 each). The `teams` column on `users` holds
the list of team ids. The `teams` table starts with four teams: `frontend`,
`backend`, `marketing` and `finance`, all `active`. They are only seeded while
the table is empty, so teams you rename or add are never overwritten.

Every endpoint needs the `skey` header. Managing teams and memberships is
**admin only**; any logged-in user can list teams, and a user can view their
own teams.

| Endpoint | Who | Description |
| -------- | --- | ----------- |
| `GET /api/teams?status=active` | any user | List teams. `status` (`active` or `inactive`) is optional. |
| `POST /api/teams` | admin | Add a team. Body `{"name": "legal", "description": "..."}`. Names are trimmed, lowercased and unique. |
| `PATCH /api/teams/{team_id}` | admin | Update `name`, `description` and/or `status`. Only the fields sent change. Use `"status": "active"` to bring a team back. |
| `DELETE /api/teams/{team_id}` | admin | Remove a team. It is set to `inactive`, not deleted. |
| `POST /api/users/{user_id}/teams` | admin | Assign teams. Body `{"team_ids": [1, 2]}`. |
| `DELETE /api/users/{user_id}/teams/{team_id}` | admin | Remove one team from a user. |
| `GET /api/users/{user_id}/teams` | admin or that user | A user's teams, with each team's status. |

Rules:

- Only `active` teams can be assigned. A team that becomes inactive stays on
  the users who already have it (shown with `"status": "inactive"`) until an
  admin removes it from them. It still counts towards their 4-team limit.
- Assigning a team a user already has is ignored. If the request would take a
  user above 4 teams, nothing is assigned and the response is `409`.
- Unknown users or teams return `404`.

Signing up always creates a `customer`; admins are made with the role
endpoints below.

## Roles and the default admin

A user's role is the **name** of a row in the `roles` table. Three built-in
roles always exist: `customer` (the default for signups), `support` and
`admin`. Admins can add more roles and update them. Only an admin can manage
roles, change a user's role or list users.

| Endpoint | Who | Description |
| -------- | --- | ----------- |
| `GET /api/roles?status=active` | admin | Roles with `id`, `name`, `description`, `is_system` and `status`. Only **active** roles are listed by default; use `status=inactive` or `status=all` to see the others. Use it to fill a role picker. |
| `POST /api/roles` | admin | Add a role. Body `{"name": "reviewer", "description": "..."}`. |
| `PATCH /api/roles/{role_id}` | admin | Update `name`, `description` and/or `status` (`active` or `inactive`). Only the fields sent change. Use `"status": "active"` to bring a role back. |
| `DELETE /api/roles/{role_id}` | admin | Delete a role. Built-in roles cannot be deleted (409), nor can a role someone still has (409: give them another role first, or deactivate it instead). |
| `PATCH /api/users/{user_id}/role` | admin | Set a user's role. Body `{"role": "reviewer"}`. Only active roles can be assigned. |
| `PATCH /api/users/{user_id}/password` | admin | Set a new password. Body `{"password": "..."}`, same rules as signup. The person's current sessions end; they log in with the new password. |
| `PATCH /api/users/{user_id}/status` | admin | Body `{"status": "disabled"}` or `{"status": "active"}`. A disabled account cannot log in (`403`), its sessions end, and it cannot be assigned tickets. You cannot disable yourself (`409`). The user list shows `status`. |
| `POST /api/users` | admin | Add a person. Body `{"name", "email", "password", "role", "team_ids"}`; `role` defaults to `customer` and `team_ids` to none. The role must be active and the teams active (at most 4). Same password rules as signup. Nothing is saved if any part is refused. Returns the user, like the list does. |
| `POST /api/users/getuserbyemail` | admin | Find one user by email. Body `{"email": "ann@example.com"}`. Returns the same fields as the user list, or `404`. |
| `GET /api/users?role=support&limit=50&offset=0` | admin | List users, oldest first, with id, name, email, role, `is_available`, teams and `created_at`. `role` is optional; `limit` is 1 to 200 (default 50). The response has `total`, `limit`, `offset` and `users`. Passwords are never returned. |

Every request that changes data sends it as a **JSON body**.

Role rules:

- **Names** are trimmed and lowercased, 2 to 20 characters, start with a
  letter, and use only letters, numbers, `-` and `_`. They must be unique, so
  nobody can add a second `admin`.
- **Built-in roles** (`is_system: true`) cannot be renamed, because the code
  gives them special permissions. Their description can be changed.
- **Roles you add** are labels. They have the same access as a `customer`:
  no admin actions, and they can only open their own attachments. Only
  `support` and `admin` can open other people's attachments. Giving a custom
  role real permissions needs a code change.
- **Renaming** a role you added updates every user that has it.
- **Status:** new roles are `active`. Only active roles are listed by
  default and can be assigned (`409` otherwise). Deactivating a role does
  not change users who already have it: they keep it, and it still shows
  in their profile and in `GET /api/users`, until an admin moves them to
  another role. The built-in roles are always active and cannot be
  deactivated (`409`).
- There is no endpoint to delete a role.

User role rules:

- The change applies immediately. The user does not need to log in again,
  because the role is read from the database on every request.
- An admin cannot change their **own** role (`409`). Another admin has to do
  it, so the system can never be left without an admin.
- Role names are matched ignoring case. An unknown role returns `422`; an
  unknown user returns `404`.

### Default admin

On startup, if no user has the email in `ADMIN_EMAIL`, an admin is created
from these settings:

| Variable | Description |
| -------- | ----------- |
| `ADMIN_EMAIL` | Login email of the default admin |
| `ADMIN_PASSWORD` | Its password, 8 to 72 characters. There is no built-in default |
| `ADMIN_NAME` | Display name, default `Administrator` |

Log in with `POST /api/auth/login` and use the `idToken` in the `skey` header.
If these are not set, no admin is created and the log shows a warning (until
some admin exists).

- An existing user with that email is never promoted or changed, and a
  restart never resets the password. Change it by editing the user, not the
  setting.
- Keep `ADMIN_PASSWORD` out of git. Use a strong value, and in production set
  it from your secrets store rather than a committed file. Once real admins
  exist you can blank both settings.
- To make an admin without the settings (for example on an old database), run
  an `UPDATE users SET role = 'admin' WHERE email = '...'` in your database.
  Roles are stored as their lowercase names: `customer`, `support`, `admin`.

## Tickets and comments

Every endpoint needs the `skey` header and sends data as a **JSON body**.

| Endpoint | Who | Description |
| -------- | --- | ----------- |
| `POST /api/tickets` | any user | File a ticket. Body `{"title": "...", "description": "...", "attachments": ["<url>"]}`. Starts as `pending`. |
| `GET /api/tickets?status=&team_id=&assigned_to_id=&created_by_id=&limit=&offset=` | any user | Your tickets, newest first (admins see all). All filters are optional and only narrow the list. |
| `GET /api/tickets/{id}` | creator, assignee, admin | One ticket, with its attachments and status history. |
| `PATCH /api/tickets/{id}` | creator or admin (assignment: admin only) | Edit `title`, `description`, `attachments` and/or the assignment (`team_id` + `assigned_to_id`). Only the fields sent change. See [Editing a ticket](#editing-a-ticket). |
| `PATCH /api/tickets/{id}/assignment` | admin | Body `{"team_id": 1, "assigned_to_id": 5}`. Moves a `pending` ticket to `todo`. Same as sending those two fields to the edit endpoint. |
| `PATCH /api/tickets/{id}/status` | see rules | Body `{"status": "in_progress"}`. |
| `POST /api/tickets/{id}/comments` | creator, assignee, admin | Add a comment. Body `{"body": "..."}`. |
| `GET /api/tickets/{id}/comments?limit=&offset=` | creator, assignee, admin | The whole conversation, oldest first. |
| `GET /api/tickets/{id}/comments/{comment_id}` | creator, assignee, admin | One comment. |
| `PATCH /api/tickets/{id}/comments/{comment_id}` | author | Edit a comment. Body `{"body": "..."}`. |
| `DELETE /api/tickets/{id}/comments/{comment_id}` | author or admin | Delete a comment. |

### Statuses

`pending` → `todo` → `in_progress` → `in_review` → `closed`

| Move | Who can do it |
| ---- | ------------- |
| New ticket → `pending` | the person filing it |
| `pending` → `todo` | an admin, by assigning a team and a user |
| `todo` → `in_progress`, `in_progress` → `in_review` | the assignee or an admin |
| `in_review` → `in_progress` (changes needed) | the creator, the assignee or an admin |
| any open status → `closed` | **only the person who created the ticket** |

- Not even an admin can close someone else's ticket. The creator can close at
  any open stage, which also works as cancelling a ticket.
- A `pending` ticket cannot move until it is assigned. Statuses cannot be
  skipped, and nothing goes back to `pending`.
- A `closed` ticket is final: it cannot be reassigned, changed or commented on.
- Status names are lowercase (`in_progress`); `In Progress` is accepted too.
- Every change is recorded in the ticket's `history`.

### Editing a ticket

`PATCH /api/tickets/{id}` takes any of these fields in a JSON body. Only the
fields you send change, and none of them can be `null`.

| Field | Who can change it |
| ----- | ----------------- |
| `title`, `description` | the creator or an admin |
| `attachments` | the creator or an admin |
| `team_id` **and** `assigned_to_id` (always together) | an admin only |

```json
{"title": "Printer jams on page 2", "attachments": ["<url>", "<url>"]}
```

- **All or nothing.** If any part is rejected, nothing is saved. For example, a
  new title sent together with a team the user is not in changes neither.
- **Attachments replace the whole list.** Send the files you want to end up
  with; leave one out to remove it, send `[]` to remove them all. Files already
  on the ticket stay as they are. They keep the order in which they were
  first attached. Removing a file from a ticket does not delete it from S3.
- **New attachments must have been uploaded by the ticket's creator**
  (`422` otherwise), so an admin can reuse the creator's uploads but not attach
  their own.
- Assignment follows the same rules as below, and a `pending` ticket becomes
  `todo` when it is assigned.
- A non-admin who sends `team_id` gets `403` even if the other fields are fine.
  The assignee cannot edit the ticket's content (`403`).
- A closed ticket cannot be edited (`409`). Editing never changes the status.

### Assigning

Only an admin assigns. The team must be `active` and the user must be a
member of that team (see Teams above), otherwise `409`. An admin can
reassign an open ticket later; its status stays as it is.

### Who can see a ticket

Its creator, its assignee and admins. Everyone else gets `404`, the same as a
ticket that does not exist. Support users do not see unassigned tickets.

### Attachments

Upload files first with `POST /api/files/postfile`, then put the returned
`data.url` values in `attachments` (up to 10). Rules:

- You can only attach files you uploaded yourself (`422` otherwise).
- File storage must be configured when attachments are sent (`503` if not).
  Tickets without attachments never need it.
- The creator and the assignee can open a ticket's attachments with
  `POST /api/files/getsaskey`, even if their role is not support or admin.

### Comments

- The conversation is visible to the same people who can see the ticket.
- Only the author can edit a comment. The author or an admin can delete it.
- Comments are read-only once the ticket is closed (`409`).

## Notifications

People are told when something happens to a ticket they are part of. The
notification is saved in the same step as the thing it reports, so it exists
only if that thing really happened. The person who did the thing is never
notified about it.

| Event | Who is notified |
| ----- | --------------- |
| New ticket filed | every admin (except the creator) |
| Assigned or reassigned (only if the team or person changed) | the creator, and the assignee |
| Status changed | the creator and the assignee |
| Ticket closed (only the creator can) | the assignee |
| Comment added | the creator and the assignee; also every admin while the ticket has no assignee yet |

Editing or deleting a comment, and editing a ticket, do not notify anyone.

| Endpoint | Description |
| -------- | ----------- |
| `GET /api/notifications?unread=true&limit=20&offset=0` | Your notifications, newest first. The response has `total`, `unread` (your total unread count), `limit`, `offset` and `notifications` (`id`, `type`, `message`, `ticket_id`, `actor`, `created_at`, `read`). |
| `GET /api/notifications/unread-count` | Just `{"unread": 3}`. Cheap enough to check every 30 seconds for a bell badge. |
| `POST /api/notifications/read` | Mark read. Body `{"ids": [1, 2]}` (up to 100) or `{"all": true}`. Only your own are touched. Returns `marked` and `unread`. |
| `GET /api/auth/me` | Who is logged in: `id`, `name`, `email`, `role`. The app uses it to show admin-only pages. |

Types: `new_ticket`, `assigned`, `assigned_to_you`, `status_changed`,
`comment`, `closed`. Notifications are kept; there is no clean-up job yet.

## Database schema

Tables are created automatically on every start if they don't exist. If a
column was added to an existing table (for example `users.teams`), it is added
on startup too. Anything else (renames, type changes, drops) needs a
migration tool such as Alembic.

### Relations

```mermaid
erDiagram
    USERS ||--o{ TICKETS : "creates (created_by_id)"
    USERS |o--o{ TICKETS : "is assigned (assigned_to_id)"
    TICKETS ||--o{ TICKET_STATUS_HISTORY : "has"
    TICKETS ||--o{ NOTIFICATIONS : "about"
    USERS ||--o{ NOTIFICATIONS : "receives (user_id)"
    TICKETS ||--o{ TICKET_ATTACHMENTS : "has"
    TICKETS ||--o{ TICKET_COMMENTS : "has"
    USERS ||--o{ TICKET_COMMENTS : "writes (author_id)"
    TEAMS |o--o{ TICKETS : "handles (team_id)"
    USERS ||--o{ TICKET_STATUS_HISTORY : "changed_by_id"
    USERS }o..o{ TEAMS : "teams (list of team ids, max 4)"
    USERS }o..|| ROLES : "role (by name)"

    USERS {
        int id PK
        string name
        string email UK
        string password_hash
        string role "name of a role, e.g. customer"
        bool is_available
        json teams "list of team ids, max 4"
        datetime created_at
    }
    ROLES {
        int id PK
        string name UK "max 20 chars"
        string description "nullable"
        bool is_system "customer, support, admin"
        string status "active | inactive"
        datetime created_at
        datetime updated_at
    }
    TEAMS {
        int id PK
        string name UK
        string description "nullable"
        string status "active | inactive"
        datetime created_at
        datetime updated_at
    }
    TICKETS {
        int id PK
        string title
        text description
        string status "pending | todo | in_progress | in_review | closed"
        int created_by_id FK
        int assigned_to_id FK "nullable"
        int team_id FK "nullable"
        datetime created_at
        datetime updated_at
        datetime closed_at "nullable"
    }
    NOTIFICATIONS {
        int id PK
        int user_id FK
        int ticket_id FK
        int actor_id FK "nullable"
        string type "new_ticket | assigned | assigned_to_you | status_changed | comment | closed"
        string message
        datetime created_at
        datetime read_at "nullable = unread"
    }
    TICKET_ATTACHMENTS {
        int id PK
        int ticket_id FK
        string url "S3 object URL"
        datetime created_at
    }
    TICKET_COMMENTS {
        int id PK
        int ticket_id FK
        int author_id FK
        text body
        datetime created_at
        datetime updated_at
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
    A([User files a ticket]) --> P[pending]
    P -->|admin assigns team + user| T[todo]
    T -->|assignee| G[in_progress]
    G -->|assignee| H[in_review]
    H -. changes needed .-> G
    P -->|creator only| X[closed]
    T -->|creator only| X
    G -->|creator only| X
    H -->|creator only| X
```

Every status change adds a row to `ticket_status_history`.

## Style and type checks

Ruff (lint + format, 80 char lines) and mypy (strict):

```bash
make check
ruff format .     # auto-format
```

## Tests

```bash
pip install -r requirements-dev.txt
make test    # pytest only
make ci      # lint + type check + tests
```

Tests use a temporary SQLite database and `moto` (fake AWS), so they never
touch your `ticketing.db` or real S3 / Parameter Store. They cover health,
signup/login/logout, file upload and presigned URLs (including access
control), and how the S3 settings are loaded.

## Layout

```
be/
├── app/
│   ├── main.py       # app + startup DB check
│   ├── config.py     # env settings
│   ├── database.py   # engine, session, Base
│   └── api/health.py # /api/healthz
├── tests/            # pytest suite
├── run.py            # server entrypoint
├── Makefile
└── pyproject.toml    # ruff + mypy config
```
