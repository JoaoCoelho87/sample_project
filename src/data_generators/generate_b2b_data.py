"""B2B data generator - creates realistic B2B company and order data"""
import logging
from faker import Faker
from datetime import datetime, timedelta
import random
from sqlalchemy import text

try:
    from src.databases.db_connection import DatabaseConnection
except ImportError:
    from databases.db_connection import DatabaseConnection

logger = logging.getLogger(__name__)
fake = Faker()

def generate_cuit():
    """Generate a valid Argentine CUIT number"""
    return f"{random.randint(20, 27)}{random.randint(10000000, 99999999)}{random.randint(1, 9)}"

def generate_b2b_data(num_companies=100, num_suppliers=50, num_products_per_supplier=20,
                      num_customers=2000, num_price_catalogs=5000, num_orders=10000):
    """Generate and insert B2B data into source database"""
    
    logger.info("Starting B2B data generation...")
    session = DatabaseConnection.get_session('source')
    
    try:
        # Countries for realistic data
        countries = ['Argentina', 'Brazil', 'Chile', 'Colombia', 'Mexico', 'Peru', 'Uruguay']
        product_categories = ['Electronics', 'Machinery', 'Raw Materials', 'Chemicals', 
                            'Textiles', 'Construction', 'Agriculture']
        used_cuits = set()
        used_documents = set()

        def unique_cuit():
            while True:
                cuit = generate_cuit()
                if cuit not in used_cuits:
                    used_cuits.add(cuit)
                    return cuit

        def unique_document_number():
            while True:
                document_number = fake.numerify(text="###########")
                if document_number not in used_documents:
                    used_documents.add(document_number)
                    return document_number
        
        # Generate Companies
        logger.info(f"Generating {num_companies} companies...")
        company_ids = []
        for i in range(num_companies):
            sql = text("""
            INSERT INTO companies (cuit, name, country)
            VALUES (:cuit, :name, :country)
            RETURNING company_id
            """)
            result = session.execute(sql, {
                'cuit': unique_cuit(),
                'name': fake.company(),
                'country': random.choice(countries),
            })
            company_id = result.fetchone()[0]
            company_ids.append(company_id)
        
        session.commit()
        logger.info(f"Inserted {num_companies} companies")
        
        # Generate Suppliers
        logger.info(f"Generating {num_suppliers} suppliers...")
        supplier_ids = []
        for i in range(num_suppliers):
            company_id = random.choice(company_ids)
            sql = text("""
            INSERT INTO suppliers (company_id, cuit, name)
            VALUES (:company_id, :cuit, :name)
            RETURNING supplier_id
            """)
            result = session.execute(sql, {
                'company_id': company_id,
                'cuit': unique_cuit(),
                'name': fake.company(),
            })
            supplier_id = result.fetchone()[0]
            supplier_ids.append(supplier_id)
        
        session.commit()
        logger.info(f"Inserted {num_suppliers} suppliers")
        
        # Generate Products
        logger.info(f"Generating {num_suppliers * num_products_per_supplier} products...")
        product_ids = []
        product_default_prices = {}
        for supplier_id in supplier_ids:
            for j in range(num_products_per_supplier):
                price = round(random.uniform(10, 10000), 2)
                sql = text("""
                INSERT INTO products (supplier_id, name, description, category, default_price)
                VALUES (:supplier_id, :name, :description, :category, :default_price)
                RETURNING product_id
                """)
                result = session.execute(sql, {
                    'supplier_id': supplier_id,
                    'name': f"{fake.word()} {fake.word()}",
                    'description': fake.text(max_nb_chars=100),
                    'category': random.choice(product_categories),
                    'default_price': price,
                })
                product_id = result.fetchone()[0]
                product_ids.append(product_id)
                product_default_prices[product_id] = price
        
        session.commit()
        logger.info(f"Inserted {len(product_ids)} products")
        
        # Generate End Customers
        logger.info(f"Generating {num_customers} customers...")
        customer_ids = []
        for i in range(num_customers):
            sql = text("""
            INSERT INTO end_customers (document_number, full_name, country, date_of_birth)
            VALUES (:document_number, :full_name, :country, :date_of_birth)
            RETURNING customer_id
            """)
            result = session.execute(sql, {
                'document_number': unique_document_number(),
                'full_name': fake.name(),
                'country': random.choice(countries),
                'date_of_birth': fake.date_of_birth(minimum_age=18, maximum_age=80).isoformat(),
            })
            customer_id = result.fetchone()[0]
            customer_ids.append(customer_id)
        
        session.commit()
        logger.info(f"Inserted {num_customers} customers")
        
        # Generate Price Catalogs
        logger.info(f"Generating {num_price_catalogs} price catalog entries...")
        catalog_count = 0
        used_catalog_pairs = set()
        catalog_prices = {}
        max_unique_catalogs = len(company_ids) * len(product_ids)
        target_catalogs = min(num_price_catalogs, max_unique_catalogs)

        while catalog_count < target_catalogs:
            company_id = random.choice(company_ids)
            product_id = random.choice(product_ids)
            catalog_pair = (company_id, product_id)

            if catalog_pair in used_catalog_pairs:
                continue

            used_catalog_pairs.add(catalog_pair)
            custom_price = round(random.uniform(10, 15000), 2)
            sql = text("""
            INSERT INTO price_catalogs (company_id, product_id, custom_price, effective_date)
            VALUES (:company_id, :product_id, :custom_price, CURRENT_DATE)
            """)
            session.execute(sql, {
                'company_id': company_id,
                'product_id': product_id,
                'custom_price': custom_price,
            })
            catalog_prices[catalog_pair] = custom_price
            catalog_count += 1
        
        session.commit()
        logger.info(f"Inserted {catalog_count} price catalog entries")
        
        # Generate Orders
        logger.info(f"Generating {num_orders} orders...")
        base_date = datetime.now() - timedelta(days=365)
        
        for i in range(num_orders):
            company_id = random.choice(company_ids)
            customer_id = random.choice(customer_ids)
            product_id = random.choice(product_ids)
            
            # Find supplier for this product
            supplier_sql = text("SELECT supplier_id FROM products WHERE product_id = :product_id")
            result = session.execute(supplier_sql, {'product_id': product_id})
            supplier_id = result.fetchone()[0]
            
            quantity = random.randint(1, 100)
            unit_price = catalog_prices.get((company_id, product_id), product_default_prices[product_id])
            total_amount = round(quantity * unit_price, 2)
            order_date = base_date + timedelta(days=random.randint(0, 365))
            delivery_date = order_date + timedelta(days=random.randint(5, 30))
            status = random.choice(['pending', 'processing', 'shipped', 'delivered', 'cancelled'])
            
            sql = text("""
            INSERT INTO orders 
            (company_id, customer_id, product_id, supplier_id, quantity, order_date, 
             delivery_date, unit_price, total_amount, status)
            VALUES (:company_id, :customer_id, :product_id, :supplier_id, :quantity,
                    :order_date, :delivery_date, :unit_price, :total_amount, :status)
            """)
            session.execute(sql, {
                'company_id': company_id,
                'customer_id': customer_id,
                'product_id': product_id,
                'supplier_id': supplier_id,
                'quantity': quantity,
                'order_date': order_date.date().isoformat(),
                'delivery_date': delivery_date.date().isoformat(),
                'unit_price': unit_price,
                'total_amount': total_amount,
                'status': status,
            })
        
        session.commit()
        logger.info(f"Inserted {num_orders} orders")
        
        logger.info("B2B data generation completed successfully!")
        
    except Exception as e:
        session.rollback()
        logger.error(f"Error generating B2B data: {e}")
        raise
    finally:
        session.close()


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    generate_b2b_data()
