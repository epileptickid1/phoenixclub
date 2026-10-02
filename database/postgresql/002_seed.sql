-- Optional: same reference values as backend/seed.py.
-- For a fresh shop, or AFTER importing existing MSSQL rows with their IDs.
-- No IDs are assumed. Safe to rerun (sequence gaps are normal).
BEGIN;
INSERT INTO categories (name) VALUES
    ('Консолі'), ('Ігри'), ('Аксесуари')
ON CONFLICT (name) DO NOTHING;

INSERT INTO platforms (name) VALUES
    ('PlayStation 5'), ('Xbox Series X'), ('Nintendo Switch'),
    ('PlayStation 4'), ('Xbox One'), ('Retro')
ON CONFLICT (name) DO NOTHING;
COMMIT;
