#!/usr/bin/env python
"""View generated reports from the data warehouse"""
import sys
import os

project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_root)

from src.etl.reports import ReportGenerator
import json
from datetime import datetime

def print_header(title):
    """Print formatted header"""
    print(f"\n{'=' * 80}")
    print(f"  {title}")
    print(f"{'=' * 80}\n")

def print_devices_report():
    """Print top 5 devices report"""
    print_header("REPORT 1: Top 5 Most Popular Devices for B2B Clients")
    
    devices = ReportGenerator.get_top_devices(limit=5)
    
    if not devices:
        print("No data available")
        return
    
    print(f"{'Rank':<6} {'Device Type':<30} {'Visits':<10} {'Users':<10} {'%':<8}")
    print("-" * 80)
    
    for device in devices:
        print(f"{device['rank']:<6} {device['device_type']:<30} {device['visit_count']:<10} "
              f"{device['unique_users']:<10} {device['percentage']:<8}%")
    
    print()

def print_product_rows(products):
    """Print product popularity rows."""
    print(f"{'Rank':<6} {'Country':<15} {'Product Name':<30} {'Category':<15} {'Qty Sold':<12} {'Revenue':<18}")
    print("-" * 80)

    for product in products:
        print(f"{product['rank']:<6} {product['country']:<15} {product['product_name']:<30} {product['category']:<15} "
              f"{product['total_quantity']:<12} USD {product['total_revenue']:<14,.2f}")

    print()


def print_products_by_company_country_report():
    """Print popular products report filtered by company country."""
    print_header("REPORT 2A: Most Popular Products by Company Country")
    
    products = ReportGenerator.get_popular_products_by_company_country()
    
    if not products:
        print("No data available")
        return
    
    print_product_rows(products)


def print_products_by_customer_country_report():
    """Print popular products report filtered by customer country."""
    print_header("REPORT 2B: Most Popular Products by End Customer Country")

    products = ReportGenerator.get_popular_products_by_customer_country()

    if not products:
        print("No data available")
        return

    print_product_rows(products)

def print_monthly_sales_report():
    """Print monthly sales report"""
    print_header("REPORT 3: Sales of B2B Platform - Monthly for the Last Year")
    
    sales = ReportGenerator.get_monthly_sales()
    
    if not sales:
        print("No data available")
        return
    
    print(f"{'Month':<20} {'Year':<6} {'Orders':<10} {'Total Amount':<18} {'Avg Order Value':<18}")
    print("-" * 80)
    
    for sale in sales:
        month_year = f"{sale['month_name']} {sale['year']}"
        print(f"{month_year:<20} {sale['year']:<6} {sale['total_orders']:<10} "
              f"USD {sale['total_amount']:<15,.2f} USD {sale['average_order_value']:<15,.2f}")
    
    print()

def main():
    """Main entry point"""
    print("\n" + "=" * 80)
    print("  B2B E-Commerce Data Warehouse - Reports")
    print("  Generated on: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print("=" * 80)
    
    try:
        print_devices_report()
        print_products_by_company_country_report()
        print_products_by_customer_country_report()
        print_monthly_sales_report()
        
        print("=" * 80)
        print("  End of Reports")
        print("=" * 80 + "\n")
        
    except Exception as e:
        print(f"Error generating reports: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()
