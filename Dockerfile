FROM apache/airflow:2.7.3-python3.11

# Install only project dependencies. The base image already contains Airflow.
COPY requirements-airflow.txt .
RUN pip install --no-cache-dir -r requirements-airflow.txt
