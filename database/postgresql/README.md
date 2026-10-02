# PostgreSQL schema and migration

The application now runs on PostgreSQL with asyncpg. Use the full-stack instructions in [docs/running.md](../../docs/running.md).

## SQL files

| File | Purpose |
| --- | --- |
| `current_schema.sql` | Complete current application schema, generated from Alembic 0001 through 0003, including the migration version marker. Run only in an empty UTF-8 database. |
| `mssql_export_schema.sql` | Reference translation of the nine-table `script_for_bd.sql` export, including its original uniqueness/status constraints. Not the fixed application's schema. |
| `001_schema.sql` | Historical nine-table model-equivalent baseline, before the deployment fixes. |
| `002_seed.sql` | Optional current reference categories/platforms, matching `backend/seed.py`. |
| `003_reset_sequences.sql` | Reset generated IDs after importing explicit IDs; run with application writes stopped. |

The main Docker Compose stack runs Alembic and seed.py automatically. The standalone `docker-compose.postgres.yml` initializes `current_schema.sql` on an empty volume and does not seed automatically. Initialization scripts only run for an empty database directory ([official image documentation](https://github.com/docker-library/docs/blob/master/postgres/content.md)); existing volumes need Alembic migrations.

Python-side defaults remain in SQLAlchemy, and migration 0003 restores the full export's database defaults for stock, booleans, statuses and totals. Stock defaults to 0 for direct SQL inserts and 1 for product creation through the API. `orders.updated_at` has an insertion default and an ORM update expression, not a database update trigger. See [SQLAlchemy defaults](https://docs.sqlalchemy.org/en/20/core/defaults.html).

New changes are explicit in migration `0002`: price/stock/quantity checks, supporting indexes, order retry key/hash, inventory reservation flag and the legacy nullable image timestamp. New orders reserve inventory; imported old orders retain `inventory_reserved=false` unless their actual reservation history is established separately.

Migration `0003` adds compatibility with `script_for_bd.sql`: nullable phone, repair update timestamps, timestamp/default rules, foreign-key delete actions and repair/order state checks. Both English and Ukrainian order states are accepted; the API displays imported English states in Ukrainian. See the comparison document for deliberate differences between the reference export and the application.

## sqlcode.txt findings

The supplied file is T-SQL, not PostgreSQL: it uses `GO`, `NVARCHAR`, `IDENTITY`, `GETDATE()` and `sys.tables`. It describes only categories, platforms, products and product_images. It is not a complete dump of the current application database. Its image timestamp is preserved in the new schema. Fixed category IDs and different platform names must be retained when importing actual data. See [the comparison](../../docs/database-comparison.md).

The subsequently supplied `script_for_bd.sql` is the fuller nine-table export. Its customer uniqueness and English-only order statuses conflict with the current checkout behavior; they are preserved in the separate reference translation and adapted explicitly in the application schema.

## Import an existing shop

1. Back up MSSQL and `backend/app/static/uploads`; restore those backups in a rehearsal. Export the actual live schema, including constraints/indexes/triggers, and compare it with the models, sqlcode.txt and script_for_bd.sql. The saved files do not prove what is currently deployed.
2. Prepare a **new empty PostgreSQL database** using `current_schema.sql` or `alembic upgrade head`, without running the seeds. Do not import over the already-seeded full-stack database. Stop source writes for the final export/import; keep MSSQL intact.
3. Export/import explicit column lists and original IDs in this order: categories, platforms, customers, products, product_images, orders, order_items, repair_requests, repair_notes. Use a type-aware migration tool or correctly quoted UTF-8 CSV/COPY, with explicit NULL, boolean, newline and decimal handling. Omit the new order fields to use their compatibility defaults. Import `product_images.created_at`, `orders.updated_at` and `repair_requests.updated_at` if present in the source.
4. Resolve invalid prices, negative stock or nonpositive quantities with the owner before import; the new constraints reject them. `sqlcode.txt` uses naive DATETIME, so establish its source timezone. `script_for_bd.sql` uses datetimeoffset(7): preserve the instant while accounting for PostgreSQL's microsecond precision and loss of original offset representation. Review NULL timestamps before importing into non-null columns.
5. Run `003_reset_sequences.sql` with writes still stopped. Only then optionally run `002_seed.sql`. Never replace imported IDs with the IDs assigned by a fresh seed.
6. Compare row counts, IDs, relationships, Ukrainian text, prices, totals, timestamps and NULLs. Test collation-sensitive equality/uniqueness: SQL Server case/accent behavior may differ from PostgreSQL.
7. Copy uploaded images into the Docker uploads volume, keeping their stored `/static/uploads/...` URLs. For an empty target volume, with the API stopped: `docker compose cp backend/app/static/uploads/. backend:/app/app/static/uploads/`, then set ownership to UID 10001 using a one-off root container. Check images before reopening traffic.
8. Run API/UI verification and a restore drill. Configure the runtime role and connection only after passing the rehearsal. After PostgreSQL receives new writes, switching the URL back alone would lose those writes; reconcile them before rollback.

If upgrading a verified database created from `001_schema.sql`, run `alembic stamp 0001` once and `alembic upgrade head`. Do not use this procedure on the four-table legacy subset: it lacks five required tables. Complete the explicit import into a fresh current schema instead.

Do not stamp the reference `mssql_export_schema.sql` as the model baseline either: it has different constraints, nullability and columns. Import its data into a fresh current schema.
