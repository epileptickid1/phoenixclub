# PhoenixClub

A console/game shop and repair-service project. The application uses **Vue 3 + FastAPI + PostgreSQL 17**, managed by Docker Compose. The earlier frontend prototype was reviewed separately; its folder is not present in the current workspace. Compose serves the Vue app.

## Start it again

Start Docker Desktop, open PowerShell in this folder, then run:

```powershell
docker compose --env-file .envs/app.env up -d --wait
```

Open **http://localhost:8080**; shop admin login is **http://localhost:8080/admin/login**. After changing source code, dependencies or Dockerfiles, use `up --build -d --wait` instead. Normal startup does not need Python, pip, npm, a new virtual environment or regenerated passwords.

- Stop: `docker compose --env-file .envs/app.env stop`
- Check: `docker compose --env-file .envs/app.env ps`
- Logs: `docker compose --env-file .envs/app.env logs --tail=80 backend migrate`
- Include pgAdmin: `docker compose --env-file .envs/app.env --profile tools up -d --wait`

The optional pgAdmin opens at http://localhost:5051. Its separate login is stored in `.envs/pgadmin.env`; see the database guide to register the PostgreSQL server.

The database and uploads persist in Docker volumes. `stop` and `down` preserve them; **`down -v` deletes volumes and their data**. A successful `migrate` container is expected to exit.

## First setup only

For a new checkout with no configuration (already done in your workspace):

```powershell
python -m venv backend/venv
.\backend\venv\Scripts\python.exe -m pip install -r requirements/base.txt
.\backend\venv\Scripts\python.exe scripts/setup_env.py
docker compose --env-file .envs/app.env up --build -d --wait
```

The setup script asks for a shop admin password and generates database passwords/JWT credentials into ignored `.envs/app.env`. Existing configuration is preserved. It does not rotate passwords on a running database. PostgreSQL initialization and reference seeds are automatic; no manual SQL execution is required.

## Learn and develop

The store update adds customer accounts, chat, repairs and account-required checkout. **Before updating an existing shop, read [accounts and checkout](docs/accounts-and-checkout.md): live checkout needs owner-approved delivery pricing and payment configuration.** Preview the isolated test stack at port 18080 and take a backup before applying migrations to the shop. Google/Apple credentials and email delivery are not configured yet.

| Read this | For |
| --- | --- |
| [Database guide](docs/database.md) | How the SQL was created, where the data lives, migrations, credentials, pgAdmin and your awesome-compose workflow |
| [Maintenance and development](docs/maintenance.md) | Backups, tests, local development, schema changes, uploads and deployment |
| [Roadmap](docs/roadmap.md) | Unified requirements, completed phases and remaining decisions |
| [Accounts and checkout](docs/accounts-and-checkout.md) | Try the new features; configure Google/Apple/email; understand the delivery/payment blockers |
| [Checkout design](docs/checkout-design.md) | Approved flow, snapshots, ownership and pending integrations |
| [Proposed frontend review](docs/frontend-review.md) | Findings and integration gaps; the proposed files remain unchanged |

## File layout

- `backend/app/` and `frontend/src/`: working application source.
- `database/postgresql/current_schema.sql`: the only active standalone schema SQL file.
- `database/migrations/` and `database/alembic.ini`: executable schema history and its configuration; still required.
- `database/scripts/` and `database/docker/`: seeds, privileges and database tooling.
- `database/backups/`: ignored database backups and a verified ZIP of retired files; contains private material.
- `.envs/`: local credentials (ignored) and safe tracked examples.
- `requirements/`, `tests/`, `scripts/`: Python dependencies, checks and operating utilities.
- `assets/source-photos/`: original product photos; separate from runtime uploads.
- `docs/`: the guides above. The original `todo.md` is incorporated into the roadmap.

Root Compose/README files, Dockerfiles, npm manifests, `.github`, `.agents`, `.gitattributes`, `.gitignore`, `.dockerignore` and `skills-lock.json` remain in the locations used by their tools. `backend/venv` stays where it was created because its launchers contain absolute paths. `.vs` is ignored IDE-managed state. Removing those files as clutter would lose configuration or break discovery.
