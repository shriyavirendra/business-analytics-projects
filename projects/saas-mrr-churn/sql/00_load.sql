-- Load the raw CSVs into DuckDB tables.
-- Run from the project folder:  duckdb tallybook.duckdb < sql/00_load.sql
CREATE OR REPLACE TABLE customers     AS SELECT * FROM read_csv_auto('data/raw/customers.csv');
CREATE OR REPLACE TABLE plans         AS SELECT * FROM read_csv_auto('data/raw/plans.csv');
CREATE OR REPLACE TABLE subscriptions AS SELECT * FROM read_csv_auto('data/raw/subscriptions.csv');
CREATE OR REPLACE TABLE invoices      AS SELECT * FROM read_csv_auto('data/raw/invoices.csv');
