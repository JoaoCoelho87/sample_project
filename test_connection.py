#!/usr/bin/env python
"""Quick test to verify the ETL system is working"""
import sys
import os

project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_root)

from src.databases.db_connection import DatabaseConnection
from sqlalchemy import text
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_source_database():
    """Test source database connectivity"""
    logger.info("Testing source database...")
    
    session = DatabaseConnection.get_session('source')
    try:
        # Test basic queries
        result = session.execute(text("SELECT COUNT(*) FROM companies")).fetchone()
        num_companies = result[0]
        logger.info(f"✓ Source DB OK - {num_companies} companies found")
        
        result = session.execute(text("SELECT COUNT(*) FROM orders")).fetchone()
        num_orders = result[0]
        logger.info(f"✓ Source DB OK - {num_orders} orders found")
        
        result = session.execute(text("SELECT COUNT(*) FROM end_customers")).fetchone()
        num_customers = result[0]
        logger.info(f"✓ Source DB OK - {num_customers} customers found")
        
        return True
    except Exception as e:
        logger.error(f"✗ Source DB Error: {e}")
        return False
    finally:
        session.close()

def test_warehouse_database():
    """Test warehouse database connectivity"""
    logger.info("Testing warehouse database...")
    
    session = DatabaseConnection.get_session('warehouse')
    try:
        # Test dimension tables
        result = session.execute(text("SELECT COUNT(*) FROM dim_company")).fetchone()
        num_companies = result[0] if result[0] else 0
        logger.info(f"✓ Warehouse DB OK - {num_companies} companies in dimension")
        
        # Test fact tables
        result = session.execute(text("SELECT COUNT(*) FROM fact_orders")).fetchone()
        num_orders = result[0] if result[0] else 0
        logger.info(f"✓ Warehouse DB OK - {num_orders} orders in fact table")

        result = session.execute(text("SELECT COUNT(*) FROM fact_web_visits")).fetchone()
        num_visits = result[0] if result[0] else 0
        logger.info(f"✓ Warehouse DB OK - {num_visits} web visits in fact table")

        result = session.execute(text("SELECT COUNT(*) FROM agg_device_popularity")).fetchone()
        num_device_rows = result[0] if result[0] else 0
        logger.info(f"✓ Warehouse DB OK - {num_device_rows} device aggregate rows")

        result = session.execute(text("SELECT COUNT(*) FROM agg_product_by_country")).fetchone()
        num_product_company_rows = result[0] if result[0] else 0
        logger.info(f"✓ Warehouse DB OK - {num_product_company_rows} company-country product aggregate rows")

        result = session.execute(text("SELECT COUNT(*) FROM agg_product_by_customer_country")).fetchone()
        num_product_customer_rows = result[0] if result[0] else 0
        logger.info(f"✓ Warehouse DB OK - {num_product_customer_rows} customer-country product aggregate rows")
        
        # Test audit table
        result = session.execute(text("SELECT COUNT(*) FROM dw_etl_audit")).fetchone()
        num_audits = result[0] if result[0] else 0
        logger.info(f"✓ Warehouse DB OK - {num_audits} audit records")

        result = session.execute(text("SELECT COUNT(*) FROM dw_etl_rejections")).fetchone()
        num_rejections = result[0] if result[0] else 0
        logger.info(f"✓ Warehouse DB OK - {num_rejections} rejected records tracked")
        
        return True
    except Exception as e:
        logger.error(f"✗ Warehouse DB Error: {e}")
        return False
    finally:
        session.close()

def main():
    """Run all tests"""
    logger.info("=" * 60)
    logger.info("B2B ETL System - Health Check")
    logger.info("=" * 60 + "\n")
    
    source_ok = test_source_database()
    print()
    warehouse_ok = test_warehouse_database()
    
    print("\n" + "=" * 60)
    if source_ok and warehouse_ok:
        logger.info("✓ All systems operational!")
    else:
        logger.error("✗ Some systems are not operational")
        sys.exit(1)
    print("=" * 60 + "\n")

if __name__ == '__main__':
    main()
