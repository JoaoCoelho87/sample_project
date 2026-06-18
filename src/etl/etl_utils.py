"""ETL transformation logic and utilities"""
import hashlib
import logging
import os
import re
from datetime import datetime
from typing import Dict, List, Tuple
from sqlalchemy import text

try:
    from src.databases.db_connection import DatabaseConnection
except ImportError:
    from databases.db_connection import DatabaseConnection

logger = logging.getLogger(__name__)

class ETLMetadata:
    """Manages ETL execution metadata tracking"""
    
    def __init__(self, process_name: str, source_system: str):
        self.process_name = process_name
        self.source_system = source_system
        self.start_time = datetime.now()
        self.end_time = None
        self.status = 'running'
        self.records_read = 0
        self.records_inserted = 0
        self.records_updated = 0
        self.records_rejected = 0
        self.error_count = 0
        self.errors = []
        self.rejections = []
    
    def log_error(self, error_msg: str):
        """Log an error"""
        self.error_count += 1
        self.errors.append(error_msg)
        logger.error(error_msg)

    def log_rejection(self, record_identifier: str, reason: str, raw_payload: str = None):
        """Track a rejected source record for auditability."""
        self.records_rejected += 1
        self.rejections.append((record_identifier, reason, raw_payload))
        self.log_error(f"Rejected {record_identifier}: {reason}")
    
    def complete(self, status='success'):
        """Mark process as complete"""
        self.end_time = datetime.now()
        self.status = status
    
    def save_to_db(self):
        """Save metadata to warehouse audit table"""
        session = DatabaseConnection.get_session('warehouse')
        try:
            error_desc = '\n'.join(self.errors) if self.errors else None
            
            sql = text("""
            INSERT INTO dw_etl_audit 
            (etl_process_name, source_system, process_start_time, process_end_time, 
             status, records_read, records_inserted, records_updated, records_rejected, 
             error_count, error_description)
            VALUES (:process_name, :source_system, :start_time, :end_time, :status,
                    :records_read, :records_inserted, :records_updated, :records_rejected,
                    :error_count, :error_description
            )
            """)
            session.execute(sql, {
                'process_name': self.process_name,
                'source_system': self.source_system,
                'start_time': self.start_time,
                'end_time': self.end_time,
                'status': self.status,
                'records_read': self.records_read,
                'records_inserted': self.records_inserted,
                'records_updated': self.records_updated,
                'records_rejected': self.records_rejected,
                'error_count': self.error_count,
                'error_description': error_desc,
            })
            session.commit()
            self.save_rejections()
            logger.info(f"Metadata saved for process: {self.process_name}")
        except Exception as e:
            logger.error(f"Failed to save metadata: {e}")
            session.rollback()
        finally:
            session.close()

    def save_rejections(self):
        """Persist rejected records to the warehouse rejection table."""
        if not self.rejections:
            return

        session = DatabaseConnection.get_session('warehouse')
        try:
            sql = text("""
            INSERT INTO dw_etl_rejections
            (etl_process_name, source_system, record_identifier, rejection_reason, raw_payload)
            VALUES (:process_name, :source_system, :record_identifier, :reason, :raw_payload)
            """)
            for record_identifier, reason, raw_payload in self.rejections:
                session.execute(sql, {
                    'process_name': self.process_name,
                    'source_system': self.source_system,
                    'record_identifier': str(record_identifier),
                    'reason': reason,
                    'raw_payload': raw_payload,
                })
            session.commit()
        except Exception as e:
            logger.error(f"Failed to save rejected records: {e}")
            session.rollback()
        finally:
            session.close()


class DataValidator:
    """Validates data quality before loading to warehouse"""
    
    @staticmethod
    def validate_order(order_data: Dict) -> Tuple[bool, List[str]]:
        """Validate order data"""
        errors = []
        
        if not order_data.get('company_id'):
            errors.append("Missing company_id")
        if not order_data.get('customer_id'):
            errors.append("Missing customer_id")
        if not order_data.get('product_id'):
            errors.append("Missing product_id")
        if order_data.get('quantity', 0) <= 0:
            errors.append(f"Invalid quantity: {order_data.get('quantity')}")
        if order_data.get('unit_price', 0) < 0:
            errors.append(f"Invalid unit_price: {order_data.get('unit_price')}")
        if order_data.get('total_amount', 0) < 0:
            errors.append(f"Invalid total_amount: {order_data.get('total_amount')}")
        
        return len(errors) == 0, errors
    
    @staticmethod
    def validate_web_log(log_data: Dict) -> Tuple[bool, List[str]]:
        """Validate web log data"""
        errors = []
        
        if not log_data.get('client_ip'):
            errors.append("Missing client_ip")
        if not log_data.get('timestamp'):
            errors.append("Missing timestamp")
        if log_data.get('http_status', 0) < 100 or log_data.get('http_status', 0) >= 600:
            errors.append(f"Invalid HTTP status: {log_data.get('http_status')}")
        
        return len(errors) == 0, errors


