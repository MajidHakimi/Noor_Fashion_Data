
# src/generate_dim.py
"""
Dimensional Tables Generator for Noor Fashion Project
Version: 2.7
Author: AI-assisted professional implementation
"""

import pandas as pd
import numpy as np
from faker import Faker
import logging
from typing import Dict
import os
import yaml
import json

# ===========================================================
# Load parameters from YAML
# ===========================================================
def load_params(yaml_path: str) -> Dict:
    """
    Load pipeline parameters from a YAML configuration file.
    """
    if not os.path.exists(yaml_path):
        raise FileNotFoundError(f"YAML config file not found: {yaml_path}")
    with open(yaml_path, "r", encoding="utf-8") as f:
        params = yaml.safe_load(f)
    return params

# ===========================================================
# Initialize Faker and Logging
# ===========================================================
fake = Faker()
Faker.seed(2025)  # Match seed from params.yaml
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("logs/pipeline.log", encoding="utf-8"),
        logging.StreamHandler()
    ]
)

# ===========================================================
# Dimension Generators
# ===========================================================
def generate_dim_date(params: Dict) -> pd.DataFrame:
    """
    Generate Dim_Date table for the full year 2025 with UAE-specific weekends.
    """
    logging.info("Generating Dim_Date table...")
    start_date = pd.to_datetime(params["run"]["date_start"])
    end_date = pd.to_datetime(params["run"]["date_end"])
    dates = pd.date_range(start=start_date, end=end_date, freq='D')

    df = pd.DataFrame({"Full_Date": dates})
    df["Date_ID"] = df["Full_Date"].dt.strftime('%Y%m%d').astype(int)
    df["Day"] = df["Full_Date"].dt.day
    df["Month"] = df["Full_Date"].dt.month
    df["Month_Name"] = df["Full_Date"].dt.strftime('%b')
    df["Month_Year"] = df["Full_Date"].dt.strftime('%Y-%m')
    df["Quarter"] = df["Full_Date"].dt.quarter.apply(lambda x: f"Q{x}")
    df["Year"] = df["Full_Date"].dt.year
    df["Week_Number"] = df["Full_Date"].dt.isocalendar().week
    df["Day_Name"] = df["Full_Date"].dt.strftime('%a')
    df["Is_Weekend"] = df["Day_Name"].isin(["Friday", "Saturday"]).astype(int)  # UAE weekends
    df["Is_Sale_Season"] = df["Full_Date"].apply(
        lambda x: 1 if (pd.to_datetime("2025-04-01") <= x <= pd.to_datetime("2025-04-30") or
                        pd.to_datetime("2025-11-01") <= x <= pd.to_datetime("2025-11-30")) else 0
    )  # Ramadan and White Friday
    return df[["Date_ID", "Full_Date", "Day", "Month", "Month_Name", "Month_Year",
               "Quarter", "Year", "Week_Number", "Day_Name", "Is_Weekend", "Is_Sale_Season"]]

def generate_dim_channel(params: Dict) -> pd.DataFrame:
    """
    Generate Dim_Channel table from channels.csv with new header format.
    """
    logging.info("Generating Dim_Channel table...")
    channels_path = params["data_paths"]["channels"]
    
    if not os.path.exists(channels_path):
        logging.error(f"Channels file not found at: {channels_path}")
        raise FileNotFoundError(f"Channels file not found: {channels_path}")
    
    df = pd.read_csv(channels_path)
    
    # Rename columns to match expected format
    column_mapping = {
        "channel_name": "Channel_Name",
        "platform_type": "Channel_Type",
        "active": "Is_Active"
    }
    df = df.rename(columns={k.lower(): v for k, v in column_mapping.items()})
    
    # Validate required columns
    required_cols = ["Channel_Name", "Channel_Type"]
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        logging.error(f"Missing required columns in channels.csv: {missing_cols}. Available columns: {df.columns.tolist()}")
        raise KeyError(f"Missing required columns: {missing_cols}")
    
    # Generate Channel_ID
    df["Channel_ID"] = range(1, len(df) + 1)
    
    # Calculate Is_Paid
    df["Is_Paid"] = df["Channel_Type"].apply(
        lambda x: 1 if x in ["Paid Social", "Search Ads", "Display Ads", "Video Ads", "Partnership"] else 0
    )
    
    # Map Medium and Platform_Group
    medium_mapping = {
        "Paid Social": "CPC",
        "Search Ads": "CPC",
        "Display Ads": "CPM",
        "Video Ads": "CPV",
        "Partnership": "CPA",
        "Owned Media": "email"
    }
    platform_group_mapping = {
        "Paid Social": lambda x: "Meta" if x["Channel_Name"] == "Meta (Facebook & Instagram)" else "ByteDance" if x["Channel_Name"] == "TikTok" else "Snapchat",
        "Search Ads": "Google",
        "Display Ads": "Google",
        "Video Ads": "Google",
        "Partnership": "Influencer",
        "Owned Media": "Owned"
    }
    df["Medium"] = df["Channel_Type"].map(medium_mapping).fillna("unknown")
    df["Platform_Group"] = df.apply(lambda x: platform_group_mapping.get(x["Channel_Type"], "unknown")(x) if callable(platform_group_mapping.get(x["Channel_Type"])) else platform_group_mapping.get(x["Channel_Type"], "unknown"), axis=1)
    
    # Ensure Is_Active is present
    if "Is_Active" not in df.columns:
        df["Is_Active"] = 1
    df["Is_Active"] = df["Is_Active"].astype(int)
    
    final_cols = ["Channel_ID", "Channel_Name", "Channel_Type", "Medium", "Is_Paid", "Platform_Group"]
    return df[final_cols]

