# src/generate_sales_pipeline.py
"""
Noor Fashion Data Pipeline - Phase 2
Generates Fact_Sales, Fact_Overheads, and synchronizes Conversions.
Version: 1.4 - Fixed ValueError on Campaign_ID type conversion.
"""
import pandas as pd
import numpy as np
import yaml
import json
import os
import logging
from datetime import datetime

# --- 1. Basic Setup and Configuration ---

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler()
    ]
)

try:
    BASE_PATH = os.path.dirname(os.path.dirname(__file__))
except NameError:
    BASE_PATH = os.getcwd()

def load_all_dataframes(params: dict) -> dict:
    """Loads all necessary dataframes into memory using the robust 'python' engine."""
    logging.info("Loading all required input dataframes...")
    paths = {
        "sales_base": os.path.join(BASE_PATH, 'data', 'base', 'fact_sales_base.csv'),
        "ad_performance": os.path.join(BASE_PATH, 'data', 'final', 'Fact_AdPerformance.csv'),
        "dim_product": os.path.join(BASE_PATH, 'data', 'final', 'dim_product.csv'),
        "dim_date": os.path.join(BASE_PATH, 'data', 'final', 'dim_date.csv'),
        "dim_campaign": os.path.join(BASE_PATH, 'data', 'final', 'dim_campaign.csv'),
        "overheads_base": os.path.join(BASE_PATH, 'configs', 'data', 'overheads.csv'),
    }
    
    dataframes = {}
    
    for name, path in paths.items():
        try:
            dataframes[name] = pd.read_csv(path, engine='python')
        except FileNotFoundError:
            logging.error(f"FATAL: Required file not found at: {path}")
            raise
        except Exception as e:
            logging.error(f"FATAL: Could not read file '{path}'. Error: {e}")
            raise

    with open(os.path.join(BASE_PATH, params['data_paths']['scenarios']), 'r', encoding="utf-8") as f:
        dataframes['scenarios'] = json.load(f)
    with open(os.path.join(BASE_PATH, params['data_paths']['noise_rules']), 'r', encoding="utf-8") as f:
        dataframes['noise_rules'] = json.load(f)

    logging.info("All dataframes loaded successfully.")
    return dataframes

def get_active_scenario(date: datetime, scenarios: list):
    """Finds the highest priority scenario for a given date."""
    for s in scenarios:
        if s['scenario_name'].lower() != 'normal' and pd.to_datetime(s['start_date']) <= date <= pd.to_datetime(s['end_date']):
            return s
    return next((s for s in scenarios if s['scenario_name'].lower() == 'normal'), None)


# --- 2. Core Logic Functions ---

