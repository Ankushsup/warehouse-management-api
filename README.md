# Warehouse Management API

Django REST Framework API for the [Warehouse Management UI](https://github.com/Ankushsup/warehouse-management-ui). Use Python 3.13, verified with 3.13.12.

## Local setup

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
# Open .env and supply three disposable passwords.
set -a
source .env
set +a
python manage.py migrate --noinput
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8000 --noreload
```

SQLite uses `SQLITE_PATH` or `db.sqlite3` at the repository root. The parent directory of a custom path must exist. `DJANGO_ALLOWED_HOSTS` and `CORS_ALLOWED_ORIGINS` are comma-separated. Use the exact browser origin for CORS, including scheme and port. For stable local JWTs across process restarts, set a private `DJANGO_SECRET_KEY`.

The seed reads all six `EVAL_ADMIN_USERNAME`, `EVAL_ADMIN_PASSWORD`, `EVAL_AUDITOR_USERNAME`, `EVAL_AUDITOR_PASSWORD`, `EVAL_TECHNICIAN_USERNAME` and `EVAL_TECHNICIAN_PASSWORD` variables. Re-running it restores configured demo credentials and roles and preserves regular accounts, existing stock and occupancy history. It rejects username collisions with ordinary accounts. `evaluation.json` runs the seed after migrations and checks `/health/`.

## Endpoints

| Method | Path | Access |
| --- | --- | --- |
| GET | `/health/` | Public, checks the database |
| POST | `/api/auth/login/` | Public, takes `username` and `password` |
| GET | `/api/auth/me/` | All roles |
| GET | `/api/warehouse/map/` | All roles |
| POST | `/api/warehouse/load/` | Technician, admin |
| POST | `/api/warehouse/{code}/unload/` | Technician, admin |
| GET | `/api/shuttle/` | All roles |
| GET | `/api/dashboard/` | Auditor, admin |
| GET, POST | `/api/users/` | Admin |
| PATCH | `/api/users/{id}/` | Admin |

Authenticated requests send the login response’s `access` token in `Authorization: Bearer <token>`. Load takes `number`, `barcode`, `product_name`, `quantity` and `location`. Unload takes the observed `pallet_id`. Account creation takes `username`, `role` and `password`. The account patch supports `role`, `password` and `is_active`.

Validation uses HTTP 400, conflicts use 409, and temporary stock database unavailability uses 503. Success returns 201 for load or user creation and 204 for unload. See the UI README for the integrated test commands.

## Hosting

The [Render Blueprint](https://render.com/docs/blueprint-spec) creates a free Gunicorn web service and a free managed PostgreSQL database in the same region. Connect the API repository in Render and supply the UI's HTTPS origin in `CORS_ALLOWED_ORIGINS`. Render injects `DATABASE_URL`, generates `DJANGO_SECRET_KEY` and supplies the allowed service hostname. `start-hosted.sh` runs migrations, seeds the hosted demo and binds Gunicorn to `HOST` (default `0.0.0.0`) and `PORT` (default 8000).

Set the three `EVAL_*_PASSWORD` values in the Render dashboard. Use a distinct disposable password for each, between 12 and 128 characters with no whitespace. Hosted usernames are `demo_admin`, `demo_auditor` and `demo_technician`. `PROTECT_DEMO_ACCOUNTS=1` keeps those shared accounts available for review while allowing admins to manage accounts created through the UI.

PostgreSQL uses a row lock on the single shuttle. SQLite starts each write transaction in immediate mode and waits up to ten seconds for another writer. Both use the same foreign keys and uniqueness constraints. Render's free web service sleeps when idle and its free database expires 30 days from creation. Record the expiry on provisioning so the review window fits. [Render free-tier limits](https://render.com/docs/free)