def generate_dim_campaign(dim_channels_df: pd.DataFrame, params: Dict) -> pd.DataFrame:
    """
    Generate Dim_Campaign table from campaigns.csv, mapping to channels.
    """
    logging.info("Generating Dim_Campaign table...")
    campaigns_path = params["data_paths"]["campaigns"]
    
    if not os.path.exists(campaigns_path):
        logging.error(f"Campaigns file not found at: {campaigns_path}")
        raise FileNotFoundError(f"Campaigns file not found: {campaigns_path}")
    
    df = pd.read_csv(campaigns_path)
    
    # Rename columns
    column_mapping = {
        "name": "Campaign_Name",
        "start_date": "Launch_Date",
        "end_date": "End_Date"
    }
    df = df.rename(columns={k.lower(): v for k, v in column_mapping.items()})
    
    # Map to Channel_ID using Channel_Name
    channel_name_mapping = {
        "CH01": "Meta (Facebook & Instagram)",
        "CH02": "Google Search",
        "CH03": "Google Search",
        "CH04": "TikTok",
        "CH05": "Snapchat",
        "CH06": "Influencer Marketing"
    }
    df["Channel_Name"] = df["channel_id"].map(channel_name_mapping)
    df = df.merge(dim_channels_df[["Channel_ID", "Channel_Name"]], on="Channel_Name", how="left")
    
    # Validate Channel_ID mapping
    if df["Channel_ID"].isna().any():
        missing_channels = df[df["Channel_ID"].isna()]["channel_id"].unique()
        logging.warning(f"Some campaigns have unmapped channel_ids: {missing_channels}")
    
    # Generate Campaign_ID
    df["Campaign_ID"] = range(1, len(df) + 1)
    
    # Derive Campaign_Type, Objective, Funnel_Stage
    df["Campaign_Type"] = df["Campaign_Name"].apply(
        lambda x: "Seasonal" if any(k in x.lower() for k in ["ramadan", "eid", "white friday", "national day"]) else
                  "Clearance" if "clearance" in x.lower() else
                  "Always-On" if "always-on" in x.lower() else "Other"
    )
    df["Objective"] = df["Campaign_Name"].apply(
        lambda x: "Awareness" if "awareness" in x.lower() else
                  "Traffic" if "promo" in x.lower() else
                  "Sales" if any(k in x.lower() for k in ["sale", "collection"]) else
                  "Leads" if "collab" in x.lower() else "Engagement"
    )
    df["Funnel_Stage"] = df["Objective"].map({
        "Awareness": "TOF",
        "Traffic": "MOF",
        "Sales": "BOF",
        "Leads": "MOF",
        "Engagement": "TOF"
    })
    
    # Calculate Is_Active
    df["Launch_Date"] = pd.to_datetime(df["Launch_Date"])
    df["End_Date"] = pd.to_datetime(df["End_Date"])
    df["Is_Active"] = df.apply(
        lambda x: 1 if x["Launch_Date"] <= pd.to_datetime("2025-12-31") and
                      x["End_Date"] >= pd.to_datetime("2025-01-01") else 0, axis=1
    )
    
    required_cols = ["Campaign_ID", "Campaign_Name", "Campaign_Type", "Objective",
                     "Funnel_Stage", "Channel_ID", "Launch_Date", "End_Date", "Is_Active"]
    return df[required_cols]

