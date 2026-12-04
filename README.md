# ARTH: Project Management Platform

A lightweight, production-minded project management platform, a small Jira/Trello, built with **FastAPI**, **PostgreSQL** and **React**.
Its distinguishing feature is a **centralized, configurable Policy-Based Access Control (PBAC) engine**: every authorization rule lives in one YAML file. No roles exist anywhere in the system.

![Kanban board](docs/screenshots/board.png)

| Dashboard | Task details |
|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) | ![Task details](docs/screenshots/task-detail.png) |

---

## Contents

1. [Quick start](#quick-start)
2. [Features](#features)
3. [Architecture](#architecture)
4. [Authorization (PBAC)](#authorization-pbac)
5. [Database design](#database-design)
6. [API](#api)
7. [Technology choices](#technology-choices)
8. [Local development (without Docker)](#local-development-without-docker)
9. [Environment variables](#environment-variables)
10. [Testing](#testing)
11. [CI/CD](#cicd)
12. [Assumptions](#assumptions)
13. [Trade-offs](#trade-offs)
14. [Project structure](#project-structure)

---

## Quick start

Requirements: Docker with Docker Compose v2.

```bash
git clone <repository-url> arth && cd arth
docker compose up --build
```

| What | URL |
|---|---|
| Web app | http://localhost:3000 |
| Swagger UI | http://localhost:8000/docs (also proxied at http://localhost:3000/docs) |
| ReDoc | http://localhost:8000/redoc |
| Health check | http://localhost:8000/health |

On first start the backend applies the Alembic migrations and seeds demo data. To skip the seed, set `SEED_DEMO_DATA=false`.

| Demo account | Password | Notes |
|---|---|---|
| `alice@arth.dev` | `Password123` | Owns *Website Redesign* and *Customer Research* |
| `bob@arth.dev` | `Password123` | Owns *Mobile App Launch*; member of *Website Redesign* |
| `carol@arth.dev` | `Password123` | Member of *Website Redesign* only |

Log in as different users to see the policies at work. For example, Bob cannot open *Customer Research*, and Alice cannot drag Carol's task.

Useful commands:

```bash
docker compose up --build -d     # run in the background
docker compose logs -f backend   # follow the API logs
docker compose down              # stop (data is kept in the postgres_data volume)
docker compose down -v           # stop and wipe the database
```

### Deploy online (Render)

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/Dugyala-Sandeep-Rao/ARTH-project-management-platform)

[`render.yaml`](render.yaml) is a Render Blueprint. It creates a free PostgreSQL database and a single web service built from the root [`Dockerfile`](Dockerfile). That image builds the React client and lets FastAPI serve both the client and the API from one origin, so no CORS configuration is needed. `SECRET_KEY` is generated automatically, migrations run on start, and the demo accounts are seeded. Local development is unchanged and still uses `docker compose`. Free services sleep after 15 minutes without traffic, so the first request after that takes about a minute.

---

## Features

**Authentication**
- Registration and login with JWT access tokens (30 min) and refresh tokens (7 days)
- **Refresh-token rotation**: each refresh token works exactly once
- **Real logout**: the access and refresh tokens are revoked server-side (`revoked_tokens` table, keyed by `jti`)
- Argon2id password hashing; the same error for an unknown email and a wrong password, so accounts can't be enumerated

**Projects**
- Create, view, update (name, description, active/archived status) and delete
- Search, status filter and pagination
- Add members by email, remove members; a member can also **leave** a project
- Per-project **activity timeline** (audit log)

**Tasks**
- Create, view, update and delete, with title, description, status, priority, assignee, due date, creator, `completed_at` and timestamps
- Search (title and description), filter by status, priority and assignee, sort (created, updated, due date, priority, title), paginate
- **Drag-and-drop Kanban board** (bonus) plus a list view with a status dropdown

**Dashboard**
- Total projects, active projects, total, completed and pending tasks, plus in-progress, overdue, assigned-to-me and completion rate
- "My open tasks", ordered by due date, and recent projects with progress bars

**UX**
- Responsive layout (desktop sidebar, mobile drawer, stacked tables on small screens)
- Client-side form validation that mirrors the server rules, and server-side field errors mapped back onto inputs
- Loading skeletons and spinners, empty states, error states with retry, and toast notifications
- The UI reads `permissions` flags computed by the policy engine, so buttons the user can't use are hidden or disabled, with an explanation

**Bonus items implemented:** refresh tokens · configurable PBAC engine (YAML) · activity timeline / audit logging · drag-and-drop · integration tests on PostgreSQL · GitHub Actions CI · Docker image builds · OpenAPI and a Postman collection

---

## Architecture

```mermaid
flowchart LR
    Browser["React SPA<br/>(Vite build)"] -->|"/ (static)"| Nginx
    Browser -->|"/api/v1/*"| Nginx
    Nginx -->|reverse proxy| API["FastAPI<br/>(uvicorn)"]
    API --> PG[("PostgreSQL 16")]
    API -. loads at startup .-> Policies["policies.yaml"]
```

The browser only ever talks to **one origin** (nginx on port 3000), so the containerized setup needs no CORS.

### Backend layers

```
HTTP request
   │
   ▼
routers/        Thin controllers: parse input, call a service, shape the response
   │  └─ api/deps.py  PBAC guards: load resource → authorize(user, action, resource)
   ▼
services/       Business logic only (no authorization decisions, no HTTP concerns)
   │
   ▼
models/         SQLAlchemy 2.0 ORM models      schemas/   Pydantic request/response models
   │
   ▼
database/       Engine, session, naming conventions; Alembic migrations in /alembic

authorization/  engine.py (policy evaluation) · attributes.py (ORM → attributes) · policies.yaml
core/           config (env-based) · security (JWT, hashing) · exceptions (central handlers) · logging
```

Cross-cutting concerns are handled in one place each:

| Concern | Where |
|---|---|
| Configuration | `core/config.py`: `pydantic-settings`, typed, read from env and `.env` |
| Errors | `core/exceptions.py`: domain exceptions plus global handlers, one error envelope |
| Logging | `core/logging.py` plus request middleware (method, path, status, duration, `X-Request-ID`) |
| Authorization | `authorization/`: single `authorize()` entry point; denials are logged |

### Response format

```jsonc
// single resource
{ "data": { ... } }
// collection
{ "data": [ ... ], "meta": { "page": 1, "page_size": 20, "total": 42, "pages": 3 } }
// any error (4xx/5xx)
{ "error": { "code": "policy_denied", "message": "Only the project owner can delete this project.",
             "details": { "action": "project:delete" } } }
```

Status codes in use: `200`, `201` (created), `204` (deleted / logout), `401` (missing, invalid, expired or revoked token), `403` (policy denied), `404`, `409` (duplicate email or member), `422` (validation or business rule).

### Frontend

```
src/
  services/   api.js (axios, token refresh with request queueing, error normalisation) · endpoints.js
  context/    AuthContext (session) · ToastContext (feedback)
  hooks/      useQuery (fetching with race-condition protection) · useDebounce
  components/ Layout, KanbanBoard, TaskTable, modals, MembersPanel, ActivityFeed, UI primitives
  pages/      Login, Register, Dashboard, Projects, ProjectDetail, TaskDetail, NotFound
  utils/      validation (mirrors backend rules) · formatting
```

---

## Authorization (PBAC)

> Role-based access control is **not** used. There is no `role` column, no admin flag and no role checks. Access is decided by evaluating **policies** against **attributes** of the user (subject), the resource and the request context.

### How it works

```
authorize(user, "task:delete", task)
        │
        ▼
attributes.py ── turns objects into plain attribute dictionaries
        │          subject  = {id, email}
        │          resource = {status, creator_id, assignee_id, project: {owner_id, member_ids}, ...}
        ▼
engine.py ─────── looks up the policy for the action in policies.yaml and evaluates its condition
        │          (unknown action → DENY by default)
        ▼
allowed → continue           denied → PermissionDeniedError → 403 with the policy's message
```

- **One place for rules:** [`backend/app/authorization/policies.yaml`](backend/app/authorization/policies.yaml)
- **One entry point:** `authorize(user, action, resource, context=None)`, plus `can()` and `permissions_for()`
- **Enforcement is declarative:** routers use guards such as `Depends(project_guard("project:update"))`. The guard loads the resource, calls `authorize()`, and only then runs the endpoint, so services contain no authorization logic.
- **Fail fast:** the policy file is validated at startup (unknown operator, wrong arity, missing condition), so a typo stops the app instead of silently denying.
- **Safe by construction:** the condition language is a small declarative tree (`all`, `any`, `not`, `eq`, `ne`, `in`, `not_in`, `present`, `absent`). There is no `eval`, so the file can't execute code.
- **UI integration:** responses include `permissions` (e.g. `{"update": true, "delete": false, "complete": false}`) computed by the same engine, so the client never re-implements rules.

### The required policies

| Requirement | Action | Condition in `policies.yaml` |
|---|---|---|
| View a project only as a member | `project:view` | `in: [subject.id, resource.member_ids]` |
| Only the owner updates a project | `project:update` | `eq: [subject.id, resource.owner_id]` |
| Only the owner deletes a project | `project:delete` | `eq: [subject.id, resource.owner_id]` |
| Only members create tasks | `task:create` | `in: [subject.id, resource.member_ids]` |
| Creator **or** assignee updates a task | `task:update` | member **and** (`eq creator_id` **or** `eq assignee_id`) |
| Delete only if Todo **and** requester is the project owner | `task:delete` | `all: [eq status todo, eq subject.id project.owner_id]` |
| Complete only with an assignee and the required info | `task:complete` | `present` on assignee, title, description, priority, due_date |

Additional policies: `project:add_member` (owner), `project:remove_member` (owner, or a member removing themselves; never the owner), `project:view_activity` and `task:view` (members).

Example, the task-deletion policy:

```yaml
task:delete:
  description: A task may only be deleted when its status is Todo and the requester is the project owner.
  message: Only the project owner can delete a task, and only while it is in Todo.
  condition:
    all:
      - eq: [resource.status, todo]
      - eq: [subject.id, resource.project.owner_id]
```

**Task completion is evaluated against the state *after* the change.** A request that sets `status: completed` and an `assignee_id` together succeeds. A request that removes the assignee from an already-completed task is denied. The "required information" list can be changed in YAML without code changes.

To change a rule, edit `policies.yaml` and restart the backend. `GET /api/v1/policies` lists the policies currently loaded.

---

## Database design

```mermaid
erDiagram
    users ||--o{ projects : owns
    users ||--o{ project_members : "is member"
    projects ||--o{ project_members : has
    projects ||--o{ tasks : contains
    users ||--o{ tasks : creates
    users |o--o{ tasks : "assigned to"
    projects ||--o{ activity_logs : records
    users |o--o{ activity_logs : performs

    users { int id PK
            string name
            string email UK
            string hashed_password
            timestamptz created_at }
    projects { int id PK
               string name
               text description
               string status "active|archived (CHECK)"
               int owner_id FK
               timestamptz created_at
               timestamptz updated_at }
    project_members { int id PK
                      int project_id FK
                      int user_id FK
                      timestamptz added_at }
    tasks { int id PK
            int project_id FK
            string title
            text description
            string status "todo|in_progress|completed (CHECK)"
            string priority "low|medium|high (CHECK)"
            date due_date
            int creator_id FK
            int assignee_id FK "nullable"
            timestamptz completed_at
            timestamptz created_at
            timestamptz updated_at }
    activity_logs { int id PK
                    int project_id FK
                    int task_id "no FK: survives deletion"
                    int actor_id FK
                    string action
                    json details
                    timestamptz created_at }
    revoked_tokens { int id PK
                     string jti UK
                     timestamptz expires_at }
```

Design notes:

- **Normalized (3NF)**: membership is a junction table with `UNIQUE(project_id, user_id)`. The owner is also stored as a member row, so "is a member" is a single indexed lookup.
- **Referential actions are explicit**: deleting a project cascades to members, tasks and activity. Deleting an assignee sets `assignee_id` to NULL. Creators and owners are `RESTRICT`.
- **Enum columns** use `VARCHAR` with `CHECK` constraints rather than native PostgreSQL enums. They are just as safe and much easier to evolve in migrations.
- **Indexes** match the access patterns: `(project_id, status)` and `(project_id, priority)` for board and list filtering, `assignee_id` for "my tasks", `(project_id, created_at)` for the timeline, `jti` for token revocation.
- **Constraint naming convention**, so migrations are deterministic across environments.
- **Migrations** are in [`backend/alembic/versions`](backend/alembic/versions). CI verifies that they apply, that they match the models (`alembic check`) and that they downgrade.

---

## API

Interactive documentation: **Swagger UI at `/docs`** and **ReDoc at `/redoc`**. Static copies are in the repository:

- OpenAPI spec: [`docs/openapi.json`](docs/openapi.json)
- Postman collection: [`docs/ARTH.postman_collection.json`](docs/ARTH.postman_collection.json). Import it and run it top to bottom; tokens are captured automatically, and it includes requests that demonstrate each PBAC denial.

All endpoints are prefixed with `/api/v1`. All except register, login and refresh require `Authorization: Bearer <access_token>`.

| Method | Endpoint | Description | Policy |
|---|---|---|---|
| POST | `/auth/register` | Create an account and receive tokens (201) | public |
| POST | `/auth/login` | Exchange credentials for tokens | public |
| POST | `/auth/refresh` | Rotate the token pair | refresh token |
| POST | `/auth/logout` | Revoke the access token (and refresh token if sent) (204) | authenticated |
| GET | `/auth/me` | Current user | authenticated |
| GET | `/projects` | My projects · `search`, `status`, `page`, `page_size` | membership-scoped |
| POST | `/projects` | Create a project (the creator becomes owner and member) | authenticated |
| GET | `/projects/{id}` | Project details with task counts and permissions | `project:view` |
| PATCH | `/projects/{id}` | Update name, description or status | `project:update` |
| DELETE | `/projects/{id}` | Delete the project and its tasks (204) | `project:delete` |
| GET | `/projects/{id}/members` | List members | `project:view` |
| POST | `/projects/{id}/members` | Add a member by `email` | `project:add_member` |
| DELETE | `/projects/{id}/members/{user_id}` | Remove a member, or leave | `project:remove_member` |
| GET | `/projects/{id}/activity` | Activity timeline (paginated) | `project:view_activity` |
| GET | `/projects/{id}/tasks` | `search`, `status`, `priority`, `assignee_id`, `sort_by`, `order`, `page`, `page_size` | `project:view` |
| POST | `/projects/{id}/tasks` | Create a task | `task:create` (+ `task:complete` if created as completed) |
| GET | `/tasks/{id}` | Task details with permissions | `task:view` |
| PATCH | `/tasks/{id}` | Partial update; `null` clears optional fields | `task:update` (+ `task:complete`) |
| DELETE | `/tasks/{id}` | Delete (204) | `task:delete` |
| GET | `/dashboard` | Statistics and my open tasks | authenticated |
| GET | `/policies` | Loaded authorization policies | authenticated |
| GET | `/health` | Liveness and database check (no prefix) | public |

Example:

```bash
TOKEN=$(curl -s -X POST localhost:8000/api/v1/auth/login -H 'Content-Type: application/json' \
  -d '{"email":"alice@arth.dev","password":"Password123"}' | jq -r .data.access_token)

curl -s "localhost:8000/api/v1/projects/1/tasks?status=in_progress&priority=high&search=design&page=1&page_size=10" \
  -H "Authorization: Bearer $TOKEN" | jq
```

---

## Technology choices

| Area | Choice | Why |
|---|---|---|
| API | **FastAPI** | Type-driven validation with Pydantic v2, first-class OpenAPI, dependency injection that suits declarative authorization guards |
| ORM / migrations | **SQLAlchemy 2.0** (typed `Mapped[]`) and **Alembic** | Explicit, testable queries; autogenerated, reviewed migrations |
| Database | **PostgreSQL 16** | Relational integrity, CHECK constraints, mature JSON support for the audit log |
| Auth | **PyJWT** and **pwdlib (Argon2id)** | Maintained libraries; Argon2id is the current OWASP recommendation |
| Policies | **YAML** and a ~200-line in-house engine | Readable by non-developers, versioned with the code, no extra infrastructure (vs. OPA or Casbin) |
| Client | **React 19** and **Vite** | Fast builds; plain React and hooks keep the codebase approachable |
| Client libraries | `react-router-dom`, `axios` | Only two runtime dependencies besides React; drag-and-drop uses the native HTML5 API |
| Serving | **nginx** | Serves the static bundle and reverse-proxies `/api`, giving a single origin |
| Tests | **pytest** (SQLite and PostgreSQL), **vitest** | Fast local feedback and realistic CI |
| Quality | **ruff**, **ESLint** | Linting enforced in CI |

---

## Local development (without Docker)

**Backend** (Python 3.12+ and a running PostgreSQL):

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp ../.env.example ../.env         # then point DATABASE_URL at your database
alembic upgrade head
python -m app.seed                 # optional demo data
uvicorn app.main:app --reload      # http://localhost:8000/docs
```

Or start only the database in Docker: `docker compose up -d db`. The `db` service doesn't publish a port by default; add `ports: ["5432:5432"]` if you want to reach it from the host.

**Frontend** (Node 20+):

```bash
cd frontend
npm install
npm run dev                        # http://localhost:5173, proxies /api to localhost:8000
```

---

## Environment variables

See [`.env.example`](.env.example). Every variable has a default suitable for local Docker use.

| Variable | Default | Purpose |
|---|---|---|
| `ENVIRONMENT` | `development` | `development` \| `test` \| `production` |
| `LOG_LEVEL` | `INFO` | Root log level |
| `DATABASE_URL` | `postgresql+psycopg://arth:arth@localhost:5432/arth_db` | SQLAlchemy URL (set automatically by Compose) |
| `SECRET_KEY` | dev value | JWT signing key. **Change it in production.** |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | Access token lifetime |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | Refresh token lifetime |
| `CORS_ORIGINS` | `http://localhost:3000,http://localhost:5173` | Comma-separated allowed origins |
| `SEED_DEMO_DATA` | `true` (Compose) | Seed demo data on start; skipped if any user exists |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `arth` / `arth` / `arth_db` | Database container credentials |
| `BACKEND_PORT` / `FRONTEND_PORT` | `8000` / `3000` | Published ports |
| `POLICY_FILE` | `app/authorization/policies.yaml` | Path to the policy document |
| `VITE_API_URL` | `/api/v1` | API base URL baked into the client build |
| `FRONTEND_DIST` | unset | Directory of the built client; when set, FastAPI also serves the web app (used by the root `Dockerfile`) |
| `PORT` | `8000` | Listening port of the single-service image (set by the hosting platform) |

---

## Testing

```bash
# Backend: 89 tests (unit + API), SQLite in-memory by default
cd backend && pytest
pytest --cov=app                                     # about 96% coverage

# The same suite against PostgreSQL (what CI runs)
TEST_DATABASE_URL=postgresql+psycopg://arth:arth@localhost:5432/arth_test pytest

# Frontend: unit tests, lint, build
cd frontend && npm test && npm run lint && npm run build
```

| Suite | What it covers |
|---|---|
| `tests/unit/test_policy_engine.py` | Every shipped policy (allow and deny), every operator, deny-by-default, fail-fast validation of malformed policy files |
| `tests/api/test_auth.py` | Register, login, validation, hashing, protected routes, refresh rotation, revocation on logout, expired tokens |
| `tests/api/test_projects.py` | CRUD, visibility, owner-only actions, cascade delete, search, filter, pagination, members, leaving, activity |
| `tests/api/test_tasks.py` | Create, update and delete policies, completion rules (including same-request completion), assignee validation, search, filters, sorting, pagination, dashboard stats |
| `src/utils/*.test.js` | Client validation rules (mirroring the backend) and formatting helpers |

Running the API tests against a real PostgreSQL service in CI makes them **integration tests** (bonus).

---

## CI/CD

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on every push and pull request:

1. **Backend**: install, `ruff`, `alembic upgrade head` + `alembic check` + `downgrade base` on PostgreSQL, then `pytest` with coverage on PostgreSQL
2. **Frontend**: `npm ci`, ESLint, vitest, production build
3. **Docker**: `docker compose up --build --wait`, then smoke-tests the health endpoint, the SPA and a real login through nginx

---

## Assumptions

- **Ownership is a project attribute** (`owner_id`), and the owner is always a member. Ownership transfer is out of scope.
- **Task update** follows the specification (creator or assignee). I also require that the user is **still a project member**, so someone removed from a project loses edit rights on tasks they created there. The project owner can't edit other people's tasks unless they created them or are assigned to them; this is deliberate, to follow the specification literally.
- **"Required task information" for completion** means title, description, priority and due date (plus an assignee). This lives in YAML and is easy to change.
- **Viewing tasks and the activity log** requires project membership (`task:view`, `project:view_activity`). The specification didn't define these; it is the natural extension of *Project Visibility*.
- **Assignees must be project members.** This is a business rule (`422 invalid_assignee`), not an authorization rule. When a member leaves or is removed, their *open* tasks become unassigned; completed tasks keep their assignee as history.
- **Members are added by email** of an already registered user. No invitation emails are sent.
- **"Active projects"** are projects with `status = active`; projects can be archived from the edit dialog.
- **Policy denials return `403`**, including `task:complete`, so all PBAC outcomes are consistent and carry the policy's message and action.

## Trade-offs

| Decision | Alternatives considered | Reasoning |
|---|---|---|
| In-house YAML policy engine | OPA/Rego, Casbin, Oso | Zero extra services or DSLs, about 200 readable lines, fully unit tested. OPA would be the next step if policies were shared across services. |
| Guards as FastAPI dependencies, plus one in-service check for `task:complete` | Decorators; checks inside every service | Keeps services free of authorization logic. `task:complete` needs the *merged post-update state*, so it is evaluated where that state exists, still through the same `authorize()` call. |
| List endpoints scoped in SQL (`WHERE id IN member_projects`) | Load everything, then filter with the engine | Filtering in Python breaks pagination and doesn't scale. The SQL filter mirrors `project:view`; turning policies into SQL is future work. |
| Token revocation in PostgreSQL | Redis | One less service. Lookups hit a unique index, and expired rows are purged on logout. With Redis available, a TTL key per `jti` would be the drop-in replacement. |
| Refresh token in `localStorage` | `httpOnly` cookie | Simpler for an API-first SPA and for API clients like Postman. The trade-off is XSS exposure, mitigated by short-lived access tokens and refresh rotation. For production I'd move the refresh token to an `httpOnly`, `SameSite=strict` cookie. |
| `VARCHAR + CHECK` instead of native PG enums | `CREATE TYPE` | Adding a status later is a constraint swap, not an `ALTER TYPE` dance. Portable to SQLite for fast tests. |
| Offset pagination | Cursor pagination | Matches "page N of M" UIs and the dataset sizes involved. Cursor pagination would suit infinite scroll or very large tables. |
| Board loads up to 100 tasks per project | Per-column pagination | Simple and fast for realistic boards. The UI says so if more exist and points to the paginated list view. |
| Permissions shipped with each resource | Client re-implements rules | A single source of truth; the UI can't drift from the backend. |
| Synchronous SQLAlchemy | Async SQLAlchemy | The workload is simple CRUD, and sync code is easier to read and test. FastAPI runs sync endpoints in a threadpool. |

---

## Project structure

```
.
├── docker-compose.yml          # db → backend → frontend
├── .env.example
├── .github/workflows/ci.yml
├── docs/
│   ├── openapi.json
│   ├── ARTH.postman_collection.json
│   └── screenshots/
├── backend/
│   ├── Dockerfile · docker-entrypoint.sh · requirements*.txt · pyproject.toml
│   ├── alembic/versions/       # migrations
│   ├── app/
│   │   ├── main.py             # app factory, middleware, routers
│   │   ├── api/deps.py         # auth dependency + PBAC guards
│   │   ├── authorization/      # engine.py · attributes.py · policies.yaml
│   │   ├── core/               # config · security · exceptions · logging
│   │   ├── database/           # engine/session/base
│   │   ├── models/ · schemas/ · services/ · routers/
│   │   └── seed.py             # demo data
│   └── tests/                  # unit/ + api/
└── frontend/
    ├── Dockerfile · nginx.conf · vite.config.js
    └── src/                    # components · context · hooks · pages · services · utils
```
