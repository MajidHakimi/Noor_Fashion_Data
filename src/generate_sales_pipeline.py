# src/generate_sales_pipeline.py
"""
Noor Fashion Data Pipeline - Final Orchestrator
Generates all Fact tables (AdPerformance, Sales, Overheads) from base files.
Version: 2.0 - Consolidates all logic and fixes the dependency loop.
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

def load_required_data(params: dict) -> dict:
    """Loads all necessary base and dimension dataframes."""
    logging.info("Loading all required input dataframes...")
    
    # Define paths
    base_dir = os.path.join(BASE_PATH, 'data', 'base')
    final_dir = os.path.join(BASE_PATH, 'data', 'final')
    config_dir = os.path.join(BASE_PATH, 'configs', 'data')

    paths = {
        "ad_perf_base": os.path.join(base_dir, 'fact_adperformance_base.csv'),
        "sales_base": os.path.join(base_dir, 'fact_sales_base.csv'),
        "dim_product": os.path.join(final_dir, 'dim_product.csv'),
        "dim_date": os.path.join(final_dir, 'dim_date.csv'),
        "dim_campaign": os.path.join(final_dir, 'dim_campaign.csv'),
        "dim_channel": os.path.join(final_dir, 'dim_channel.csv'),
        "campaigns_config": os.path.join(config_dir, 'campaigns.csv'),
        "overheads_base": os.path.join(config_dir, 'overheads.csv'),
    }
    
    dataframes = {}
    for name, path in paths.items():
        try:
            dataframes[name] = pd.read_csv(path, engine='python')
        except FileNotFoundError:
            logging.error(f"FATAL: Required file not found at: {path}. Please run `generate_dim.py` and `create_base_files.py` first.")
            raise
    
    with open(os.path.join(config_dir, 'scenarios.json'), 'r', encoding="utf-8") as f:
        dataframes['scenarios'] = json.load(f)
    with open(os.path.join(config_dir, 'noise_rules.json'), 'r', encoding="utf-8") as f:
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

def apply_ad_perf_scenarios(dfs: dict) -> pd.DataFrame:
    """Applies scenarios and noise to the base ad performance data."""
    logging.info("--- Starting Step 2A: Applying Scenarios to Ad Performance ---")
    
    ad_perf_base = dfs['ad_perf_base']
    dim_date = dfs['dim_date']
    dim_campaign = dfs['dim_campaign'].set_index('Campaign_ID')
    dim_channel = dfs['dim_channel'].set_index('Channel_ID')
    campaigns_config = dfs['campaigns_config'].set_index('name')
    scenarios = dfs['scenarios']
    
    merged_df = ad_perf_base.merge(dim_date[['Date_ID', 'Full_Date']], on='Date_ID')
    merged_df['Full_Date'] = pd.to_datetime(merged_df['Full_Date'])
    
    campaign_ctr_map = campaigns_config['ctr_base']
    merged_df['Campaign_Name'] = merged_df['Campaign_ID'].map(dim_campaign['Campaign_Name'])
    merged_df['CTR_Base'] = merged_df['Campaign_Name'].map(campaign_ctr_map)
    
    def _apply_logic_to_row(row):
        date = row['Full_Date']
        campaign_name = row['Campaign_Name']
        channel_name = dim_channel.loc[row['Channel_ID']]['Channel_Name']
        active_scenario = get_active_scenario(date, scenarios)
        
        new_row = row.copy()
        
        if "always-on meta retargeting" in campaign_name.lower():
            spend_multiplier = 1.0
        else:
            channel_key = channel_name.split(' ')[0].lower()
            specific_key = f"spend_multiplier_{channel_key}"
            spend_multiplier = active_scenario.get(specific_key, active_scenario.get('spend_multiplier_all', 1.0))
        
        new_row['Spend_AED'] *= spend_multiplier
        
        ctr_multiplier = active_scenario.get('ctr_multiplier', 1.0)
        new_ctr = row['CTR_Base'] * ctr_multiplier
        new_row['Clicks'] = round(row['Impressions'] * new_ctr)
        
        return new_row

    processed_df = merged_df.apply(_apply_logic_to_row, axis=1)
    logging.info("Ad performance scenarios applied successfully.")
    return processed_df

def generate_fact_sales(dfs: dict, ad_perf_with_scenarios: pd.DataFrame, params: dict) -> pd.DataFrame:
    """Generates the Fact_Sales table using the scenario-driven ad performance data."""
    logging.info("--- Starting Step 2B: Generate Fact_Sales with Attribution ---")
    # ... (The logic from the previous generate_fact_sales function goes here, mostly unchanged)
    sales_base = dfs['sales_base']
    dim_product = dfs['dim_product'].set_index('Product_ID')
    dim_date = dfs['dim_date']
    dim_date['Full_Date'] = pd.to_datetime(dim_date['Full_Date'])
    
    daily_order_counts = sales_base.groupby('Date_ID')['Order_ID'].nunique().reset_index()
    daily_order_counts = daily_order_counts.rename(columns={'Order_ID': 'Base_Order_Count'})
    
    final_sales_rows = []
    
    for _, date_row in dim_date.iterrows():
        date_id, current_date, is_weekend = date_row['Date_ID'], date_row['Full_Date'], date_row['Is_Weekend']
        base_count_series = daily_order_counts[daily_order_counts['Date_ID'] == date_id]
        if base_count_series.empty: continue
        base_order_count = base_count_series['Base_Order_Count'].iloc[0]

        active_scenario = get_active_scenario(current_date, dfs['scenarios'])
        sales_multiplier = active_scenario.get('sales_multiplier', 1.0)
        
        weekend_spike = 1.0
        if is_weekend: weekend_spike = dfs['noise_rules']['sales_noise'].get('weekend_spike', 1.0)
        
        final_order_count = round(base_order_count * sales_multiplier * weekend_spike)
        if final_order_count == 0: continue
        
        day_orders_base = sales_base[sales_base['Date_ID'] == date_id].sample(final_order_count, replace=True)
        
        attribution_ratio = params['attribution']['single_touch_ratio']
        num_attributed_orders = round(final_order_count * attribution_ratio)
        
        daily_ad_perf = ad_perf_with_scenarios[ad_perf_with_scenarios['Date_ID'] == date_id]
        
        attributed_campaign_ids = [np.nan] * final_order_count
        
        if not daily_ad_perf.empty and daily_ad_perf['Clicks'].sum() > 0:
            campaign_ids = daily_ad_perf['Campaign_ID']
            weights = daily_ad_perf['Clicks'] / daily_ad_perf['Clicks'].sum()
            weights = weights.fillna(0)
            if weights.sum() > 0: weights /= weights.sum()
            else: weights = np.ones(len(campaign_ids)) / len(campaign_ids)
            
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

    final_sales_df = pd.concat(final_sales_rows, ignore_index=True)
    logging.info("Fact_Sales generated successfully.")
    
    final_columns = ['Date_ID', 'Order_ID', 'Customer_ID', 'Product_ID', 'Campaign_ID', 'Quantity', 'Revenue_AED', 'COGS_AED', 'Gross_Profit_AED']
    return final_sales_df[final_columns]


def synchronize_conversions(fact_sales_df: pd.DataFrame, fact_ad_perf_df: pd.DataFrame) -> pd.DataFrame:
    """Updates the Conversions column in Fact_AdPerformance."""
    logging.info("--- Starting Step 2C: Synchronize Conversions ---")
    updated_ad_perf = fact_ad_perf_df.copy()
    attributed_sales = fact_sales_df.dropna(subset=['Campaign_ID'])
    
    if attributed_sales.empty:
        updated_ad_perf['Conversions'] = 0
        return updated_ad_perf

    conversion_counts = attributed_sales.groupby(['Date_ID', 'Campaign_ID'])['Order_ID'].nunique().reset_index()
    conversion_counts = conversion_counts.rename(columns={'Order_ID': 'Conversions_new'})
    
    updated_ad_perf = updated_ad_perf.merge(conversion_counts, on=['Date_ID', 'Campaign_ID'], how='left')
    updated_ad_perf['Conversions'] = updated_ad_perf['Conversions_new'].fillna(0).astype(int)
    
    logging.info("Conversions synchronized successfully.")
    return updated_ad_perf.drop(columns=['Conversions_new'])


def generate_fact_overheads(dfs: dict) -> pd.DataFrame:
    """Generates the Fact_Overheads table."""
    logging.info("--- Starting Step 2D: Generate Fact_Overheads ---")
    overheads_base = dfs['overheads_base']
    dim_date = dfs['dim_date']
    month_to_date_id = dim_date.groupby('Month')['Date_ID'].min()
    
    all_overheads_rows = []
    for month_num in range(1, 13):
        for _, row in overheads_base.iterrows():
            all_overheads_rows.append({
                'Month_Date_ID': month_to_date_id[month_num],
                'Cost_Category': row['category'],
                'Amount_AED': row['monthly_cost_usd'] * 3.67
            })
    return pd.DataFrame(all_overheads_rows)


# --- 3. Main Orchestrator ---
def main():
    """Main pipeline orchestrator."""
    logging.info("====== Starting Full Fact Table Generation Pipeline (v2.0) ======")
    
    try:
        params = yaml.safe_load(open(os.path.join(BASE_PATH, 'configs', 'params.yaml'), 'r', encoding="utf-8"))
        dataframes = load_required_data(params)
    except Exception as e:
        logging.error(f"Pipeline failed during data loading. Error: {e}")
        return

    # STEP 2A: Apply scenarios to Ad Performance data first
    ad_perf_with_scenarios = apply_ad_perf_scenarios(dataframes)
    
    # STEP 2B: Generate Sales using the scenario-driven ad data
    fact_sales = generate_fact_sales(dataframes, ad_perf_with_scenarios, params)
    
    # STEP 2C: Synchronize the conversions back to the ad performance data
    fact_ad_performance_final = synchronize_conversions(fact_sales, ad_perf_with_scenarios)
    
    # STEP 2D: Generate Overheads
    fact_overheads = generate_fact_overheads(dataframes)
    
    # --- Save Final Outputs with Timestamps ---
    final_dir = os.path.join(BASE_PATH, params['output']['data_final_dir'])
    os.makedirs(final_dir, exist_ok=True)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    
    # Define final columns for ad performance table
    ad_perf_cols = ['Date_ID', 'Channel_ID', 'Campaign_ID', 'Spend_AED', 'Impressions', 'Clicks', 'Conversions']
    
    fact_sales.to_csv(os.path.join(final_dir, f'Fact_Sales_{timestamp}.csv'), index=False)
    fact_ad_performance_final[ad_perf_cols].to_csv(os.path.join(final_dir, f'Fact_AdPerformance_{timestamp}.csv'), index=False)
    fact_overheads.to_csv(os.path.join(final_dir, f'Fact_Overheads_{timestamp}.csv'), index=False)
    
    logging.info(f"Successfully saved all final Fact tables with timestamp {timestamp}.")
    logging.info("====== Pipeline Finished Successfully ======")

if __name__ == "__main__":
    np.random.seed(2025)
    main()