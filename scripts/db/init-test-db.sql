-- Runs once, the first time the PostgreSQL container starts with an empty volume.
-- The app database (setora) is created by the image from POSTGRES_DB; the tests need their own.
CREATE DATABASE setora_test OWNER setora;
