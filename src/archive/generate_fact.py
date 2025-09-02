# src/generate_fact.py (Version 4.3 - Final Logic Fix)
import pandas as pd
import numpy as np
import logging
import json
import os
import yaml
from datetime import datetime

# --- Basic Setup ---
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/pipeline.log", encoding="utf-8", mode='w'),
        logging.StreamHandler()
    ]
)
BASE_PATH = os.path.dirname(os.path.dirname(__file__)) 

def apply_scenario_multipliers(base_row, date, dim_campaign, dim_channel, scenarios):
    """Applies the correct scenario multipliers to a base data row."""
    campaign_name = dim_campaign.loc[base_row['Campaign_ID']]['Campaign_Name']
    channel_name = dim_channel.loc[base_row['Channel_ID']]['Channel_Name']

    active_scenario = None
    for s in scenarios:
        if s['scenario_name'].lower() != 'normal' and pd.to_datetime(s['start_date']) <= date <= pd.to_datetime(s['end_date']):
            active_scenario = s
            break 
    
    if not active_scenario:
        active_scenario = next((s for s in scenarios if s['scenario_name'].lower() == 'normal'), None)

    if not active_scenario:
        logging.warning(f"No active or Normal scenario found for date {date}. Using default multipliers.")
        return base_row

    new_row = base_row.copy()
    
    if "always-on meta retargeting" in campaign_name.lower():
        spend_multiplier = 1.0
    else:
        # --- LOGIC FIX START ---
        # A much simpler and more robust way to create the lookup key
        channel_key_simple = channel_name.split(' ')[0].lower() # Takes the first word, e.g., "Meta" or "Google"
        specific_spend_key = f"spend_multiplier_{channel_key_simple}"
        # --- LOGIC FIX END ---
        
        if specific_spend_key in active_scenario:
            spend_multiplier = active_scenario[specific_spend_key]
        else:
            spend_multiplier = active_scenario.get('spend_multiplier_all', 1.0)
    
    new_row['Spend_AED'] *= spend_multiplier

    ctr_multiplier = active_scenario.get('ctr_multiplier', 1.0)
    new_ctr = base_row['CTR_Base'] * ctr_multiplier
    new_row['Clicks'] = round(new_row['Impressions'] * new_ctr)

    if spend_multiplier != 1.0 or ctr_multiplier != 1.0:
        logging.info(f"Date: {date.date()}, Campaign: {campaign_name}, Channel: {channel_name}, Scenario: '{active_scenario['scenario_name']}', "
                     f"Spend Multiplier: {spend_multiplier:.2f}, CTR Multiplier: {ctr_multiplier:.2f}")

    return new_row

def generate_fact_adperformance():
    """Main function to generate the final Fact_AdPerformance table."""
    logging.info("--- Starting Fact_AdPerformance Generation (v4.3) ---")

    # --- 1. Load Configs and Base/Dim Data ---
    params_path = os.path.join(BASE_PATH, 'configs', 'params.yaml')
    try:
        with open(params_path, 'r', encoding="utf-8") as f:
            params = yaml.safe_load(f)
    except Exception as e:
        logging.error(f"FATAL: Could not load or parse params.yaml: {e}")
        return

    # Assuming scenarios.json is correctly referenced in params.yaml
    scenarios_path = os.path.join(BASE_PATH, 'configs', 'data', 'scenarios.json') 
    try:
        with open(scenarios_path, 'r', encoding="utf-8") as f:
            scenarios = json.load(f)
    except Exception as e:
        logging.error(f"FATAL: Could not load or parse scenarios.json: {e}")
        return

    base_file_path = os.path.join(BASE_PATH, 'data', 'base', 'fact_adperformance_base.csv')
    try:
        base_df = pd.read_csv(base_file_path)
    except FileNotFoundError:
        logging.error(f"FATAL: Base file not found at {base_file_path}. Please run 'create_base_file.py' first.")
        return

    final_data_dir = os.path.join(BASE_PATH, 'data', 'final')
    dim_date = pd.read_csv(os.path.join(final_data_dir, 'dim_date.csv'))
    dim_campaign = pd.read_csv(os.path.join(final_data_dir, 'dim_campaign.csv')).set_index('Campaign_ID')
    dim_channel = pd.read_csv(os.path.join(final_data_dir, 'dim_channel.csv')).set_index('Channel_ID')
    campaigns_config = pd.read_csv(os.path.join(BASE_PATH, 'configs', 'data', 'campaigns.csv')).set_index('name')

    logging.info("All input files loaded successfully.")

    # --- 2. Prepare Data for Processing ---
    merged_df = base_df.merge(dim_date[['Date_ID', 'Full_Date']], on='Date_ID')
    merged_df['Full_Date'] = pd.to_datetime(merged_df['Full_Date'])
    
    campaign_ctr_map = campaigns_config['ctr_base']
    merged_df['Campaign_Name'] = merged_df['Campaign_ID'].map(dim_campaign['Campaign_Name'])
    merged_df['CTR_Base'] = merged_df['Campaign_Name'].map(campaign_ctr_map)
    
    # --- 3. Apply Scenarios to the entire DataFrame ---
    logging.info("Applying scenarios to the base data...")
    final_df = merged_df.apply(
        lambda row: apply_scenario_multipliers(row, row['Full_Date'], dim_campaign, dim_channel, scenarios),
        axis=1
    )
    logging.info("Scenarios applied successfully.")

    # --- 4. Final Cleanup and Save ---
    output_columns = ['Date_ID', 'Channel_ID', 'Campaign_ID', 'Spend_AED', 'Impressions', 'Clicks', 'Conversions']
    for col in output_columns:
        if col not in final_df.columns:
            final_df[col] = 0 
            
    final_df = final_df[output_columns]

    output_path = os.path.join(final_data_dir, 'fact_adperformance_temp.csv')
    os.makedirs(final_data_dir, exist_ok=True)
    final_df.to_csv(output_path, index=False)
    logging.info(f"--- Final Fact_AdPerformance table saved to {output_path} ---")

if __name__ == "__main__":
    generate_fact_adperformance()