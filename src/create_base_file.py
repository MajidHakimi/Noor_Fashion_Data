# src/create_base_file.py
import pandas as pd
import os

BASE_PATH = r"D:\Dropbox\CS\PBI Project\Noor_Fashion\Data_Pip_line"
FINAL_DATA_DIR = os.path.join(BASE_PATH, 'data', 'final')
BASE_DATA_DIR = os.path.join(BASE_PATH, 'data', 'base')
CONFIG_DATA_DIR = os.path.join(BASE_PATH, 'configs', 'data')

def create_base_ad_performance():
    """Generates a clean, unmultiplied base file for Fact_AdPerformance."""
    print("Loading dimension and config files...")
    dim_date = pd.read_csv(os.path.join(FINAL_DATA_DIR, 'dim_date.csv'))
    dim_campaign = pd.read_csv(os.path.join(FINAL_DATA_DIR, 'dim_campaign.csv'))
    campaigns_config = pd.read_csv(os.path.join(CONFIG_DATA_DIR, 'campaigns.csv'))

    dim_date['Full_Date'] = pd.to_datetime(dim_date['Full_Date'])
    dim_campaign['Launch_Date'] = pd.to_datetime(dim_campaign['Launch_Date'])
    dim_campaign['End_Date'] = pd.to_datetime(dim_campaign['End_Date'])

    rows = []
    print("Generating base data for each active campaign-day...")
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
            daily_budget_usd = campaign_config['budget_usd'].iloc[0] / campaign_days
            daily_spend_aed = daily_budget_usd * 3.67
            
            # Use base values directly from config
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
    output_path = os.path.join(BASE_DATA_DIR, 'fact_adperformance_base.csv')
    base_df.to_csv(output_path, index=False)
    print(f"Clean base file created successfully at: {output_path}")

if __name__ == "__main__":
    create_base_ad_performance()