"""ETL pipeline orchestration and main entry point"""
import logging
import os
from datetime import datetime
from sqlalchemy import text

try:
    from src.databases.db_connection import DatabaseConnection, create_databases, init_source_database, init_warehouse_database, reset_demo_data
    from src.data_generators.generate_b2b_data import generate_b2b_data
    from src.data_generators.generate_weblogs import WebLogGenerator
    from src.etl.etl_utils import ETLMetadata, ETLTransformer
except ImportError:
    from databases.db_connection import DatabaseConnection, create_databases, init_source_database, init_warehouse_database, reset_demo_data
    from data_generators.generate_b2b_data import generate_b2b_data
    from data_generators.generate_weblogs import WebLogGenerator
    from etl.etl_utils import ETLMetadata, ETLTransformer

logger = logging.getLogger(__name__)

def setup_environment():
    """Setup databases and initialize schemas"""
    logger.info("Setting up environment...")
    
    # Create databases
    create_databases()
    
    # Initialize schemas
    init_source_database()
    init_warehouse_database()
    reset_demo_data()
    
    logger.info("Environment setup completed")

def load_dimension_data():
    """Load dimension data from source to warehouse"""
    logger.info("Loading dimension tables...")
    
    source_session = DatabaseConnection.get_session('source')
    warehouse_session = DatabaseConnection.get_session('warehouse')
    
    try:
        # Load Companies to dim_company
        companies_sql = "SELECT company_id, cuit, name, country, created_at FROM companies"
        companies = source_session.execute(text(companies_sql)).fetchall()
        
        for company_id, cuit, name, country, created_at in companies:
            insert_sql = text("""
                INSERT INTO dim_company (company_id, cuit, company_name, country, created_at)
                VALUES (:company_id, :cuit, :company_name, :country, :created_at)
                ON CONFLICT (company_id) DO UPDATE SET
                    company_name = EXCLUDED.company_name,
                    country = EXCLUDED.country,
                    dw_update_date = CURRENT_TIMESTAMP
            """)
            warehouse_session.execute(insert_sql, {
                'company_id': company_id,
                'cuit': cuit,
                'company_name': name,
                'country': country,
                'created_at': created_at,
            })
        
        warehouse_session.commit()
        logger.info(f"Loaded {len(companies)} companies")
        
        # Load Suppliers to dim_supplier
        suppliers_sql = "SELECT supplier_id, company_id, name, cuit FROM suppliers"
        suppliers = source_session.execute(text(suppliers_sql)).fetchall()
        
        for supplier_id, company_id, name, cuit in suppliers:
            insert_sql = text("""
                INSERT INTO dim_supplier (supplier_id, company_id, supplier_name, cuit)
                VALUES (:supplier_id, :company_id, :supplier_name, :cuit)
                ON CONFLICT (supplier_id) DO UPDATE SET
                    company_id = EXCLUDED.company_id,
                    supplier_name = EXCLUDED.supplier_name,
                    cuit = EXCLUDED.cuit,
                    dw_update_date = CURRENT_TIMESTAMP
            """)
            warehouse_session.execute(insert_sql, {
                'supplier_id': supplier_id,
                'company_id': company_id,
                'supplier_name': name,
                'cuit': cuit,
            })
        
        warehouse_session.commit()
        logger.info(f"Loaded {len(suppliers)} suppliers")
        
        # Load Products to dim_product
        products_sql = "SELECT product_id, supplier_id, name, category, description, default_price FROM products"
        products = source_session.execute(text(products_sql)).fetchall()
        
        for product_id, supplier_id, name, category, description, default_price in products:
            insert_sql = text("""
                INSERT INTO dim_product (product_id, supplier_id, product_name, category, description, default_price)
                VALUES (:product_id, :supplier_id, :product_name, :category, :description, :default_price)
                ON CONFLICT (product_id) DO UPDATE SET
                    supplier_id = EXCLUDED.supplier_id,
                    product_name = EXCLUDED.product_name,
                    category = EXCLUDED.category,
                    description = EXCLUDED.description,
                    default_price = EXCLUDED.default_price,
                    dw_update_date = CURRENT_TIMESTAMP
            """)
            warehouse_session.execute(insert_sql, {
                'product_id': product_id,
                'supplier_id': supplier_id,
                'product_name': name,
                'category': category,
                'description': description,
                'default_price': default_price,
            })
        
        warehouse_session.commit()
        logger.info(f"Loaded {len(products)} products")
        
        # Load End Customers to dim_customer
        customers_sql = "SELECT customer_id, document_number, full_name, country, date_of_birth FROM end_customers"
        customers = source_session.execute(text(customers_sql)).fetchall()
        
        for customer_id, document_number, full_name, country, date_of_birth in customers:
            insert_sql = text("""
                INSERT INTO dim_customer
                (customer_id, document_number_hash, full_name_hash, country, date_of_birth_hash)
                VALUES
                (:customer_id, :document_number_hash, :full_name_hash, :country, :date_of_birth_hash)
                ON CONFLICT (customer_id) DO UPDATE SET
                    document_number_hash = EXCLUDED.document_number_hash,
                    full_name_hash = EXCLUDED.full_name_hash,
                    country = EXCLUDED.country,
                    date_of_birth_hash = EXCLUDED.date_of_birth_hash,
                    dw_update_date = CURRENT_TIMESTAMP
            """)
            warehouse_session.execute(insert_sql, {
                'customer_id': customer_id,
                'document_number_hash': ETLTransformer.hash_pii(document_number),
                'full_name_hash': ETLTransformer.hash_pii(full_name),
                'country': country,
                'date_of_birth_hash': ETLTransformer.hash_pii(date_of_birth),
            })
        
        warehouse_session.commit()
        logger.info(f"Loaded {len(customers)} customers")
        
    except Exception as e:
        warehouse_session.rollback()
        logger.error(f"Error loading dimensions: {e}")
        raise
    finally:
        source_session.close()
        warehouse_session.close()

def run_etl_pipeline(full_load=True):
    """Run complete ETL pipeline"""
    logger.info("Starting ETL pipeline...")
    
    # Setup
    if full_load:
        setup_environment()
        
        # Generate data
        logger.info("Generating source data...")
        generate_b2b_data(num_companies=100, num_suppliers=50, num_products_per_supplier=20,
                         num_customers=2000, num_price_catalogs=5000, num_orders=10000)
        WebLogGenerator.generate_weblog(num_logs=50000)
    
    # Load dimensions
    load_dimension_data()
    
    # Load facts
    metadata = ETLMetadata('load_orders', 'b2b_source')
    ETLTransformer.load_orders_to_warehouse(metadata)
    metadata.complete()
    metadata.save_to_db()

    weblog_metadata = ETLMetadata('load_weblogs', 'web_logs')
    ETLTransformer.load_weblogs_to_warehouse(weblog_metadata)
    weblog_metadata.complete()
    weblog_metadata.save_to_db()

    ETLTransformer.regenerate_reporting_tables()
    
    logger.info("ETL pipeline completed successfully!")

if __name__ == '__main__':
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    run_etl_pipeline()
