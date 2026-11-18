-- Exécuté une seule fois, à la création du volume PostgreSQL.
-- Base séparée pour les tests automatiques (Vitest).
CREATE DATABASE app_test OWNER app;
