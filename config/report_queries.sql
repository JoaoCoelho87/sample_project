"""SQL queries for the three main reports"""

# Report 1: Top 5 Most Popular Devices
TOP_5_DEVICES_REPORT = """
SELECT 
    device_type,
    visit_count,
    unique_users,
    ROUND(percentage_of_total, 2) as percentage_of_total,
    rank_position
FROM agg_device_popularity
WHERE rank_position <= 5
ORDER BY rank_position;
"""

# Report 2A: Most Popular Products in Country with Most Users, filtered by company country
POPULAR_PRODUCTS_BY_COMPANY_COUNTRY_REPORT = """
SELECT 
    apc.country,
    dp.product_id,
    dp.product_name,
    ds.supplier_name,
    dp.category,
    apc.total_quantity as total_quantity_sold,
    apc.total_sales_amount as total_revenue,
    apc.rank_position
FROM agg_product_by_country apc
JOIN dim_product dp ON apc.product_id = dp.product_id
JOIN dim_supplier ds ON dp.supplier_id = ds.supplier_id
ORDER BY apc.rank_position;
"""

# Report 2B: Most Popular Products in Country with Most Users, filtered by end customer country
POPULAR_PRODUCTS_BY_CUSTOMER_COUNTRY_REPORT = """
SELECT
    apc.country,
    dp.product_id,
    dp.product_name,
    ds.supplier_name,
    dp.category,
    apc.total_quantity as total_quantity_sold,
    apc.total_sales_amount as total_revenue,
    apc.rank_position
FROM agg_product_by_customer_country apc
JOIN dim_product dp ON apc.product_id = dp.product_id
JOIN dim_supplier ds ON dp.supplier_id = ds.supplier_id
ORDER BY apc.rank_position;
"""

# Backward-compatible name for the original required interpretation
POPULAR_PRODUCTS_REPORT = POPULAR_PRODUCTS_BY_COMPANY_COUNTRY_REPORT

# Report 3: Monthly Sales for the Last Year
MONTHLY_SALES_REPORT = """
SELECT 
    ams.year,
    ams.month,
    SUM(ams.total_orders) as total_orders,
    SUM(ams.total_amount) as total_amount,
    ROUND(AVG(ams.average_order_value), 2) as avg_order_value,
    COUNT(DISTINCT ams.company_id) as companies_count
FROM agg_monthly_sales ams
GROUP BY ams.year, ams.month
ORDER BY ams.year DESC, ams.month DESC;
"""

# Supplementary: Company-wise monthly breakdown
MONTHLY_SALES_BY_COMPANY = """
SELECT 
    dc.company_name,
    ams.year,
    ams.month,
    ams.total_orders,
    ams.total_amount,
    ROUND(ams.average_order_value, 2) as avg_order_value
FROM agg_monthly_sales ams
JOIN dim_company dc ON ams.company_id = dc.company_id
ORDER BY ams.year DESC, ams.month DESC, ams.total_amount DESC;
"""

# ETL Audit Report
ETL_AUDIT_REPORT = """
SELECT 
    audit_id,
    etl_process_name,
    source_system,
    process_start_time,
    process_end_time,
    EXTRACT(EPOCH FROM (process_end_time - process_start_time))::int as duration_seconds,
    status,
    records_read,
    records_inserted,
    records_updated,
    records_rejected,
    error_count,
    CASE 
        WHEN error_count > 0 THEN error_description
        ELSE 'No errors'
    END as error_info
FROM dw_etl_audit
ORDER BY process_start_time DESC
LIMIT 50;
"""

# Data Quality Check: Fact Orders Completeness
DATA_QUALITY_ORDERS = """
SELECT 
    COUNT(*) as total_orders,
    COUNT(DISTINCT order_id) as unique_orders,
    COUNT(CASE WHEN order_status IS NULL THEN 1 END) as missing_status,
    COUNT(CASE WHEN total_amount <= 0 THEN 1 END) as invalid_amounts,
    COUNT(CASE WHEN quantity <= 0 THEN 1 END) as invalid_quantities,
    ROUND(100.0 * COUNT(CASE WHEN order_status IS NOT NULL AND total_amount > 0 AND quantity > 0 THEN 1 END) / COUNT(*), 2) as data_quality_percentage
FROM fact_orders;
"""

# Data Quality Check: Web Visits
DATA_QUALITY_WEBLOGS = """
SELECT 
    COUNT(*) as total_visits,
    COUNT(DISTINCT client_ip_hash) as unique_ip_hashes,
    COUNT(CASE WHEN http_status >= 400 THEN 1 END) as error_responses,
    COUNT(CASE WHEN device_type IS NULL OR device_type = 'Unknown' THEN 1 END) as unknown_devices,
    COUNT(DISTINCT device_type) as device_types_count,
    ROUND(100.0 * COUNT(CASE WHEN device_type IS NOT NULL AND device_type != 'Unknown' THEN 1 END) / COUNT(*), 2) as identified_device_percentage
FROM fact_web_visits;
"""
