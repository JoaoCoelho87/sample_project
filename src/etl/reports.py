"""Report generation and querying module"""
import logging
from sqlalchemy import text

try:
    from src.databases.db_connection import DatabaseConnection
except ImportError:
    from databases.db_connection import DatabaseConnection

logger = logging.getLogger(__name__)

class ReportGenerator:
    """Generates the three main reports"""
    
    @staticmethod
    def get_top_devices(limit=5):
        """Get top 5 most popular devices for B2B clients"""
        session = DatabaseConnection.get_session('warehouse')
        
        try:
            sql = f"""
            SELECT 
                device_type,
                visit_count,
                unique_users,
                percentage_of_total,
                rank_position
            FROM agg_device_popularity
            ORDER BY rank_position
            LIMIT {limit}
            """
            
            results = session.execute(text(sql)).fetchall()
            
            report = []
            for device_type, visit_count, unique_users, percentage, rank in results:
                report.append({
                    'rank': rank,
                    'device_type': device_type,
                    'visit_count': visit_count,
                    'unique_users': unique_users,
                    'percentage': percentage
                })
            
            return report
            
        except Exception as e:
            logger.error(f"Error getting top devices: {e}")
            return []
        finally:
            session.close()
    
    @staticmethod
    def get_popular_products_by_company_country():
        """Get popular products filtered by company country."""
        session = DatabaseConnection.get_session('warehouse')
        
        try:
            sql = """
            SELECT 
                apc.country,
                dp.product_id,
                dp.product_name,
                dp.category,
                apc.total_quantity,
                apc.total_sales_amount,
                apc.rank_position
            FROM agg_product_by_country apc
            JOIN dim_product dp ON apc.product_id = dp.product_id
            ORDER BY apc.rank_position
            """
            
            results = session.execute(text(sql)).fetchall()
            
            report = []
            for country, product_id, product_name, category, quantity, revenue, rank in results:
                report.append({
                    'rank': rank,
                    'country': country,
                    'product_id': product_id,
                    'product_name': product_name,
                    'category': category,
                    'total_quantity': quantity,
                    'total_revenue': float(revenue) if revenue else 0,
                })
            
            return report
            
        except Exception as e:
            logger.error(f"Error getting popular products: {e}")
            return []
        finally:
            session.close()

    @staticmethod
    def get_popular_products_by_country():
        """Backward-compatible alias for the original required interpretation."""
        return ReportGenerator.get_popular_products_by_company_country()

    @staticmethod
    def get_popular_products_by_customer_country():
        """Get popular products filtered by end customer country."""
        session = DatabaseConnection.get_session('warehouse')

        try:
            sql = """
            SELECT
                apc.country,
                dp.product_id,
                dp.product_name,
                dp.category,
                apc.total_quantity,
                apc.total_sales_amount,
                apc.rank_position
            FROM agg_product_by_customer_country apc
            JOIN dim_product dp ON apc.product_id = dp.product_id
            ORDER BY apc.rank_position
            """

            results = session.execute(text(sql)).fetchall()

            report = []
            for country, product_id, product_name, category, quantity, revenue, rank in results:
                report.append({
                    'rank': rank,
                    'country': country,
                    'product_id': product_id,
                    'product_name': product_name,
                    'category': category,
                    'total_quantity': quantity,
                    'total_revenue': float(revenue) if revenue else 0,
                })

            return report

        except Exception as e:
            logger.error(f"Error getting popular products by customer country: {e}")
            return []
        finally:
            session.close()
    
    @staticmethod
    def get_monthly_sales(limit_months=12):
        """Get monthly sales for the last year"""
        session = DatabaseConnection.get_session('warehouse')
        
        try:
            sql = f"""
            SELECT 
                ams.year,
                ams.month,
                SUM(total_orders) as total_orders,
                SUM(total_amount) as total_amount,
                ROUND(AVG(average_order_value), 2) as avg_order_value
            FROM agg_monthly_sales ams
            GROUP BY ams.year, ams.month
            ORDER BY ams.year DESC, ams.month DESC
            LIMIT {limit_months}
            """
            
            results = session.execute(text(sql)).fetchall()
            
            report = []
            for year_val, month_val, orders, amount, avg_value in results:
                month_names = ['', 'January', 'February', 'March', 'April', 'May', 'June',
                             'July', 'August', 'September', 'October', 'November', 'December']
                report.append({
                    'year': year_val,
                    'month': month_val,
                    'month_name': month_names[month_val],
                    'total_orders': orders,
                    'total_amount': float(amount) if amount else 0,
                    'average_order_value': float(avg_value) if avg_value else 0
                })
            
            return report
            
        except Exception as e:
            logger.error(f"Error getting monthly sales: {e}")
            return []
        finally:
            session.close()


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    
    print("\n=== TOP 5 DEVICES ===")
    devices = ReportGenerator.get_top_devices()
    for device in devices:
        print(f"{device['rank']}. {device['device_type']}: {device['visit_count']} visits ({device['percentage']}%)")
    
    print("\n=== TOP PRODUCTS ===")
    products = ReportGenerator.get_popular_products_by_company_country()
    for product in products:
        print(f"{product['rank']}. {product['product_name']}: {product['total_quantity']} units, USD {product['total_revenue']}")

    print("\n=== TOP PRODUCTS BY CUSTOMER COUNTRY ===")
    products = ReportGenerator.get_popular_products_by_customer_country()
    for product in products:
        print(f"{product['rank']}. {product['product_name']}: {product['total_quantity']} units, USD {product['total_revenue']}")
    
    print("\n=== MONTHLY SALES (LAST YEAR) ===")
    sales = ReportGenerator.get_monthly_sales()
    for sale in sales:
        print(f"{sale['month_name']} {sale['year']}: {sale['total_orders']} orders, USD {sale['total_amount']}")