def generate_fact_sales(dfs: dict, params: dict) -> pd.DataFrame:
    """Generates the Fact_Sales table by applying scenarios and attribution logic."""
    logging.info("--- Starting Step 3: Generate Fact_Sales with Attribution ---")
    
    sales_base = dfs['sales_base']
    ad_perf = dfs['ad_performance']
    dim_product = dfs['dim_product'].set_index('Product_ID')
    dim_date = dfs['dim_date']
    dim_date['Full_Date'] = pd.to_datetime(dim_date['Full_Date'])
    
    daily_order_counts = sales_base.groupby('Date_ID')['Order_ID'].nunique().reset_index()
    daily_order_counts = daily_order_counts.rename(columns={'Order_ID': 'Base_Order_Count'})
    
    final_sales_rows = []
    
    for _, date_row in dim_date.iterrows():
        date_id = date_row['Date_ID']
        current_date = date_row['Full_Date']
        
        base_count_series = daily_order_counts[daily_order_counts['Date_ID'] == date_id]
        if base_count_series.empty:
            continue
            
        base_order_count = base_count_series['Base_Order_Count'].iloc[0]

        active_scenario = get_active_scenario(current_date, dfs['scenarios'])
        sales_multiplier = active_scenario.get('sales_multiplier', 1.0) if active_scenario else 1.0
        
        weekend_spike = 1.0
        if 'sales_noise' in dfs['noise_rules'] and date_row['Is_Weekend'] and dfs['noise_rules']['sales_noise'].get('weekend_spike', 0) > 0:
            weekend_spike = dfs['noise_rules']['sales_noise']['weekend_spike']
        
        final_order_count = round(base_order_count * sales_multiplier * weekend_spike)
        
        if final_order_count == 0:
            continue
        
        day_orders_base = sales_base[sales_base['Date_ID'] == date_id].sample(final_order_count, replace=True)
        
        attribution_ratio = params['attribution']['single_touch_ratio']
        num_attributed_orders = round(final_order_count * attribution_ratio)
        
        daily_ad_perf = ad_perf[ad_perf['Date_ID'] == date_id]
        
        attributed_campaign_ids = [np.nan] * final_order_count
        
        if not daily_ad_perf.empty and daily_ad_perf['Clicks'].sum() > 0:
            campaign_ids = daily_ad_perf['Campaign_ID']
            weights = daily_ad_perf['Clicks'] / daily_ad_perf['Clicks'].sum()
            
            weights = weights.fillna(0)
            if weights.sum() > 0:
                weights /= weights.sum()
            else:
                weights = np.ones(len(campaign_ids)) / len(campaign_ids)

            attributed_campaign_ids[:num_attributed_orders] = np.random.choice(
                campaign_ids, size=num_attributed_orders, p=weights
            )
            np.random.shuffle(attributed_campaign_ids)

        day_orders_base['Campaign_ID'] = attributed_campaign_ids
        
        day_orders_base = day_orders_base.join(dim_product, on='Product_ID')
        day_orders_base['Revenue_AED'] = day_orders_base['Quantity'] * day_orders_base['Unit_ListPrice_AED']
        day_orders_base['COGS_AED'] = day_orders_base['Quantity'] * day_orders_base['Unit_COGS_AED']
        day_orders_base['Gross_Profit_AED'] = day_orders_base['Revenue_AED'] - day_orders_base['COGS_AED']
        
        final_sales_rows.append(day_orders_base)

    if not final_sales_rows:
        logging.warning("No sales rows were generated. The final Fact_Sales table will be empty.")
        return pd.DataFrame(columns=[
            'Date_ID', 'Order_ID', 'Customer_ID', 'Product_ID', 
            'Campaign_ID', 'Quantity', 'Revenue_AED', 'COGS_AED', 'Gross_Profit_AED'
        ])

    final_sales_df = pd.concat(final_sales_rows, ignore_index=True)
    logging.info("Fact_Sales generated successfully.")
    
    final_columns = [
        'Date_ID', 'Order_ID', 'Customer_ID', 'Product_ID', 
        'Campaign_ID', 'Quantity', 'Revenue_AED', 'COGS_AED', 'Gross_Profit_AED'
    ]
    return final_sales_df[final_columns]


