-- Database initialisation script
-- Runs on first Postgres startup via docker-entrypoint-initdb.d

-- Enable extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";   -- Trigram indexes for fuzzy search
CREATE EXTENSION IF NOT EXISTS "unaccent";  -- Accent-insensitive text search
CREATE EXTENSION IF NOT EXISTS "pg_stat_statements"; -- Query performance analysis

-- Set timezone
SET timezone = 'UTC';

-- Create read-only role for analytics/reporting
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'search_reader') THEN
        CREATE ROLE search_reader;
    END IF;
END $$;

GRANT CONNECT ON DATABASE search_engine TO search_reader;
GRANT USAGE ON SCHEMA public TO search_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO search_reader;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO search_reader;
