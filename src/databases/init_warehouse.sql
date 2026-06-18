-- Data Warehouse Schema
-- Dimensional and Fact tables for analytical queries

DROP VIEW IF EXISTS
    vw_product_popularity_by_customer_country,
    vw_product_popularity_by_company_country
CASCADE;

DROP TABLE IF EXISTS
    dw_etl_rejections,
    dw_etl_audit,
    agg_product_by_customer_country,
    agg_product_by_country,
    agg_device_popularity,
    agg_monthly_sales,
    fact_web_visits,
    fact_orders,
    dim_date,
    dim_customer,
    dim_product,
    dim_supplier,
    dim_company,
    fact_marketing_leads
CASCADE;

-- DIMENSION TABLES

CREATE TABLE IF NOT EXISTS dim_company (
    company_id INTEGER PRIMARY KEY,
    cuit VARCHAR(20) UNIQUE NOT NULL,
    company_name VARCHAR(255) NOT NULL,
    country VARCHAR(100),
    created_at TIMESTAMP,
    dw_insert_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    dw_update_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE IF NOT EXISTS dim_supplier (
    supplier_id INTEGER PRIMARY KEY,
    company_id INTEGER REFERENCES dim_company(company_id),
    supplier_name VARCHAR(255) NOT NULL,
    cuit VARCHAR(20),
    dw_insert_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    dw_update_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE IF NOT EXISTS dim_product (
    product_id INTEGER PRIMARY KEY,
    supplier_id INTEGER REFERENCES dim_supplier(supplier_id),
    product_name VARCHAR(255) NOT NULL,
    category VARCHAR(100),
    description TEXT,
    default_price DECIMAL(12, 2),
    dw_insert_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    dw_update_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE IF NOT EXISTS dim_customer (
    customer_id INTEGER PRIMARY KEY,
    document_number_hash VARCHAR(64) UNIQUE NOT NULL,
    full_name_hash VARCHAR(64) NOT NULL,
    country VARCHAR(100),
    date_of_birth_hash VARCHAR(64),
    dw_insert_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    dw_update_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE IF NOT EXISTS dim_date (
    date_value DATE PRIMARY KEY,
    year INTEGER,
    quarter INTEGER,
    month INTEGER,
    day INTEGER,
    day_of_week VARCHAR(20),
    is_weekend BOOLEAN,
    week_of_year INTEGER
);

-- FACT TABLES

CREATE TABLE IF NOT EXISTS fact_orders (
    order_id INTEGER PRIMARY KEY,
    company_id INTEGER REFERENCES dim_company(company_id),
    customer_id INTEGER REFERENCES dim_customer(customer_id),
    product_id INTEGER REFERENCES dim_product(product_id),
    supplier_id INTEGER REFERENCES dim_supplier(supplier_id),
    order_date DATE REFERENCES dim_date(date_value),
    delivery_date DATE REFERENCES dim_date(date_value),
    quantity INTEGER,
    unit_price DECIMAL(12, 2),
    total_amount DECIMAL(12, 2),
    order_status VARCHAR(50),
    dw_insert_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    dw_update_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS fact_web_visits (
    visit_id VARCHAR(255) PRIMARY KEY,
    visit_date DATE REFERENCES dim_date(date_value),
    client_ip_hash VARCHAR(64),
    username_hash VARCHAR(64),
    user_agent_hash VARCHAR(64),
    device_type VARCHAR(100),
    country VARCHAR(100),
    referer VARCHAR(500),
    http_status INTEGER,
    response_size INTEGER,
    dw_insert_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- AGGREGATE TABLES FOR REPORTING

CREATE TABLE IF NOT EXISTS agg_monthly_sales (
    year INTEGER,
    month INTEGER,
    company_id INTEGER REFERENCES dim_company(company_id),
    total_orders INTEGER,
    total_amount DECIMAL(15, 2),
    average_order_value DECIMAL(12, 2),
    dw_insert_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    dw_update_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS agg_device_popularity (
    device_type VARCHAR(100),
    visit_count INTEGER,
    unique_users INTEGER,
    percentage_of_total DECIMAL(5, 2),
    dw_insert_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    dw_update_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    rank_position INTEGER
);

CREATE TABLE IF NOT EXISTS agg_product_by_country (
    country VARCHAR(100),
    product_id INTEGER REFERENCES dim_product(product_id),
    total_quantity INTEGER,
    total_sales_amount DECIMAL(15, 2),
    rank_position INTEGER,
    dw_insert_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    dw_update_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS agg_product_by_customer_country (
    country VARCHAR(100),
    product_id INTEGER REFERENCES dim_product(product_id),
    total_quantity INTEGER,
    total_sales_amount DECIMAL(15, 2),
    rank_position INTEGER,
    dw_insert_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    dw_update_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ETL METADATA TABLE

CREATE TABLE IF NOT EXISTS dw_etl_audit (
    audit_id SERIAL PRIMARY KEY,
    etl_process_name VARCHAR(255) NOT NULL,
    source_system VARCHAR(100),
    process_start_time TIMESTAMP NOT NULL,
    process_end_time TIMESTAMP,
    status VARCHAR(50) NOT NULL,
    records_read INTEGER DEFAULT 0,
    records_inserted INTEGER DEFAULT 0,
    records_updated INTEGER DEFAULT 0,
    records_rejected INTEGER DEFAULT 0,
    error_count INTEGER DEFAULT 0,
    error_description TEXT,
    dw_insert_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS dw_etl_rejections (
    rejection_id SERIAL PRIMARY KEY,
    etl_process_name VARCHAR(255) NOT NULL,
    source_system VARCHAR(100),
    record_identifier VARCHAR(255),
    rejection_reason TEXT NOT NULL,
    raw_payload TEXT,
    rejected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- REPORTING VIEWS

CREATE OR REPLACE VIEW vw_product_popularity_by_company_country AS
SELECT
    apc.country,
    dp.product_id,
    dp.product_name,
    ds.supplier_name,
    dp.category,
    apc.total_quantity,
    apc.total_sales_amount,
    apc.rank_position
FROM agg_product_by_country apc
JOIN dim_product dp ON apc.product_id = dp.product_id
JOIN dim_supplier ds ON dp.supplier_id = ds.supplier_id;

CREATE OR REPLACE VIEW vw_product_popularity_by_customer_country AS
SELECT
    apc.country,
    dp.product_id,
    dp.product_name,
    ds.supplier_name,
    dp.category,
    apc.total_quantity,
    apc.total_sales_amount,
    apc.rank_position
FROM agg_product_by_customer_country apc
JOIN dim_product dp ON apc.product_id = dp.product_id
JOIN dim_supplier ds ON dp.supplier_id = ds.supplier_id;

-- INDEXES FOR PERFORMANCE

CREATE INDEX IF NOT EXISTS idx_fact_orders_company_id ON fact_orders(company_id);
CREATE INDEX IF NOT EXISTS idx_fact_orders_customer_id ON fact_orders(customer_id);
CREATE INDEX IF NOT EXISTS idx_fact_orders_product_id ON fact_orders(product_id);
CREATE INDEX IF NOT EXISTS idx_fact_orders_order_date ON fact_orders(order_date);
CREATE INDEX IF NOT EXISTS idx_fact_web_visits_visit_date ON fact_web_visits(visit_date);
CREATE INDEX IF NOT EXISTS idx_fact_web_visits_device_type ON fact_web_visits(device_type);
CREATE INDEX IF NOT EXISTS idx_agg_monthly_sales_year_month ON agg_monthly_sales(year, month);
CREATE INDEX IF NOT EXISTS idx_agg_device_popularity_device ON agg_device_popularity(device_type);
CREATE INDEX IF NOT EXISTS idx_agg_product_by_country_rank ON agg_product_by_country(rank_position);
CREATE INDEX IF NOT EXISTS idx_agg_product_by_customer_country_rank ON agg_product_by_customer_country(rank_position);
CREATE INDEX IF NOT EXISTS idx_dw_etl_audit_process_date ON dw_etl_audit(etl_process_name, process_start_time);
CREATE INDEX IF NOT EXISTS idx_dw_etl_rejections_process ON dw_etl_rejections(etl_process_name, rejected_at);
