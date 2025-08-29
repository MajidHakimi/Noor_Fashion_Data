# src/create_sales_base.py (Version 1.1 - More Robust)
import pandas as pd
import numpy as np
import os
import logging

# --- Basic Setup ---
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler() # Outputs logs to the console
    ]
)
try:
    BASE_PATH = os.path.dirname(os.path.dirname(__file__))
except NameError:
    BASE_PATH = os.getcwd()

FINAL_DATA_DIR = os.path.join(BASE_PATH, 'data', 'final')
BASE_DATA_DIR = os.path.join(BASE_PATH, 'data', 'base')

# --- Configuration ---
AVG_BASE_ORDERS_PER_DAY = 100 

def create_base_sales_file():
    """Generates a clean, unmultiplied base file for Fact_Sales."""
    logging.info("--- Starting Base Sales File Generation (v1.1) ---")
    
    # Load required dimension tables
    try:
        dim_date = pd.read_csv(os.path.join(FINAL_DATA_DIR, 'dim_date.csv'))
        dim_customer = pd.read_csv(os.path.join(FINAL_DATA_DIR, 'dim_customer.csv'))
        dim_product = pd.read_csv(os.path.join(FINAL_DATA_DIR, 'dim_product.csv'))
        logging.info("Dimension tables loaded successfully.")
    except FileNotFoundError as e:
        logging.error(f"FATAL: Dimension file not found. Please ensure all Dim tables exist in data/final/. Error: {e}")
        return

    customer_ids = dim_customer['Customer_ID'].tolist()
    product_ids = dim_product['Product_ID'].tolist()
    
    all_order_items = []
    order_id_counter = 10001 # Start from a higher number

    logging.info(f"Generating base sales data with an average of {AVG_BASE_ORDERS_PER_DAY} orders per day...")
    try:
        # Daily loop to create a baseline of orders
        for _, date_row in dim_date.iterrows():
            date_id = date_row['Date_ID']
            
            # Simulate a variable number of orders each day around the average
            num_orders_today = np.random.poisson(AVG_BASE_ORDERS_PER_DAY)
            
            for _ in range(num_orders_today):
                order_id_str = f"ORD-{order_id_counter}"
                
                # Each order has 1 to 3 items
                num_items_in_order = np.random.randint(1, 4)
                
                for _ in range(num_items_in_order):
                    all_order_items.append({
                        "Date_ID": date_id,
                        "Order_ID": order_id_str,
                        "Customer_ID": np.random.choice(customer_ids),
                        "Product_ID": np.random.choice(product_ids),
                        "Quantity": 1
                    })
                
                order_id_counter += 1

        if not all_order_items:
            logging.error("No order items were generated. Check if input dimension tables are empty.")
            return

        base_sales_df = pd.DataFrame(all_order_items)
        
        os.makedirs(BASE_DATA_DIR, exist_ok=True)
        output_path = os.path.join(BASE_DATA_DIR, 'fact_sales_base.csv')
        base_sales_df.to_csv(output_path, index=False)
        
        logging.info(f"Successfully created base sales file with {base_sales_df['Order_ID'].nunique()} orders and {len(base_sales_df)} line items.")
        logging.info(f"Clean base file is ready at: {output_path}")

    except Exception as e:
        logging.error(f"An unexpected error occurred during base sales generation: {e}")
        # Clean up a potentially corrupted file if it was created
        if os.path.exists(output_path):
            os.remove(output_path)
            logging.info(f"Removed potentially corrupted file at {output_path}")

if __name__ == "__main__":
    np.random.seed(2025)
    create_base_sales_file()