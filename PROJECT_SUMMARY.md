# Project Summary

## Objective

Build a practical ETL/ELT data warehouse for a B2B e-commerce platform using generated source data, generated Apache combined weblogs, a PostgreSQL warehouse, and report-ready aggregate tables.

## Final Scope

The final implemented sources are:
- B2B platform PostgreSQL source database
- Generated Apache combined weblog file

Marketing leads are intentionally not ingested because the spreadsheet was only mentioned in the requirements as an example of another possible data source.

## Business Rules

- Product popularity is measured by quantity sold.
- Order prices use the company-specific catalog price when present, otherwise the product default supplier price.
- Weblog usernames are independent of B2B companies/customers.
- Login country is derived from synthetic generated IP ranges.
- The required product-country report ranks products ordered by companies registered in the country with the most distinct weblog users.
- A supplementary product-country report ranks products ordered for end customers in that same country.

## Warehouse Design

The warehouse uses source IDs directly for joins between facts and dimensions. This keeps lineage easy to explain and avoids unnecessary SCD/surrogate-key complexity for a single-source demo.

PII is pseudonymized in the warehouse with deterministic salted SHA-256 hashes. Reports use readable derived attributes such as country, device type, quantities, and amounts.

Dimensions:
- `dim_company`
- `dim_supplier`
- `dim_product`
- `dim_customer`
- `dim_date`

Facts:
- `fact_orders`
- `fact_web_visits`

Aggregates:
- `agg_monthly_sales`
- `agg_device_popularity`
- `agg_product_by_country`
- `agg_product_by_customer_country`

Reporting views:
- `vw_product_popularity_by_company_country`
- `vw_product_popularity_by_customer_country`

Metadata:
- `dw_etl_audit`
- `dw_etl_rejections`

Reporting UI:
- Metabase at `http://localhost:3000`, connected to `b2b_warehouse`

## ETL Features

- Rerunnable local demo setup through `python3 setup.py`
- Conflict handling on fact loads for idempotent warehouse writes
- Data validation for orders and weblog records
- Rejected record persistence
- Audit metadata with start/end time, counts, status, and error details
- Batch commits for weblog loading
- Deterministic report aggregates

## Presentation Flow

1. Show the README assumptions and client clarifications.
2. Run `python3 setup.py`.
3. Run `python3 test_connection.py`.
4. Run `python3 view_reports.py`.
5. Open Metabase and show the warehouse aggregate tables/views, including both product-country perspectives.
6. Open Airflow and show the DAG structure.
7. Explain pricing, country logic, restartability, and rejected-record tracking.
