# Kaam

Kaam is a booking system for home and field services: cleaning, plumbing, appliance repair and the like. Customers browse a service catalogue, pick a time slot and manage their bookings. Admins run the catalogue and move each booking through its lifecycle.

- **Backend:** FastAPI, SQLAlchemy 2, Alembic, Pydantic v2
- **Frontend:** Next.js 16 (App Router), TypeScript, Tailwind CSS 4
- **Database:** PostgreSQL 17
- **Auth:** JWT in httpOnly cookies, rotating refresh tokens, role-based access (customer / admin)
- **Tooling:** one Docker Compose file (database, API, web), GitHub Actions CI

| | |
|---|---|
| ![Services](frontend/docs/screenshots/services.png) | ![Booking form](frontend/docs/screenshots/booking-form.png) |
| ![Admin overview](frontend/docs/screenshots/admin-overview.png) | ![Booking details](frontend/docs/screenshots/booking-details.png) |

More: [landing](frontend/docs/screenshots/landing.png) · [sign in](frontend/docs/screenshots/login.png) · [customer dashboard](frontend/docs/screenshots/customer-dashboard.png) · [admin bookings](frontend/docs/screenshots/admin-bookings.png) · [service editor](frontend/docs/screenshots/admin-service-edit.png) · [mobile](frontend/docs/screenshots/mobile.png)

## Contents

