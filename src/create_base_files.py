# src/create_base_files.py
"""
Generates ALL base files for the Noor Fashion data pipeline.
This script combines the logic for creating both ad performance and sales base data.
Version: 2.0
"""
import pandas as pd
import numpy as np
import os
import logging

# --- 1. Basic Setup and Configuration ---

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
CONFIG_DATA_DIR = os.path.join(BASE_PATH, 'configs', 'data')

AVG_BASE_ORDERS_PER_DAY = 100 

# --- 2. Core Generation Functions ---

def create_base_ad_performance():
    """Generates a clean, unmultiplied base file for Fact_AdPerformance."""
    logging.info("--- Starting Base Ad Performance File Generation ---")
    output_path = os.path.join(BASE_DATA_DIR, 'fact_adperformance_base.csv')
    
    try:
        logging.info("Loading dimension and config files for ad performance...")
        dim_date = pd.read_csv(os.path.join(FINAL_DATA_DIR, 'dim_date.csv'))
        dim_campaign = pd.read_csv(os.path.join(FINAL_DATA_DIR, 'dim_campaign.csv'))
        campaigns_config = pd.read_csv(os.path.join(CONFIG_DATA_DIR, 'campaigns.csv'))

        dim_date['Full_Date'] = pd.to_datetime(dim_date['Full_Date'])
        dim_campaign['Launch_Date'] = pd.to_datetime(dim_campaign['Launch_Date'])
        dim_campaign['End_Date'] = pd.to_datetime(dim_campaign['End_Date'])

        rows = []
        logging.info("Generating base data for each active campaign-day...")
        for _, date_row in dim_date.iterrows():
            current_date = date_row['Full_Date']
            active_campaigns = dim_campaign[
                (dim_campaign['Launch_Date'] <= current_date) & 
                (dim_campaign['End_Date'] >= current_date)
            ]

            for _, campaign_row in active_campaigns.iterrows():
                campaign_config = campaigns_config[campaigns_config['name'] == campaign_row['Campaign_Name']]
                if campaign_config.empty:
                    continue

                campaign_days = (campaign_row['End_Date'] - campaign_row['Launch_Date']).days + 1
                if campaign_days <= 0: continue

                daily_budget_usd = campaign_config['budget_usd'].iloc[0] / campaign_days
                daily_spend_aed = daily_budget_usd * 3.67
                
                ctr_base = campaign_config['ctr_base'].iloc[0]
                cpc_base_aed = campaign_config['cpc_base'].iloc[0] * 3.67
                
                impressions = (daily_spend_aed / cpc_base_aed) / ctr_base if ctr_base > 0 and cpc_base_aed > 0 else 0
                clicks = impressions * ctr_base

                rows.append({
                    'Date_ID': date_row['Date_ID'],
                    'Channel_ID': campaign_row['Channel_ID'],
                    'Campaign_ID': campaign_row['Campaign_ID'],
                    'Spend_AED': daily_spend_aed,
                    'Impressions': round(impressions),
                    'Clicks': round(clicks),
                    'Conversions': 0 # Placeholder
                })
        
        base_df = pd.DataFrame(rows)
        os.makedirs(BASE_DATA_DIR, exist_ok=True)
        base_df.to_csv(output_path, index=False)
        logging.info(f"Clean ad performance base file created successfully at: {output_path}")

    except Exception as e:
        logging.error(f"An unexpected error occurred during ad performance base generation: {e}")
        if os.path.exists(output_path):
            os.remove(output_path)
            logging.info(f"Removed potentially corrupted file at {output_path}")

def create_base_sales_file():
    """Generates a clean, unmultiplied base file for Fact_Sales."""
    logging.info("--- Starting Base Sales File Generation ---")
    output_path = os.path.join(BASE_DATA_DIR, 'fact_sales_base.csv')
    
    try:
        logging.info("Loading dimension tables for sales...")
        dim_date = pd.read_csv(os.path.join(FINAL_DATA_DIR, 'dim_date.csv'))
        dim_customer = pd.read_csv(os.path.join(FINAL_DATA_DIR, 'dim_customer.csv'))
        dim_product = pd.read_csv(os.path.join(FINAL_DATA_DIR, 'dim_product.csv'))
    except FileNotFoundError as e:
        logging.error(f"FATAL: Dimension file not found. Please ensure all Dim tables exist in data/final/. Error: {e}")
        return

    customer_ids = dim_customer['Customer_ID'].tolist()
    product_ids = dim_product['Product_ID'].tolist()
    
    all_order_items = []
    order_id_counter = 10001

    logging.info(f"Generating base sales data with an average of {AVG_BASE_ORDERS_PER_DAY} orders per day...")
    try:
        for _, date_row in dim_date.iterrows():
            date_id = date_row['Date_ID']
            num_orders_today = np.random.poisson(AVG_BASE_ORDERS_PER_DAY)
            
            for _ in range(num_orders_today):
                order_id_str = f"ORD-{order_id_counter}"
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

        base_sales_df = pd.DataFrame(all_order_items)
        os.makedirs(BASE_DATA_DIR, exist_ok=True)
        base_sales_df.to_csv(output_path, index=False)
        
        logging.info(f"Successfully created base sales file with {base_sales_df['Order_ID'].nunique()} orders and {len(base_sales_df)} line items.")
        logging.info(f"Clean base sales file is ready at: {output_path}")

    except Exception as e:
        logging.error(f"An unexpected error occurred during base sales generation: {e}")
        if os.path.exists(output_path):
            os.remove(output_path)
            logging.info(f"Removed potentially corrupted file at {output_path}")

# --- 3. Main Orchestrator ---
def main():
    """Orchestrates the generation of all base files."""
    logging.info("====== Starting Generation of ALL Base Files ======")
    np.random.seed(2025) # Set seed for reproducibility

    create_base_ad_performance()
    print("-" * 60) # Visual separator in the log
    create_base_sales_file()

    logging.info("====== All Base Files Generated Successfully ======")

if __name__ == "__main__":
    main()