def synchronize_conversions(fact_sales_df: pd.DataFrame, fact_ad_perf_df: pd.DataFrame) -> pd.DataFrame:
    """Updates the Conversions column in Fact_AdPerformance based on Fact_Sales data."""
    logging.info("--- Starting Step 4: Synchronize Conversions ---")
    
    updated_ad_perf = fact_ad_perf_df.copy()

    if fact_sales_df.empty:
        logging.warning("Fact_Sales is empty, no conversions to synchronize.")
        updated_ad_perf['Conversions'] = 0
        return updated_ad_perf

    attributed_sales = fact_sales_df.dropna(subset=['Campaign_ID'])
    
    if attributed_sales.empty:
        logging.info("No attributed sales found, all conversions will be zero.")
        updated_ad_perf['Conversions'] = 0
        return updated_ad_perf

    conversion_counts = attributed_sales.groupby(['Date_ID', 'Campaign_ID'])['Order_ID'].nunique().reset_index()
    conversion_counts = conversion_counts.rename(columns={'Order_ID': 'Conversions_new'})
    
    # --- START OF CORRECTION ---
    # Ensure both key columns are of the same type (object/string) before merging to avoid errors.
    updated_ad_perf['Campaign_ID'] = updated_ad_perf['Campaign_ID'].astype(str)
    conversion_counts['Campaign_ID'] = conversion_counts['Campaign_ID'].astype(str)
    # The problematic line below is now removed.
    # conversion_counts['Campaign_ID'] = conversion_counts['Campaign_ID'].astype(int) 
    # --- END OF CORRECTION ---

    updated_ad_perf = updated_ad_perf.merge(conversion_counts, on=['Date_ID', 'Campaign_ID'], how='left')
    
    updated_ad_perf['Conversions_new'] = updated_ad_perf['Conversions_new'].fillna(0)
    # Ensure final conversion column is integer
    updated_ad_perf['Conversions'] = updated_ad_perf['Conversions_new'].astype(int)
    
    logging.info("Conversions synchronized successfully.")
    return updated_ad_perf.drop(columns=['Conversions_new'])


def generate_fact_overheads(dfs: dict, params: dict) -> pd.DataFrame:
    """Generates the Fact_Overheads table from the detailed 5-column base config file."""
    logging.info("--- Starting Step 5: Generate Fact_Overheads ---")
    overheads_base = dfs['overheads_base']
    dim_date = dfs['dim_date']
    
    month_to_date_id = dim_date.groupby('Month')['Date_ID'].min()
    
    all_overheads_rows = []
    
    for month_num in range(1, 13):
        for _, row in overheads_base.iterrows():
            amount_aed = row['monthly_cost_usd'] * 3.67
            
            all_overheads_rows.append({
                'Month_Date_ID': month_to_date_id[month_num],
                'Cost_Category': row['category'],
                'Amount_AED': amount_aed
            })
            
    final_overheads_df = pd.DataFrame(all_overheads_rows)
    logging.info("Fact_Overheads generated successfully from detailed source file.")
    return final_overheads_df


# --- 3. Main Orchestrator ---

def main():
    """Main pipeline orchestrator."""
    logging.info("====== Starting Sales & Overheads Generation Pipeline ======")
    
    try:
        params = yaml.safe_load(open(os.path.join(BASE_PATH, 'configs', 'params.yaml'), 'r', encoding="utf-8"))
        dataframes = load_all_dataframes(params)
    except Exception as e:
        logging.error(f"Pipeline failed during data loading. Please check input files. Error: {e}")
        return

    fact_sales = generate_fact_sales(dataframes, params)
    fact_ad_performance_updated = synchronize_conversions(fact_sales, dataframes['ad_performance'])
    fact_overheads = generate_fact_overheads(dataframes, params)
    
    final_dir = os.path.join(BASE_PATH, params['output']['data_final_dir'])
    os.makedirs(final_dir, exist_ok=True)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    
    sales_path = os.path.join(final_dir, f'Fact_Sales_{timestamp}.csv')
    ad_perf_path = os.path.join(final_dir, f'Fact_AdPerformance_{timestamp}.csv')
    overheads_path = os.path.join(final_dir, f'Fact_Overheads_{timestamp}.csv')
    
    fact_sales.to_csv(sales_path, index=False)
    logging.info(f"Successfully saved final sales data to: {sales_path}")
    
    fact_ad_performance_updated.to_csv(ad_perf_path, index=False)
    logging.info(f"Successfully saved updated ad performance data to: {ad_perf_path}")
    
    fact_overheads.to_csv(overheads_path, index=False)
    logging.info(f"Successfully saved final overheads data to: {overheads_path}")
    
    logging.info("====== Pipeline Finished Successfully ======")

if __name__ == "__main__":
    np.random.seed(2025)
    main()