1. [Getting started](#getting-started)
2. [Configuration](#configuration)
3. [Features and roles](#features-and-roles)
4. [Project structure](#project-structure)
5. [Data model](#data-model)
6. [Booking rules](#booking-rules)
7. [Authentication and security](#authentication-and-security)
8. [API reference](#api-reference)
9. [Frontend](#frontend)
10. [Testing](#testing)
11. [Design notes](#design-notes)
12. [Scaling and future work](#scaling-and-future-work)

## Getting started

### Demo accounts

The seed script creates these (it runs automatically in Docker):

| Role | Email | Password |
|---|---|---|
| Customer | `customer@example.com` | `Customer123` |
| Admin | `admin@example.com` | `Admin123!` (from `SEED_ADMIN_PASSWORD`) |

It also adds a handful of sample services and bookings. Set `SEED_DEMO_DATA=false` to create only the admin.

### Run with Docker (quickest)

```bash
docker compose up -d --build
```

No configuration needed: every setting has a working default. Open <http://localhost:3000>. API docs are at <http://localhost:3000/api/docs>. The stack is three containers: PostgreSQL, the API (applies migrations and seeds on every start) and the web app, which is published on `127.0.0.1` only. `docker compose down` stops it; the data is kept in a volume.

### Run locally for development

You need Python 3.13 with [uv](https://docs.astral.sh/uv/), Node 22+ and a PostgreSQL server. The quickest one is a throwaway container:

```bash
docker run -d --name kaam-pg -e POSTGRES_USER=kaam -e POSTGRES_PASSWORD=kaam -e POSTGRES_DB=kaam \
  -p 5432:5432 postgres:17-alpine
```

(If port 5432 is taken, publish another one and set `DATABASE_URL` to match.) Then:

```bash
# API on http://localhost:8000
cd backend
uv sync
uv run alembic upgrade head       # create the tables
uv run python -m scripts.seed     # admin, demo customer, sample data
uv run uvicorn app.main:app --reload

# Web on http://localhost:3000 (second terminal)
cd frontend
npm install
npm run dev
```

The web app forwards every `/api/*` request to the API (default `http://localhost:8000`). If the API runs somewhere else: `API_INTERNAL_URL=http://localhost:8001 npm run dev`.

## Configuration

All settings are environment variables; [`.env.example`](.env.example) lists the ones you will touch. Copy it to `.env` only when you want to change something. Locally the API reads `.env` from the repository root; Docker Compose hands the same file to the API container (and reads `POSTGRES_PASSWORD` and `WEB_PORT` from it), so one `.env` configures every way of running it. The file is optional: without it everything runs on the defaults, and `.env` is only for changing them. Compose itself only overrides `DATABASE_URL` (the database host is `db`) and `TRUSTED_PROXY_HOPS`.

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg://kaam:kaam@localhost:5432/kaam` | Database connection. Compose builds this itself from `POSTGRES_PASSWORD` |
| `POSTGRES_PASSWORD` | `kaam` | Docker only: password of the `kaam` database user, applied when the database is first created |
| `SECRET_KEY` | development placeholder | Signs access tokens |
| `ENVIRONMENT` | `development` | `production` makes the API refuse a placeholder or short `SECRET_KEY` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `15` | Access token lifetime |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | Refresh token lifetime |
| `COOKIE_SECURE` | `false` | `true` sends the auth cookies over HTTPS only |
| `CORS_ORIGINS` | `http://localhost:3000` | Only needed if a browser calls the API directly, bypassing the web app's proxy |
| `MIN_BOOKING_LEAD_MINUTES` | `30` | How soon from now a booking may start |
| `MAX_BOOKING_HORIZON_DAYS` | `180` | How far ahead a booking may be made |
| `RATE_LIMIT_ENABLED` | `true` | Disable only for load tests |
| `TRUSTED_PROXY_HOPS` | `0` | Proxies in front of the API that set `X-Forwarded-For` (Compose sets `1`) |
| `LOG_LEVEL` | `INFO` | Application log level |
| `SEED_ADMIN_EMAIL` / `SEED_ADMIN_PASSWORD` | `admin@example.com` / `Admin123!` | Admin account created by the seed (password 8 to 64 characters; spaces are ignored) |
| `SEED_DEMO_DATA` | `true` | Also create the demo customer, services and bookings |
| `WEB_PORT` | `3000` | Docker only: host port of the web app (bound to `127.0.0.1`) |

## Features and roles

| | Customer | Admin |
|---|---|---|
| Register and sign in | yes | accounts are created by the seed script |
| Browse, search and filter active services | yes | yes, including hidden ones |
| See live slot availability | yes | yes |
| Book a service | yes | yes, under the same rules |
| View and cancel their own bookings | yes (pending or confirmed, before the start time) | – |
| Create, edit, hide and delete services | no | yes |
| View all bookings, filter by status, date, service or customer | no | yes |
| Move a booking along its lifecycle | no | yes |
| See business totals and the customer list | no | yes |

Customers who ask for another customer's booking get a `404`, not a `403`, so booking IDs can't be probed.

## Project structure

```
backend/                      FastAPI service
  app/
    main.py                   app factory: middleware, error handlers, routers
    api/
      routes.py               mounts /api
      deps.py                 shared pagination parameters
      v1/                     thin routers: auth, services, bookings, admin, users, health
    core/                     settings, security (JWT, Argon2), rate limiting, errors, logging
    db/                       engine and session, base model, naming conventions, UTC type
    domains/                  business logic, one folder per area
      auth/                   login, refresh-token lifecycle, cookies, auth dependencies
      users/                  user model and queries
      catalog/                services (the things you can book) and availability
      bookings/               booking model, status rules, creation and transitions
    middleware/               CORS, request id and access log, error handler
  alembic/                    migrations
  scripts/seed.py             idempotent seed data
  tests/{api,domains,core}
  Dockerfile  pyproject.toml  uv.lock
frontend/                     Next.js app
  src/app/                    routes (public, (auth), (app) for signed-in pages)
  src/components/             shared UI
  src/lib/                    API client, auth, data hook, types
  Dockerfile
docker-compose.yml            database, API and web
.github/workflows/ci.yml      lint, migrations, tests, frontend build, image builds
```

Routers are thin. Business rules live in each domain's `service.py` and `status.py`, so they can be tested without HTTP. Dependencies point one way: `bookings` builds on `catalog` and `users`, never the reverse (apart from `catalog` reading booking counts to compute availability).

## Data model

```mermaid
erDiagram
    USERS ||--o{ BOOKINGS : places
    SERVICES ||--o{ BOOKINGS : "is booked as"
    USERS ||--o{ REFRESH_TOKENS : owns

    USERS {
        int id PK
        string email UK
        string full_name
        string hashed_password
        enum role "CUSTOMER | ADMIN"
        bool is_active
        datetime created_at
        datetime updated_at
    }
    SERVICES {
        int id PK
        string name
        text description
        string category
        decimal price "CHECK >= 0"
        int duration_minutes "CHECK > 0"
        int capacity "bookings per slot, CHECK > 0"
        bool is_active
        datetime created_at
        datetime updated_at
    }
    BOOKINGS {
        int id PK
        int user_id FK "RESTRICT"
        int service_id FK "RESTRICT"
        datetime scheduled_at "UTC"
        enum status "PENDING | CONFIRMED | IN_PROGRESS | COMPLETED | CANCELLED"
        string contact_phone
        string address
        text notes
        decimal total_price "price when booked"
        string cancellation_reason
        datetime created_at
        datetime updated_at
    }
    REFRESH_TOKENS {
        int id PK
        int user_id FK "CASCADE"
        string token_hash UK "SHA-256, never the raw token"
        string family_id "one sign-in = one family"
        datetime expires_at
        datetime revoked_at
    }
    RATE_LIMIT_HITS {
        string key PK "scope:identifier:window"
        int count
        datetime expires_at
    }
```

`RATE_LIMIT_HITS` is a standalone counter table (see [Rate limiting](#rate-limiting)).

- **Keys and constraints.** Bookings reference users and services with `RESTRICT`, so history is never cascaded away. Prices, durations and capacities have `CHECK` constraints. Enums are stored as `VARCHAR` plus a `CHECK`, so no PostgreSQL enum types to migrate. Constraint names follow a naming convention, so migrations can refer to them reliably.
- **Indexes.** Email is unique. Bookings are indexed on `user_id`, `scheduled_at`, `status` and on `(service_id, scheduled_at)`, which serves the slot-capacity count. Services are indexed on name, category and `is_active`.
- **Price snapshot.** `total_price` is copied from the service when the booking is made, so later price changes don't rewrite history.
- **Time.** Timestamps are timezone-aware UTC everywhere. A small column type rejects naive datetimes and converts everything to UTC, so the API always returns `…Z`.
- **Deleting services.** A service that has bookings can't be deleted (`409`). Hide it instead; hidden services disappear for customers but keep their history.
- **Migrations.** `backend/alembic/versions/`; `alembic check` in CI confirms they match the models.

## Booking rules

**Slots and capacity.** A service has a `capacity`: how many bookings it can take at the same start time. Start times sit on a 15-minute grid. The booking form offers hourly slots from 9:00 to 17:00 in the customer's local time.

**Creating a booking is validated in this order:** the start time must be at least `MIN_BOOKING_LEAD_MINUTES` ahead and no more than `MAX_BOOKING_HORIZON_DAYS` out; the service must exist and be active; the customer must not already hold an active booking for that service and time (`409 duplicate_booking`); and the slot must have room (`409 slot_full`).

**Concurrency.** Two customers racing for the last place in a slot must not both win. The create operation first locks the service row with `SELECT … FOR UPDATE`, so the count-then-insert that follows is serialised per service until commit. `test_concurrent_requests_cannot_overbook` runs ten threads against one seat and asserts that exactly one succeeds.

**Lifecycle.**

```
PENDING ──► CONFIRMED ──► IN_PROGRESS ──► COMPLETED
   │            │
   └────────────┴──────► CANCELLED
```

`COMPLETED` and `CANCELLED` are final. Rules live in `backend/app/domains/bookings/status.py`.

- Customers can cancel only their own `PENDING` or `CONFIRMED` bookings that haven't started.
- Admins can only follow the arrows above; anything else returns `409 invalid_transition`.
- Booking responses include `allowed_transitions` and `can_cancel`, so the UI never duplicates these rules.
- Status changes are compare-and-set (`UPDATE … WHERE status = :current`), so two admins acting at once can't both succeed; the second gets `409 stale_status`.

## Authentication and security

### Sessions

- **httpOnly cookies, never JavaScript.** Signing in sets a 15-minute JWT `access_token` cookie (`Path=/`) and a 7-day opaque `refresh_token` cookie (`Path=/api/v1/auth`, so it travels only to the auth endpoints). Both are `HttpOnly` and `SameSite=Lax`, and `Secure` when `COOKIE_SECURE=true`. Tokens never appear in a response body.
- **Rotation with reuse detection.** Every refresh retires the old token and issues a new one in the same family. Presenting an already-used token revokes the whole family, with a 10-second grace window so two browser tabs racing don't sign each other out. Only SHA-256 hashes are stored. Signing out revokes the family and clears the cookies.
- **Silent renewal.** On a `401` the frontend calls `/auth/refresh` once (one shared request, however many calls failed) and replays the original request; if that fails the user goes to the sign-in page.
- **Immediate deactivation.** Every request re-reads the user, so disabling an account takes effect at once rather than at token expiry.
- **Passwords.** Argon2id via `pwdlib`, sized for small containers (19 MiB, at most four hashes in flight). Unknown emails still cost a hash, so response time doesn't reveal which accounts exist. Passwords are 8 to 64 characters with at least one letter and one number. Spaces are ignored in emails and passwords: the forms don't accept them, and the API removes them before validating, so `pass word1` and `password1` are the same password. Registration only ever creates customers.

### CSRF

Cookies are `SameSite=Lax`, and state-changing requests (`POST`, `PUT`, `PATCH`, `DELETE`) are additionally checked: if the browser labels the request `Sec-Fetch-Site: cross-site` or `same-site`, or (for older browsers without that header) sends an `Origin` that isn't ours, the API answers `403 csrf_failed`. Pages on other sites can't change those headers. Non-browser clients send neither, hold no ambient cookies, and pass. Swagger UI is same-origin, so it works without special setup.

### Rate limiting

Counters live in the database (`rate_limit_hits`), so limits hold across workers and replicas without extra infrastructure. Over the limit the API answers `429` with a `Retry-After` header, and the UI shows the message.

| Endpoint | Limit | Keyed by |
|---|---|---|
| `POST /auth/login` | 20 per 5 min and 8 per 15 min | IP, and account email |
| `POST /auth/register` | 10 per hour | IP |
| `POST /auth/refresh` | 60 per 5 min | IP |
| `POST /bookings` | 20 per 10 min | signed-in user |

Reads aren't rate limited.

**Client IP.** The API reads the caller's address from `X-Forwarded-For` only for as many proxy hops as `TRUSTED_PROXY_HOPS` says (Compose sets `1`), and otherwise uses the connection's own address. The web app's `/api` proxy passes the header through unchanged, so it can be trusted only if whatever sits in front of the web app overwrites it; on a plain local run a client could send its own, which is why the web port is bound to `127.0.0.1`. IPv6 clients are grouped by /64 so one host can't rotate addresses to dodge the limit.

### Other hardening

- Secrets: with `ENVIRONMENT=production` the API won't start with a placeholder or short `SECRET_KEY`.
- Input: Pydantic validation everywhere; search terms and passwords have length caps; `LIKE` searches treat `%` and `_` literally; sort columns are whitelisted.
- Output: API responses carry `Cache-Control: no-store` and `X-Content-Type-Options: nosniff`; pages send `X-Frame-Options: DENY`, a `frame-ancestors 'none'` content security policy, and a strict referrer policy.
- Tracing: request IDs are accepted from callers only if they are short plain tokens, and are echoed in `X-Request-ID` and the access log.
- Errors: every error has the same shape (below); unexpected exceptions are logged with a stack trace and returned as an opaque `500`.
- Dependencies: `npm audit` and `pip-audit` were clean at the last check.

## API reference

Interactive documentation is served at **`/api/docs`** (Swagger UI) and the schema at `/api/openapi.json`. After `POST /api/v1/auth/login` in Swagger, the browser keeps the cookies and "Try it out" works on protected endpoints.

All paths are under `/api/v1`. "Any user" means any signed-in user.

| Area | Endpoint | Access | Notes |
|---|---|---|---|
| Auth | `POST /auth/register` | public | Creates a customer and signs in |
| | `POST /auth/login` | public | Form fields `username` (email) and `password` |
| | `POST /auth/refresh` | refresh cookie | Rotates the refresh token |
| | `POST /auth/logout` | public | Revokes the session, clears cookies |
| | `GET /auth/me` | any user | Current user |
| Services | `GET /services` | any user | `q`, `category`, `min_price`, `max_price`, `sort` (name, price, duration, created_at), `order`, `page`, `size`; admins may add `include_inactive` |
| | `GET /services/categories` | any user | Categories of active services |
| | `GET /services/{id}` | any user | |
| | `GET /services/{id}/availability` | any user | `start`, `end` (timezone required, at most 31 days); lists slots that already have bookings |
| | `POST /services`, `PATCH /services/{id}`, `DELETE /services/{id}` | admin | Delete is refused when bookings exist |
| Bookings | `POST /bookings` | any user | See [Booking rules](#booking-rules) |
| | `GET /bookings` | any user | Own bookings; `status`, `sort` (scheduled_at, created_at, total_price), `order`, paging |
| | `GET /bookings/summary` | any user | Counts per status, upcoming count, next booking |
| | `GET /bookings/{id}` | owner or admin | |
| | `POST /bookings/{id}/cancel` | owner | Optional `reason` |
| Admin | `GET /admin/bookings` | admin | `status`, `service_id`, `date_from`, `date_to`, `q` (customer or service), `sort`, `order`, paging |
| | `PATCH /admin/bookings/{id}/status` | admin | Body `{"status": "...", "reason": "..."}` |
| | `GET /admin/stats` | admin | Totals, counts by status, completed revenue |
| Users | `GET /users` | admin | `q`, `role`, `sort` (created_at, full_name, email, role), `order`, paging |
| System | `GET /health` | public | Liveness check |

**Pagination.** List endpoints take `page` (from 1) and `size` (1 to 100, default 10) and return `{"items": [...], "total", "page", "size", "pages"}`. Requesting a page past the end returns an empty `items` list with correct totals. Ordering always ends with the row id, so pages never overlap or skip rows.

**Errors** have one shape:

```json
{ "error": { "code": "slot_full", "message": "That time slot is fully booked, please choose another", "details": null } }
```

Validation errors (`422`) put per-field messages in `details`. Common codes: `not_authenticated`, `token_expired`, `invalid_credentials`, `csrf_failed`, `rate_limited`, `invalid_slot`, `slot_full`, `duplicate_booking`, `invalid_transition`, `stale_status`, `service_has_bookings`.

**Logging.** One access-log line per request with its request ID, method, path, status and duration. The level is set by `LOG_LEVEL`.

## Frontend

| Route | Who | What |
|---|---|---|
| `/` | everyone | Landing page |
| `/login`, `/register` | signed out | Authentication; sign-in remembers where you were headed |
| `/dashboard` | customer | Next visit, counts, suggested services |
| `/services` | signed in | Search, category filter, sort, paging |
| `/services/[id]` | signed in | Service details |
| `/services/[id]/book` | signed in | Date and live slot picker, address and phone, price summary |
| `/bookings` | signed in | Own booking history, status filter, details and cancel |
| `/admin` | admin | Overview: figures, status breakdown, bookings awaiting a decision |
| `/admin/bookings` | admin | Filters, search, detail dialog with status actions |
| `/admin/services` | admin | Create, edit, hide and delete services |
| `/admin/users` | admin | Customer list with searchable, sortable columns |

- **Protection.** The signed-in area is guarded by role in its layout; the API enforces the same rules independently.
- **States.** Every data view has loading, error (with retry) and empty states. Lists keep showing the previous page, dimmed, while the next one loads.
- **Forms.** `react-hook-form` with `zod`; server-side field errors are mapped back onto the matching inputs.
- **Data fetching.** A small stale-while-revalidate hook, and an API client that handles silent token refresh.
- **Design.** A warm paper-and-ink palette, Fraunces for headings and Instrument Sans for text. Services read like a price list, status is a coloured dot plus a word, and admin data is plain tables rather than a wall of cards. Layouts work from phone width up.

## Testing

```bash
cd backend
uv run pytest                              # 65 tests
uv run ruff check . && uv run ruff format --check .
uv run alembic upgrade head && uv run alembic check

cd ../frontend
npm run lint && npx tsc --noEmit && npm run build
```

The backend tests need a PostgreSQL server (the container from [Run locally](#run-locally-for-development) works). They create a separate `kaam_test` database next to the dev one, wipe it between tests, and never touch `kaam`; point `TEST_DATABASE_URL` elsewhere if you need to. They cover: registration, login and cookie behaviour; expired and tampered tokens; refresh rotation and reuse detection; cross-site request blocking; role checks on every protected area; service CRUD, filtering and validation; booking creation rules, capacity, duplicates, cancellation and ownership; every status transition; the ten-thread overbooking race; rate limits (including forged `X-Forwarded-For` headers and IPv6 grouping); pagination edge cases and sorting; and input hardening.

CI (`.github/workflows/ci.yml`) runs the linters, migrations, tests, frontend build and both Docker image builds on each push and pull request.

## Design notes

- **Cookies instead of tokens in `localStorage`.** Scripts can't read httpOnly cookies, so an XSS bug can't steal a session. The price is CSRF exposure, handled by `SameSite` plus the fetch-metadata check.
- **The web app proxies `/api`.** Browser and API share one origin, so cookies just work, no CORS is needed, and the API never has to be public. Next.js resolves the proxy target at build time, so the Dockerfile bakes in `http://backend:8000`, the API's name on the Compose network.
- **Capacity per slot, not overlap detection.** One number models both "one technician, one visit at a time" (`capacity = 1`) and "a class with ten seats", and it makes the concurrency guarantee simple to state and test.
- **A row lock for capacity.** `SELECT … FOR UPDATE` on the service serialises concurrent bookings of the same service and nothing else; the race test fails if the lock is removed.
- **Rate-limit counters in the database.** One fewer service to run, and counters are shared by every worker. The trade-off is a few extra writes on sensitive endpoints only.
- **Fetch-metadata CSRF check, not a custom header.** It needs no cooperation from clients and keeps Swagger and curl working unchanged.
- **Final states are final.** Reopening a completed or cancelled booking would need its own admin process, so it isn't allowed. Create a new booking instead.
- **Booking hours are fixed in the UI.** The slot picker offers 9:00 to 17:00 hourly; the API itself accepts any 15-minute slot.

## Scaling and future work

- **Caching.** The service list is read-heavy and rarely changes: cache it by query string in Redis and invalidate on admin writes.
- **More than one API instance.** Run several API replicas behind a load balancer. The app is stateless (sessions live in cookies and one table) and the rate limiter and concurrency control already work across processes.
- **Live updates and notifications.** WebSocket pushes for booking status changes, and background jobs for email or SMS confirmations and reminders.
- **Business hours.** Per-service opening hours and days off, replacing the fixed 9:00 to 17:00 picker.
- **Admin management.** Creating and deactivating admin accounts from the UI instead of the seed script.
- **Keyboard access.** The admin booking rows open on click only; making them focusable would complete keyboard support.
