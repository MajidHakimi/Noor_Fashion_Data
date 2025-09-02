# tests/test_manual.py (Version 2.3)
import sys
import os
import pandas as pd
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from archive.generate_fact import apply_scenario_and_noise

scenarios = [
    {
        "scenario_name": "Ramadan Boost",
        "start_date": "2025-03-01",
        "end_date": "2025-04-05",
        "spend_multiplier_meta": 3.0,
        "spend_multiplier_google_search": 2.0,
        "ctr_multiplier": 1.2
    },
    {
        "scenario_name": "White Friday Surge",
        "start_date": "2025-11-15",
        "end_date": "2025-11-30",
        "spend_multiplier_all": 5.0,
        "ctr_multiplier": 1.5
    }
]
noise_rules = {
    "spend_noise": {"amplitude_pct": 0.0},  # Noise disabled for testing
    "ctr_noise": {"bounded_noise_min": 0.0, "bounded_noise_max": 0.0}
}

# Test Meta spend (Ramadan)
result = apply_scenario_and_noise(
    value=100,
    date=pd.to_datetime("2025-04-01"),
    channel_name="Meta (Facebook & Instagram)",
    campaign_name="Ramadan Campaign",
    scenario_list=scenarios,
    noise_rules=noise_rules,
    metric="spend"
)
print(f"Meta Spend (Ramadan): {result}")

# Test Google Search spend (Ramadan)
result = apply_scenario_and_noise(
    value=100,
    date=pd.to_datetime("2025-04-01"),
    channel_name="Google Search",
    campaign_name="Always-On Search",
    scenario_list=scenarios,
    noise_rules=noise_rules,
    metric="spend"
)
print(f"Google Search Spend (Ramadan): {result}")

# Test CTR (Ramadan)
result = apply_scenario_and_noise(
    value=0.015,
    date=pd.to_datetime("2025-04-01"),
    channel_name="Meta (Facebook & Instagram)",
    campaign_name="Ramadan Campaign",
    scenario_list=scenarios,
    noise_rules=noise_rules,
    metric="ctr"
)
print(f"CTR (Ramadan): {result}")

# Test Always-On in White Friday
result = apply_scenario_and_noise(
    value=100,
    date=pd.to_datetime("2025-11-15"),
    channel_name="Meta (Facebook & Instagram)",
    campaign_name="Always-On Meta Retargeting",
    scenario_list=scenarios,
    noise_rules=noise_rules,
    metric="spend"
)
print(f"Always-On Spend (White Friday): {result}")