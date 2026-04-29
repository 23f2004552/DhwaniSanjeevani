-- ============================================================
-- db_setup.sql
-- Run once to create the database and user for Dhwani-Sanjeevani
-- Usage: psql -U postgres -f db_setup.sql
-- ============================================================

-- Create database
CREATE DATABASE dhwani_app;

-- (Optional) create a dedicated user instead of using postgres
-- CREATE USER dhwani_user WITH PASSWORD 'your_password';
-- GRANT ALL PRIVILEGES ON DATABASE dhwani_app TO dhwani_user;

-- Tables are created automatically by SQLAlchemy (db.create_all())
-- when Flask starts. Nothing else needed here.
