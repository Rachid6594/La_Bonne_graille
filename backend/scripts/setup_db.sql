-- Prépare PostgreSQL pour GrailleMap : rôle, base, extensions PostGIS et unaccent,
-- et un modèle « template_postgis » dont Django copie la base de test.
-- À lancer avec un superutilisateur PostgreSQL ; relançable sans risque.
--
--   psql -U postgres -v db_user=graillemap -v db_password=... -v db_name=graillemap -f setup_db.sql
--
-- Sous Windows, scripts/setup_db.ps1 lit DB_USER / DB_PASSWORD / DB_NAME dans backend/.env.

\set ON_ERROR_STOP on

SELECT format('CREATE ROLE %I LOGIN CREATEDB', :'db_user')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'db_user') \gexec
SELECT format('ALTER ROLE %I WITH LOGIN CREATEDB PASSWORD %L', :'db_user', :'db_password') \gexec

SELECT format('CREATE DATABASE %I OWNER %I ENCODING %L TEMPLATE template0', :'db_name', :'db_user', 'UTF8')
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = :'db_name') \gexec

\connect :"db_name"
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS unaccent;

\connect postgres
SELECT 'CREATE DATABASE template_postgis ENCODING ''UTF8'' TEMPLATE template0 IS_TEMPLATE true'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'template_postgis') \gexec

\connect template_postgis
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS unaccent;

\echo 'Base prête.'
