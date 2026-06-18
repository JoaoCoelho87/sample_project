#!/usr/bin/env python
"""
Setup script for B2B ETL project
Initializes databases, generates sample data, and runs initial ETL
"""
import sys
import os
import logging

# Add project root to path
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_root)

from src.databases.db_connection import (
    create_databases, init_source_database, init_warehouse_database, reset_demo_data
)
from src.data_generators.generate_b2b_data import generate_b2b_data
from src.data_generators.generate_weblogs import WebLogGenerator
from src.etl.etl_pipeline import load_dimension_data
from src.etl.etl_utils import ETLMetadata, ETLTransformer

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

def main():
    """Run complete setup"""
    logger.info("=" * 70)
    logger.info("B2B E-Commerce ETL System - Setup Script")
    logger.info("=" * 70)
    
    try:
        # Step 1: Create and initialize databases
        logger.info("\n[1/5] Setting up databases...")
        create_databases()
        init_source_database()
        init_warehouse_database()
        reset_demo_data()
        logger.info("✓ Databases initialized")
        
        # Step 2: Generate B2B data
        logger.info("\n[2/5] Generating B2B source data...")
        generate_b2b_data(
            num_companies=100,
            num_suppliers=50,
            num_products_per_supplier=20,
            num_customers=2000,
            num_price_catalogs=5000,
            num_orders=10000
        )
        logger.info("✓ B2B data generated")
        
        # Step 3: Generate web logs
        logger.info("\n[3/5] Generating web server logs...")
        WebLogGenerator.generate_weblog(
            output_file='data/weblogs.combined',
            num_logs=50000
        )
        logger.info("✓ Web logs generated")
        
        # Step 5: Load dimensions
        logger.info("\n[4/5] Loading dimension tables...")
        load_dimension_data()
        logger.info("✓ Dimensions loaded")
        
        # Step 6: Load facts
        logger.info("\n[5/5] Loading fact tables...")
        metadata = ETLMetadata('load_orders', 'b2b_source')
        ETLTransformer.load_orders_to_warehouse(metadata)
        metadata.complete()
        metadata.save_to_db()
        logger.info(f"✓ Facts loaded ({metadata.records_inserted} orders)")

        weblog_metadata = ETLMetadata('load_weblogs', 'web_logs')
        ETLTransformer.load_weblogs_to_warehouse(weblog_metadata)
        weblog_metadata.complete()
        weblog_metadata.save_to_db()
        logger.info(f"✓ Web visits loaded ({weblog_metadata.records_inserted} visits)")

        ETLTransformer.regenerate_reporting_tables()
        logger.info("✓ Reporting aggregates refreshed")
        
        logger.info("\n" + "=" * 70)
        logger.info("✓ Setup completed successfully!")
        logger.info("=" * 70)
        logger.info("\nNext steps:")
        logger.info("1. Start Airflow: docker compose up -d airflow-webserver")
        logger.info("2. Access Airflow UI: http://localhost:8080")
        logger.info("3. Trigger DAGs from the UI")
        logger.info("4. View reports: python view_reports.py")
        
    except Exception as e:
        logger.error(f"✗ Setup failed: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()
