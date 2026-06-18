"""DAG for generating reporting tables and aggregations"""
from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
import sys

sys.path.insert(0, '/app/src')

from etl.etl_utils import ETLTransformer

default_args = {
    'owner': 'data-engineering',
    'depends_on_past': False,
    'start_date': datetime(2024, 1, 1),
    'email_on_failure': False,
    'retries': 2,
    'retry_delay': timedelta(minutes=5),
}

dag = DAG(
    'b2b_etl_reporting',
    default_args=default_args,
    description='Reporting Tables and Aggregations',
    schedule='@daily',
    catchup=False,
    tags=['b2b', 'reporting'],
)

def refresh_reporting_tables():
    """Refresh all reporting aggregates used by the required reports."""
    print("Refreshing reporting aggregate tables...")
    ETLTransformer.regenerate_reporting_tables()
    print("Reporting tables generated")

# Task definitions
refresh_reports = PythonOperator(
    task_id='refresh_reporting_tables',
    python_callable=refresh_reporting_tables,
    dag=dag,
)
