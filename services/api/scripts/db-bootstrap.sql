-- Run once per environment as a database admin, before migrations.
-- The API and worker connect as `anvita_app`, which cannot bypass row-level security.
-- Migrations connect as the admin/owner role (ANVITA_MIGRATION_DATABASE_URL).
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anvita_app') THEN
    CREATE ROLE anvita_app LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE PASSWORD 'change-me';
  END IF;
END $$;

GRANT USAGE ON SCHEMA public TO anvita_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO anvita_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO anvita_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO anvita_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO anvita_app;
