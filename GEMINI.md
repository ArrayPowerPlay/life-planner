# GEMINI.md

This file provides guidance to AI coding agents (Claude Code, Gemini CLI) when working with code in this repository.

## Project

Life Planner — a single-user personal web app (PWA): calendar with recurring events + reminders, goals by day/week/month/year, important dates (incl. Vietnamese lunar calendar), and a gym tracker with rule-based progression plus optional LLM coaching. UI is bilingual (vi/en, Vietnamese default). Product decisions, open questions and current status live in `docs/DECISION_LOG.md` — read it before changing behaviour, and record new decisions there.

## Commands

Requires Python 3.12 + `uv`, Node 20+.

```bash
# Backend (run from backend/)
uv sync
uv run fastapi dev app/main.py                  # API on :8000 with reload
uv run pytest                                   # all tests
uv run pytest tests/test_api.py::test_ics_feed  # single test
uv run ruff check app tests --fix               # lint (also sorts imports)

# Frontend (run from frontend/)
npm install
npm run dev     # :5173, proxies /api -> :8000
npm run check   # svelte-check (type errors must be 0; state_referenced_locally warnings are known/benign)
npm run build   # outputs frontend/dist, which the backend serves

# Production-style run: build frontend, then
cd backend && uv run uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Config comes from `backend/.env` (template: `backend/.env.example`): `APP_PASSWORD`, `SECRET_KEY`, `COOKIE_SECURE`, `TIMEZONE`, `GEMINI_API_KEY`, `OPENAI_API_KEY`/`OPENAI_BASE_URL`, `VAPID_SUBJECT`, `DATA_DIR`, `DATABASE_URL`. Runtime data (SQLite DB + generated VAPID keys) lives in `backend/data/`.

## Architecture

**One process serves everything.** `backend/app/main.py` mounts the JSON API under `/api` and serves the built SPA from `frontend/dist` for every other path (falls back to `index.html`; unknown `/api/*` paths return JSON 404). The lifespan hook creates tables (`create_all`, no Alembic yet — schema changes on existing data need a manual migration) and starts the reminder background loop.

**Auth:** single password → signed cookie (`itsdangerous`, `app/auth.py`). Every router except `auth`, `/api/health` and the token-protected `/api/calendar.ics` feed is included under a `Depends(require_auth)` router in `main.py`. New routers must be added to that list.

**Time model:** all datetimes are stored and compared as *naive local time* in `settings.timezone`. Always use `app/services/clock.py` (`now_local`, `today_local`) instead of `datetime.now()`/`date.today()`.

**Backend layout:** `app/routers/*` are thin FastAPI routers with Pydantic in/out models; logic shared across routers lives in `app/services/*`:
- `recurrence.py` expands events (RFC 5545 RRULE via dateutil, with `skip_dates` for deleting a single occurrence) and important dates (yearly Gregorian or yearly lunar) into occurrences for a date window. Events are stored once; occurrences are computed per request, and "done" ticks are stored per occurrence date.
- `lunar.py` — Hồ Ngọc Đức algorithm at UTC+7; lunar day 30 falls back to 29 in short months.
- `periods.py` — day/week/month/year period boundaries for goals (week start is a user setting).
- `gym_analytics.py` — weekly volume per muscle (secondary muscles count 0.5 set), adherence, double-progression suggestions, Epley e1RM, and `training_snapshot()` which is the JSON fed to the LLM.
- `llm.py` — provider abstraction (Gemini + any OpenAI-compatible API via httpx); raises `LLMError`, which routers map to HTTP 502. Every AI answer is persisted as `AiNote` so it can be re-read for free. AI program drafts may only use exercises from the library (`exercise_library.py` seeds it); unknown names are dropped and reported.
- `reminders.py` + `push.py` — polling loop (`REMINDER_POLL_SECONDS`) sends Web Push (VAPID, pywebpush) for upcoming occurrences; dedupes via the `ReminderLog` table.
- `settings_store.py` — key/value user preferences (language, LLM provider/model, week start).

Gym program edits (`apply_program` in `routers/gym.py`) keep existing day/exercise ids so session history stays linked. Pydantic models with a field named `date` use `import datetime as dt` to avoid shadowing.

**Frontend** (`frontend/src`): Svelte 5 runes, no SvelteKit — a small custom path router in `App.svelte` (`/`, `/calendar`, `/goals`, `/gym[/program|progress|library|coach]`, `/settings`). `lib/api.ts` wraps fetch (`get/post/put/patch/del`; a 401 sets `auth.loggedIn = false`, which shows the login page); `lib/state.svelte.ts` holds global state + toasts (`notify`); `lib/i18n.svelte.ts` + `lib/messages.ts` hold the vi/en dictionaries — **every UI string needs a key in both languages**. Styling is plain CSS with design tokens in `app.css` (light/dark). The service worker `src/sw.ts` is built by vite-plugin-pwa (injectManifest) and handles precaching and push notifications.

**Tests:** `backend/tests/conftest.py` points `DATA_DIR` at a temp dir, sets `APP_PASSWORD=secret`, disables the reminder loop and the LLM key, and provides a logged-in `TestClient`. LLM calls are tested with a fake provider (`test_services.py`).

## Conventions

- Every file starts with a docstring/comment describing its purpose; every class and function has a docstring.
- Reports to the owner are in simple Vietnamese.
