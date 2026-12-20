-- Runs once, when the volume is empty. One database and one user per service, as in Cloud SQL.
CREATE USER claims PASSWORD 'local-only';
CREATE USER adjudication PASSWORD 'local-only';
CREATE DATABASE claims OWNER claims;
CREATE DATABASE adjudication OWNER adjudication;

-- By default every user may connect to every database.
REVOKE CONNECT ON DATABASE claims FROM PUBLIC;
REVOKE CONNECT ON DATABASE adjudication FROM PUBLIC;
