"""DAG for parsing and loading web logs to warehouse"""
from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
import sys

sys.path.insert(0, '/app/src')

from etl.etl_utils import ETLMetadata, ETLTransformer

default_args = {
    'owner': 'data-engineering',
    'depends_on_past': False,
    'start_date': datetime(2024, 1, 1),
    'email_on_failure': False,
    'retries': 2,
    'retry_delay': timedelta(minutes=5),
}

dag = DAG(
    'b2b_etl_weblogs',
    default_args=default_args,
    description='ETL Pipeline for Web Server Logs',
    schedule='@daily',
    catchup=False,
    tags=['b2b', 'etl', 'weblogs'],
)

def parse_and_load_weblogs():
    """Parse Apache combined format logs and load to warehouse"""
    print("Parsing and loading web server logs...")
    
    metadata = ETLMetadata('load_weblogs', 'web_logs')

    try:
        ETLTransformer.load_weblogs_to_warehouse(metadata, log_file='/app/data/weblogs.combined')
        metadata.complete()
        metadata.save_to_db()
        
        print(f"Loaded {metadata.records_inserted} web visits, rejected {metadata.records_rejected}")
        
    except Exception as e:
        metadata.log_error(f"Error in parse_and_load_weblogs: {e}")
        metadata.status = 'failed'
        metadata.complete('failed')
        metadata.save_to_db()
        raise

parse_logs = PythonOperator(
    task_id='parse_weblogs',
    python_callable=parse_and_load_weblogs,
    dag=dag,
)