class ETLTransformer:
    """Handles data transformation from source to warehouse"""

    LOG_PATTERN = re.compile(
        r'(\S+) \S+ (\S+) \[([^\]]+)\] "([^"]+)" (\d+) (\S+) "([^"]*)" "([^"]*)"'
    )
    _date_cache = {}

    @staticmethod
    def hash_pii(value) -> str:
        """Hash PII values before storing them in the warehouse."""
        if value is None:
            return None

        salt = os.getenv('PII_HASH_SALT', 'local-demo-pii-salt')
        normalized_value = str(value).strip().lower()
        return hashlib.sha256(f"{salt}:{normalized_value}".encode('utf-8')).hexdigest()
    
    @staticmethod
    def get_or_create_date_dimension(date_value):
        """Get or create a date dimension row and return the date value."""
        if not date_value:
            return None

        cache_key = str(date_value)
        if cache_key in ETLTransformer._date_cache:
            return ETLTransformer._date_cache[cache_key]
        
        session = DatabaseConnection.get_session('warehouse')
        try:
            from datetime import datetime as dt
            if isinstance(date_value, str):
                date_obj = dt.fromisoformat(date_value).date()
            else:
                date_obj = date_value

            result = session.execute(
                text("SELECT date_value FROM dim_date WHERE date_value = :date_value"),
                {'date_value': date_obj},
            ).fetchone()
            if result:
                ETLTransformer._date_cache[cache_key] = date_obj
                return date_obj
            
            year = date_obj.year
            month = date_obj.month
            day = date_obj.day
            day_of_week = date_obj.strftime('%A')
            quarter = (month - 1) // 3 + 1
            is_weekend = date_obj.weekday() >= 5
            week_of_year = date_obj.isocalendar()[1]
            
            insert_sql = text("""
            INSERT INTO dim_date 
            (date_value, year, quarter, month, day, day_of_week, is_weekend, week_of_year)
            VALUES (:date_value, :year, :quarter, :month, :day, :day_of_week, :is_weekend, :week_of_year)
            ON CONFLICT (date_value) DO UPDATE SET date_value = EXCLUDED.date_value
            RETURNING date_value
            """)
            result = session.execute(insert_sql, {
                'date_value': date_obj,
                'year': year,
                'quarter': quarter,
                'month': month,
                'day': day,
                'day_of_week': day_of_week,
                'is_weekend': is_weekend,
                'week_of_year': week_of_year,
            })
            session.commit()
            stored_date = result.fetchone()[0]
            ETLTransformer._date_cache[cache_key] = stored_date
            return stored_date
        except Exception as e:
            logger.error(f"Error in get_or_create_date_dimension: {e}")
            session.rollback()
            return None
        finally:
            session.close()
    
    @staticmethod
    def load_orders_to_warehouse(metadata: ETLMetadata):
        """Load orders from source to warehouse"""
        logger.info("Loading orders to warehouse...")
        
        source_session = DatabaseConnection.get_session('source')
        warehouse_session = DatabaseConnection.get_session('warehouse')
        
        try:
            # Get all orders from source
            orders_sql = """
            SELECT o.order_id, o.company_id, o.customer_id, o.product_id, 
                   o.supplier_id, o.quantity, o.order_date, o.delivery_date, 
                   o.unit_price, o.total_amount, o.status
            FROM orders o
            """
            
            orders = source_session.execute(text(orders_sql)).fetchall()
            metadata.records_read = len(orders)
            logger.info(f"Read {metadata.records_read} orders from source")

            valid_company_ids = set(warehouse_session.execute(text("SELECT company_id FROM dim_company")).scalars())
            valid_customer_ids = set(warehouse_session.execute(text("SELECT customer_id FROM dim_customer")).scalars())
            valid_product_ids = set(warehouse_session.execute(text("SELECT product_id FROM dim_product")).scalars())
            valid_supplier_ids = set(warehouse_session.execute(text("SELECT supplier_id FROM dim_supplier")).scalars())
            
            for order in orders:
                try:
                    order_id, company_id, customer_id, product_id, supplier_id, quantity, \
                    order_date, delivery_date, unit_price, total_amount, status = order

                    is_valid, validation_errors = DataValidator.validate_order({
                        'company_id': company_id,
                        'customer_id': customer_id,
                        'product_id': product_id,
                        'quantity': quantity,
                        'unit_price': unit_price,
                        'total_amount': total_amount,
                    })
                    if not is_valid:
                        metadata.log_rejection(order_id, '; '.join(validation_errors), str(order))
                        continue
                    
                    if company_id not in valid_company_ids:
                        metadata.log_rejection(order_id, f"Company {company_id} not found in dimension", str(order))
                        continue
                    
                    if customer_id not in valid_customer_ids:
                        metadata.log_rejection(order_id, f"Customer {customer_id} not found in dimension", str(order))
                        continue
                    
                    if product_id not in valid_product_ids:
                        metadata.log_rejection(order_id, f"Product {product_id} not found in dimension", str(order))
                        continue
                    
                    if supplier_id not in valid_supplier_ids:
                        metadata.log_rejection(order_id, f"Supplier {supplier_id} not found in dimension", str(order))
                        continue
                    
                    # Get date keys
                    order_date_value = ETLTransformer.get_or_create_date_dimension(order_date) if order_date else None
                    delivery_date_value = ETLTransformer.get_or_create_date_dimension(delivery_date) if delivery_date else None
                    
                    # Insert into fact table
                    insert_sql = text("""
                    INSERT INTO fact_orders 
                    (order_id, company_id, customer_id, product_id, supplier_id, 
                     order_date, delivery_date, quantity, unit_price, total_amount, order_status)
                    VALUES (:order_id, :company_id, :customer_id, :product_id, :supplier_id,
                            :order_date, :delivery_date, :quantity, :unit_price, :total_amount, :status)
                    ON CONFLICT (order_id) DO UPDATE SET
                        company_id = EXCLUDED.company_id,
                        customer_id = EXCLUDED.customer_id,
                        product_id = EXCLUDED.product_id,
                        supplier_id = EXCLUDED.supplier_id,
                        order_date = EXCLUDED.order_date,
                        delivery_date = EXCLUDED.delivery_date,
                        quantity = EXCLUDED.quantity,
                        unit_price = EXCLUDED.unit_price,
                        total_amount = EXCLUDED.total_amount,
                        order_status = EXCLUDED.order_status,
                        dw_update_date = CURRENT_TIMESTAMP
                    """)
                    
                    warehouse_session.execute(insert_sql, {
                        'order_id': order_id,
                        'company_id': company_id,
                        'customer_id': customer_id,
                        'product_id': product_id,
                        'supplier_id': supplier_id,
                        'order_date': order_date_value,
                        'delivery_date': delivery_date_value,
                        'quantity': quantity,
                        'unit_price': unit_price,
                        'total_amount': total_amount,
                        'status': status,
                    })
                    metadata.records_inserted += 1
                    
                except Exception as e:
                    metadata.log_rejection(order_id, f"Error loading order: {e}", str(order))
            
            warehouse_session.commit()
            logger.info(f"Inserted {metadata.records_inserted} orders, rejected {metadata.records_rejected}")
            
        except Exception as e:
            warehouse_session.rollback()
            metadata.log_error(f"Error in load_orders_to_warehouse: {e}")
        finally:
            source_session.close()
            warehouse_session.close()

    @staticmethod
    def country_from_ip(client_ip: str) -> str:
        """Map generated IP ranges to countries for deterministic reporting."""
        if not client_ip:
            return 'Unknown'

        first_octet = client_ip.split('.')[0]
        return {
            '190': 'Argentina',
            '177': 'Brazil',
            '186': 'Chile',
            '201': 'Colombia',
            '187': 'Mexico',
            '203': 'USA',
        }.get(first_octet, 'Other')

    @staticmethod
    def device_from_user_agent(user_agent: str) -> str:
        """Classify user-agent into reporting-friendly device groups."""
        if not user_agent:
            return 'Unknown'
        if 'iPhone' in user_agent or 'iPad' in user_agent:
            return 'Mobile - iOS'
        if 'Mobile' in user_agent or 'Android' in user_agent:
            return 'Mobile - Android'
        if 'Windows' in user_agent:
            return 'Desktop - Windows'
        if 'Macintosh' in user_agent or 'Mac OS X' in user_agent:
            return 'Desktop - macOS'
        if 'Linux' in user_agent:
            return 'Desktop - Linux'
        return 'Unknown'

    @staticmethod
    def load_weblogs_to_warehouse(metadata: ETLMetadata, log_file='data/weblogs.combined', batch_size=5000):
        """Parse Apache combined logs and load web visits idempotently."""
        logger.info("Loading weblogs to warehouse...")
        warehouse_session = DatabaseConnection.get_session('warehouse')

        try:
            if not os.path.exists(log_file):
                raise FileNotFoundError(f"Weblog file not found: {log_file}")

            with open(log_file, 'r') as logs:
                for line in logs:
                    metadata.records_read += 1
                    line = line.rstrip('\n')
                    match = ETLTransformer.LOG_PATTERN.match(line)

                    if not match:
                        metadata.log_rejection(metadata.records_read, "Failed to parse Apache combined log line", line[:500])
                        continue

                    try:
                        client_ip, username, timestamp, request, http_status, response_size, referer, user_agent = match.groups()
                        is_valid, validation_errors = DataValidator.validate_web_log({
                            'client_ip': client_ip,
                            'timestamp': timestamp,
                            'http_status': int(http_status),
                        })
                        if not is_valid:
                            metadata.log_rejection(metadata.records_read, '; '.join(validation_errors), line[:500])
                            continue

                        log_datetime = datetime.strptime(timestamp.split()[0], '%d/%b/%Y:%H:%M:%S')
                        visit_date = ETLTransformer.get_or_create_date_dimension(log_datetime.date())
                        device_type = ETLTransformer.device_from_user_agent(user_agent)
                        country = ETLTransformer.country_from_ip(client_ip)
                        visit_id = hashlib.sha256(line.encode('utf-8')).hexdigest()
                        username = '' if username == '-' else username
                        referer = '' if referer == '-' else referer
                        response_size_value = 0 if response_size == '-' else int(response_size)
                        client_ip_hash = ETLTransformer.hash_pii(client_ip)
                        username_hash = ETLTransformer.hash_pii(username) if username else None
                        user_agent_hash = ETLTransformer.hash_pii(user_agent)

                        insert_sql = text("""
                            INSERT INTO fact_web_visits
                            (visit_id, visit_date, client_ip_hash, username_hash, user_agent_hash, device_type,
                             country, referer, http_status, response_size)
                            VALUES
                            (:visit_id, :visit_date, :client_ip_hash, :username_hash, :user_agent_hash, :device_type,
                             :country, :referer, :http_status, :response_size)
                            ON CONFLICT (visit_id) DO UPDATE SET
                                visit_date = EXCLUDED.visit_date,
                                client_ip_hash = EXCLUDED.client_ip_hash,
                                username_hash = EXCLUDED.username_hash,
                                user_agent_hash = EXCLUDED.user_agent_hash,
                                device_type = EXCLUDED.device_type,
                                country = EXCLUDED.country,
                                referer = EXCLUDED.referer,
                                http_status = EXCLUDED.http_status,
                                response_size = EXCLUDED.response_size
                        """)
                        warehouse_session.execute(insert_sql, {
                            'visit_id': visit_id,
                            'visit_date': visit_date,
                            'client_ip_hash': client_ip_hash,
                            'username_hash': username_hash,
                            'user_agent_hash': user_agent_hash,
                            'device_type': device_type,
                            'country': country,
                            'referer': referer,
                            'http_status': int(http_status),
                            'response_size': response_size_value,
                        })
                        metadata.records_inserted += 1

                        if metadata.records_read % batch_size == 0:
                            warehouse_session.commit()
                            logger.info(f"Processed {metadata.records_read} weblog entries")

                    except Exception as e:
                        metadata.log_rejection(metadata.records_read, f"Error loading weblog line: {e}", line[:500])

            warehouse_session.commit()

        except Exception as e:
            warehouse_session.rollback()
            metadata.log_error(f"Error in load_weblogs_to_warehouse: {e}")
            raise
        finally:
            warehouse_session.close()

    @staticmethod
    def regenerate_reporting_tables():
        """Refresh aggregate tables used by the reports."""
        logger.info("Regenerating reporting aggregate tables...")
        session = DatabaseConnection.get_session('warehouse')

        try:
            session.execute(text("DELETE FROM agg_device_popularity"))
            session.execute(text("""
                INSERT INTO agg_device_popularity
                (device_type, visit_count, unique_users, percentage_of_total, rank_position)
                WITH device_stats AS (
                    SELECT
                        device_type,
                        COUNT(*) AS visit_count,
                        COUNT(DISTINCT COALESCE(username_hash, client_ip_hash)) AS unique_users,
                        ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER(), 2) AS percentage_of_total,
                        ROW_NUMBER() OVER (ORDER BY COUNT(*) DESC) AS rank_position
                    FROM fact_web_visits
                    WHERE device_type IS NOT NULL AND device_type <> 'Unknown'
                    GROUP BY device_type
                )
                SELECT device_type, visit_count, unique_users, percentage_of_total, rank_position
                FROM device_stats
                WHERE rank_position <= 5
            """))

            session.execute(text("DELETE FROM agg_product_by_country"))
            session.execute(text("""
                INSERT INTO agg_product_by_country
                (country, product_id, total_quantity, total_sales_amount, rank_position)
                WITH top_login_country AS (
                    SELECT country
                    FROM fact_web_visits
                    WHERE country IS NOT NULL AND country NOT IN ('Unknown', 'Other')
                    GROUP BY country
                    ORDER BY COUNT(DISTINCT COALESCE(username_hash, client_ip_hash)) DESC, COUNT(*) DESC
                    LIMIT 1
                ),
                product_stats AS (
                    SELECT
                        tlc.country,
                        fo.product_id,
                        SUM(fo.quantity) AS total_quantity,
                        SUM(fo.total_amount) AS total_sales_amount,
                        ROW_NUMBER() OVER (ORDER BY SUM(fo.quantity) DESC) AS rank_position
                    FROM fact_orders fo
                    JOIN dim_company dc ON fo.company_id = dc.company_id
                    CROSS JOIN top_login_country tlc
                    WHERE dc.country = tlc.country
                    GROUP BY tlc.country, fo.product_id
                )
                SELECT country, product_id, total_quantity, total_sales_amount, rank_position
                FROM product_stats
                WHERE rank_position <= 10
            """))

            session.execute(text("DELETE FROM agg_product_by_customer_country"))
            session.execute(text("""
                INSERT INTO agg_product_by_customer_country
                (country, product_id, total_quantity, total_sales_amount, rank_position)
                WITH top_login_country AS (
                    SELECT country
                    FROM fact_web_visits
                    WHERE country IS NOT NULL AND country NOT IN ('Unknown', 'Other')
                    GROUP BY country
                    ORDER BY COUNT(DISTINCT COALESCE(username_hash, client_ip_hash)) DESC, COUNT(*) DESC
                    LIMIT 1
                ),
                product_stats AS (
                    SELECT
                        tlc.country,
                        fo.product_id,
                        SUM(fo.quantity) AS total_quantity,
                        SUM(fo.total_amount) AS total_sales_amount,
                        ROW_NUMBER() OVER (ORDER BY SUM(fo.quantity) DESC) AS rank_position
                    FROM fact_orders fo
                    JOIN dim_customer dc ON fo.customer_id = dc.customer_id
                    CROSS JOIN top_login_country tlc
                    WHERE dc.country = tlc.country
                    GROUP BY tlc.country, fo.product_id
                )
                SELECT country, product_id, total_quantity, total_sales_amount, rank_position
                FROM product_stats
                WHERE rank_position <= 10
            """))

            session.execute(text("DELETE FROM agg_monthly_sales"))
            session.execute(text("""
                INSERT INTO agg_monthly_sales
                (year, month, company_id, total_orders, total_amount, average_order_value)
                SELECT
                    d.year,
                    d.month,
                    fo.company_id,
                    COUNT(*) AS total_orders,
                    SUM(fo.total_amount) AS total_amount,
                    ROUND(AVG(fo.total_amount), 2) AS average_order_value
                FROM fact_orders fo
                JOIN dim_date d ON fo.order_date = d.date_value
                WHERE d.date_value >= CURRENT_DATE - INTERVAL '12 months'
                GROUP BY d.year, d.month, fo.company_id
            """))

            session.commit()
            logger.info("Reporting aggregate tables regenerated")

        except Exception:
            session.rollback()
            raise
        finally:
            session.close()


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    print("ETL utilities module")
