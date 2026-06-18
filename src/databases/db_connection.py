"""Database connection utilities and helpers"""
import os
from sqlalchemy import create_engine, text, pool
from sqlalchemy.orm import sessionmaker, Session
from dotenv import load_dotenv
import logging

load_dotenv()

logger = logging.getLogger(__name__)


def _has_executable_sql(statement: str) -> bool:
    """Return True when a split SQL statement contains non-comment SQL."""
    for line in statement.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith('--'):
            return True
    return False

class DatabaseConfig:
    """Database configuration"""
    
    def __init__(self, db_type='source'):
        if db_type == 'source':
            self.host = os.getenv('DB_HOST', 'localhost')
            self.port = os.getenv('DB_PORT', '5432')
            self.user = os.getenv('DB_USER', 'etl_user')
            self.password = os.getenv('DB_PASSWORD', 'etl_password')
            self.database = os.getenv('DB_SOURCE', 'b2b_source')
        elif db_type == 'warehouse':
            self.host = os.getenv('DB_HOST', 'localhost')
            self.port = os.getenv('DB_PORT', '5432')
            self.user = os.getenv('DB_USER', 'etl_user')
            self.password = os.getenv('DB_PASSWORD', 'etl_password')
            self.database = os.getenv('DB_WAREHOUSE', 'b2b_warehouse')
        else:
            raise ValueError(f"Unknown database type: {db_type}")

    def get_connection_string(self):
        """Get SQLAlchemy connection string"""
        return f"postgresql+psycopg2://{self.user}:{self.password}@{self.host}:{self.port}/{self.database}"


class DatabaseConnection:
    """Manages database connections"""
    
    _engines = {}
    
    @classmethod
    def get_engine(cls, db_type='source'):
        """Get or create database engine"""
        if db_type not in cls._engines:
            config = DatabaseConfig(db_type)
            try:
                cls._engines[db_type] = create_engine(
                    config.get_connection_string(),
                    pool_pre_ping=True,
                    pool_size=10,
                    max_overflow=20,
                    echo=False
                )
                logger.info(f"Created {db_type} database engine")
            except Exception as e:
                logger.error(f"Failed to create {db_type} database engine: {e}")
                raise
        return cls._engines[db_type]
    
    @classmethod
    def get_session(cls, db_type='source') -> Session:
        """Get database session"""
        engine = cls.get_engine(db_type)
        SessionLocal = sessionmaker(bind=engine)
        return SessionLocal()
    
    @classmethod
    def execute_query(cls, query: str, db_type='source', params=None):
        """Execute raw SQL query"""
        session = cls.get_session(db_type)
        try:
            result = session.execute(text(query), params or {})
            session.commit()
            return result
        except Exception as e:
            session.rollback()
            logger.error(f"Query execution failed: {e}")
            raise
        finally:
            session.close()
    
    @classmethod
    def close_all(cls):
        """Close all database connections"""
        for engine in cls._engines.values():
            engine.dispose()
        cls._engines.clear()


def create_databases():
    """Create databases if they don't exist"""
    try:
        # Connect to default postgres database
        config = DatabaseConfig('source')
        admin_engine = create_engine(
            f"postgresql+psycopg2://{config.user}:{config.password}@{config.host}:{config.port}/postgres",
            isolation_level='AUTOCOMMIT'
        )
        
        with admin_engine.connect() as conn:
            for database_name in [
                os.getenv('DB_SOURCE', 'b2b_source'),
                os.getenv('DB_WAREHOUSE', 'b2b_warehouse'),
            ]:
                exists = conn.execute(
                    text("SELECT 1 FROM pg_database WHERE datname = :database_name"),
                    {'database_name': database_name},
                ).fetchone()

                if exists:
                    logger.info(f"Database {database_name} already exists")
                    continue

                conn.execute(text(f"CREATE DATABASE {database_name}"))
                logger.info(f"Created {database_name} database")
            
        admin_engine.dispose()
    except Exception as e:
        logger.error(f"Error creating databases: {e}")
        raise


def init_source_database():
    """Initialize source database with schema"""
    logger.info("Initializing source database...")
    
    sql_file = os.path.join(os.path.dirname(__file__), 'init_source.sql')
    with open(sql_file, 'r') as f:
        sql_script = f.read()
    
    engine = DatabaseConnection.get_engine('source')
    with engine.connect() as conn:
        conn.connection.isolation_level = 0  # Autocommit mode
        for statement in sql_script.split(';'):
            statement = statement.strip()
            if _has_executable_sql(statement):
                try:
                    conn.execute(text(statement))
                except Exception as e:
                    logger.warning(f"Statement failed (continuing): {e}")
        conn.connection.isolation_level = 1  # Back to normal
    
    logger.info("Source database initialized successfully")


def init_warehouse_database():
    """Initialize warehouse database with schema"""
    logger.info("Initializing warehouse database...")
    
    sql_file = os.path.join(os.path.dirname(__file__), 'init_warehouse.sql')
    with open(sql_file, 'r') as f:
        sql_script = f.read()
    
    engine = DatabaseConnection.get_engine('warehouse')
    with engine.connect() as conn:
        conn.connection.isolation_level = 0  # Autocommit mode
        for statement in sql_script.split(';'):
            statement = statement.strip()
            if _has_executable_sql(statement):
                try:
                    conn.execute(text(statement))
                except Exception as e:
                    logger.warning(f"Statement failed (continuing): {e}")
        conn.connection.isolation_level = 1
    
    logger.info("Warehouse database initialized successfully")


def reset_demo_data():
    """Clear demo data so the initial load can be safely rerun."""
    logger.info("Resetting source and warehouse demo data...")

    reset_tables = {
        'source': [
            'etl_audit',
            'orders',
            'price_catalogs',
            'end_customers',
            'products',
            'suppliers',
            'companies',
        ],
        'warehouse': [
            'dw_etl_rejections',
            'dw_etl_audit',
            'agg_product_by_customer_country',
            'agg_product_by_country',
            'agg_device_popularity',
            'agg_monthly_sales',
            'fact_web_visits',
            'fact_orders',
            'dim_date',
            'dim_customer',
            'dim_product',
            'dim_supplier',
            'dim_company',
        ],
    }

    for db_type, table_names in reset_tables.items():
        engine = DatabaseConnection.get_engine(db_type)
        with engine.begin() as conn:
            existing_tables = conn.execute(text("""
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'public'
                  AND table_name = ANY(:table_names)
            """), {'table_names': table_names}).scalars().all()

            if existing_tables:
                tables_sql = ', '.join(existing_tables)
                conn.execute(text(f"TRUNCATE TABLE {tables_sql} RESTART IDENTITY CASCADE"))

    logger.info("Demo data reset completed")


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    create_databases()
    init_source_database()
    init_warehouse_database()
