SELECT 'CREATE DATABASE b2b_source'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'b2b_source')\gexec

SELECT 'CREATE DATABASE b2b_warehouse'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'b2b_warehouse')\gexec