def generate_dim_product(params: Dict) -> pd.DataFrame:
    """
    Generate Dim_Product table from products.csv and categories.json.
    """
    logging.info("Generating Dim_Product table...")
    np.random.seed(params["run"]["seed"])
    products_path = params["data_paths"]["products"]
    categories_path = params["data_paths"]["categories"]

    if not os.path.exists(products_path):
        logging.error(f"Products file not found at: {products_path}")
        raise FileNotFoundError(f"Products file not found: {products_path}")
    
    if not os.path.exists(categories_path):
        logging.error(f"Categories file not found at: {categories_path}")
        raise FileNotFoundError(f"Categories file not found: {categories_path}")
    
    products_df = pd.read_csv(products_path)
    with open(categories_path, "r") as f:
        categories = json.load(f)
    
    # Rename columns
    column_mapping = {
        "product_id": "Product_ID",
        "product_name": "Product_Name",
        "category": "Category",
        "subcategory": "Subcategory",
        "price_usd": "Unit_ListPrice_USD",
        "active": "Is_Active"
    }
    products_df = products_df.rename(columns={k.lower(): v for k, v in column_mapping.items()})
    
    # Convert USD to AED (fixed rate for UAE: 1 USD = 3.67 AED)
    products_df["Unit_ListPrice_AED"] = products_df["Unit_ListPrice_USD"] * 3.67
    products_df["Unit_COGS_AED"] = products_df["Unit_ListPrice_AED"] * (1 - products_df["avg_margin_pct"])
    
    # Add Collection, Season, Tax_Rate
    products_df["Collection"] = products_df["Category"].apply(
        lambda x: "Ramadan" if x == "Female Traditional" else
                  "Essentials" if x in ["Male Traditional", "Kids Wear"] else
                  "Luxury" if x in ["Female Fashion", "Male Accessories", "Female Accessories"] else "Sport"
    )
    products_df["Season"] = products_df["Collection"].apply(
        lambda x: "All" if x in ["Essentials", "Sport"] else
                  "SS" if x == "Luxury" else "Ramadan"
    )
    products_df["Tax_Rate"] = products_df["Unit_ListPrice_AED"].apply(
        lambda x: 5.0 if x > 100 else 0.0
    )
    
    # Validate categories
    valid_categories = [cat["category_name"] for cat in categories]
    valid_subcategories = {cat["category_name"]: cat["subcategories"] for cat in categories}
    for cat in products_df["Category"].unique():
        if cat not in valid_categories:
            logging.warning(f"Category {cat} in products.csv not found in categories.json")
        else:
            for subcat in products_df[products_df["Category"] == cat]["Subcategory"].unique():
                if subcat not in valid_subcategories[cat]:
                    logging.warning(f"Subcategory {subcat} for category {cat} not found in categories.json")
    
    required_cols = ["Product_ID", "Product_SKU", "Product_Name", "Category", "Subcategory",
                    "Collection", "Season", "Unit_ListPrice_AED", "Unit_COGS_AED", "Tax_Rate", "Is_Active"]
    
    # Generate Product_SKU if not present
    if "Product_SKU" not in products_df.columns:
        products_df["Product_SKU"] = products_df["Product_ID"].apply(lambda x: f"SKU-{x:04d}")
    
    missing_cols = [col for col in required_cols if col not in products_df.columns]
    if missing_cols:
        logging.error(f"Missing required columns in products.csv: {missing_cols}")
        raise KeyError(f"Missing required columns: {missing_cols}")
    
    return products_df[required_cols]

def generate_dim_customer(params: Dict) -> pd.DataFrame:
    """
    Generate Dim_Customer table using cities.csv and random data.
    """
    logging.info("Generating Dim_Customer table...")
    np.random.seed(params["run"]["seed"])
    n_customers = params["entities"]["num_customers"]
    cities_path = params["data_paths"]["cities"]
    start_date = pd.to_datetime(params["run"]["date_start"])
    end_date = pd.to_datetime(params["run"]["date_end"])
    segments = ["New", "Returning", "VIP"]
    genders = ["Male", "Female", "Other"]

    if not os.path.exists(cities_path):
        logging.error(f"Cities file not found at: {cities_path}")
        raise FileNotFoundError(f"Cities file not found: {cities_path}")
    
    cities_df = pd.read_csv(cities_path)
    cities = cities_df["city_name"].tolist()

    customers = []
    for i in range(n_customers):
        first_order = fake.date_between(start_date=start_date, end_date=end_date)
        customers.append({
            "Customer_ID": i + 1,
            "Shopify_Customer_Key": f"CUST-{i+1:05d}",
            "First_Order_Date": first_order,
            "Country": "UAE",
            "City": np.random.choice(cities),
            "Segment": np.random.choice(segments, p=[0.6, 0.3, 0.1]),
            "Gender": np.random.choice(genders),
            "Is_Active": 1
        })
    return pd.DataFrame(customers)

# ===========================================================
# Main Execution
# ===========================================================
def main():
    # Load YAML config
    yaml_path = os.path.join(os.path.dirname(__file__), "../configs/params.yaml")
    params = load_params(yaml_path)

    # Create output directory
    output_dir = os.path.join(params["output"]["data_final_dir"])
    os.makedirs(output_dir, exist_ok=True)

    # Run generators
    dim_date = generate_dim_date(params)
    dim_channel = generate_dim_channel(params)
    dim_campaign = generate_dim_campaign(dim_channel, params)
    dim_product = generate_dim_product(params)
    dim_customer = generate_dim_customer(params)

    # Save results
    dim_date.to_csv(os.path.join(output_dir, "dim_date.csv"), index=False)
    dim_channel.to_csv(os.path.join(output_dir, "dim_channel.csv"), index=False)
    dim_campaign.to_csv(os.path.join(output_dir, "dim_campaign.csv"), index=False)
    dim_product.to_csv(os.path.join(output_dir, "dim_product.csv"), index=False)
    dim_customer.to_csv(os.path.join(output_dir, "dim_customer.csv"), index=False)

    logging.info("All dimension tables generated and saved successfully.")

if __name__ == "__main__":
    main()
