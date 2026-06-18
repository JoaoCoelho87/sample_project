"""Main ETL orchestration DAG for Apache Airflow"""
from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
import sys
import os

# Add src to path
sys.path.insert(0, '/app/src')

from databases.db_connection import (
    create_databases, init_source_database, init_warehouse_database, reset_demo_data,
)
from data_generators.generate_b2b_data import generate_b2b_data
from data_generators.generate_weblogs import WebLogGenerator
from etl.etl_utils import ETLMetadata, ETLTransformer
from etl.etl_pipeline import load_dimension_data

# Default arguments for DAG
default_args = {
    'owner': 'data-engineering',
    'depends_on_past': False,
    'start_date': datetime(2024, 1, 1),
    'email_on_failure': False,
    'email_on_retry': False,
    'retries': 2,
    'retry_delay': timedelta(minutes=5),
}

# DAG definition
dag = DAG(
    'b2b_etl_main_pipeline',
    default_args=default_args,
    description='Main B2B E-Commerce ETL Pipeline',
    schedule='@daily',
    catchup=False,
    tags=['b2b', 'etl', 'production'],
)

# Task functions
def setup_databases():
    """Create and initialize databases"""
    print("Setting up databases...")
    try:
        create_databases()
        init_source_database()
        init_warehouse_database()
        reset_demo_data()
        print("Databases initialized successfully")
    except Exception as e:
        if "already exists" not in str(e):
            raise

def generate_source_data():
    """Generate B2B source data"""
    print("Generating B2B source data...")
    generate_b2b_data(num_companies=100, num_suppliers=50,
                      num_products_per_supplier=20, num_customers=2000,
                      num_price_catalogs=5000, num_orders=10000)
    print("B2B data generated successfully")

def generate_weblog_data():
    """Generate web server logs"""
    print("Generating web server logs...")
    WebLogGenerator.generate_weblog(output_file='/app/data/weblogs.combined', num_logs=50000)
    print("Web logs generated successfully")

def load_dimensions():
    """Load dimension tables from source to warehouse"""
    print("Loading dimension tables...")
    load_dimension_data()

def load_facts():
    """Load fact tables from source to warehouse"""
    print("Loading fact tables...")
    
    metadata = ETLMetadata('load_orders', 'b2b_source')
    ETLTransformer.load_orders_to_warehouse(metadata)
    metadata.complete()
    metadata.save_to_db()
    
    print(f"Loaded {metadata.records_inserted} orders, rejected {metadata.records_rejected}")

def load_weblogs():
    """Load generated weblogs into the warehouse"""
    metadata = ETLMetadata('load_weblogs', 'web_logs')
    ETLTransformer.load_weblogs_to_warehouse(metadata, log_file='/app/data/weblogs.combined')
    metadata.complete()
    metadata.save_to_db()
    print(f"Loaded {metadata.records_inserted} web visits, rejected {metadata.records_rejected}")

def refresh_reports():
    """Refresh reporting aggregate tables"""
    ETLTransformer.regenerate_reporting_tables()
    print("Reporting tables refreshed")

# Task definitions
setup_db = PythonOperator(
    task_id='setup_databases',
    python_callable=setup_databases,
    dag=dag,
)

generate_b2b = PythonOperator(
    task_id='generate_b2b_data',
    python_callable=generate_source_data,
    dag=dag,
)

generate_logs = PythonOperator(
    task_id='generate_weblogs',
    python_callable=generate_weblog_data,
    dag=dag,
)

load_dims = PythonOperator(
    task_id='load_dimensions',
    python_callable=load_dimensions,
    dag=dag,
)

load_fcts = PythonOperator(
    task_id='load_facts',
    python_callable=load_facts,
    dag=dag,
)

load_web = PythonOperator(
    task_id='load_weblogs',
    python_callable=load_weblogs,
    dag=dag,
)

reporting = PythonOperator(
    task_id='refresh_reporting_tables',
    python_callable=refresh_reports,
    dag=dag,
)

# DAG dependencies
setup_db >> [generate_b2b, generate_logs]
[generate_b2b, generate_logs] >> load_dims
load_dims >> load_fcts >> load_web >> reporting
