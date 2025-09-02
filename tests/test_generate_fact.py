# tests/test_generate_fact.py
import pytest
import pandas as pd
import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from archive.generate_fact import apply_scenario_and_noise

# Mock data
scenarios = [
    {
        "scenario_name": "Normal",
        "start_date": "2025-01-01",
        "end_date": "2025-02-28",
        "spend_multiplier_all": 1.0,
        "ctr_multiplier": 1.0
    },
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
    "spend_noise": {"amplitude_pct": 0.02},
    "impressions_noise": {"bounded_noise_min": -0.05, "bounded_noise_max": 0.05},
    "clicks_noise": {"bounded_noise_min": -0.05, "bounded_noise_max": 0.05}
}

def test_apply_scenario_normal():
    result = apply_scenario_and_noise(
        value=100,
        date=pd.to_datetime("2025-02-01"),
        channel_name="Google Search",
        campaign_name="Always-On Search",
        scenario_list=scenarios,
        noise_rules=noise_rules,
        metric="spend"
    )
    assert 98 <= result <= 102, f"Expected ~100 (Normal scenario), got {result}"

def test_apply_scenario_ramadan_boost_meta():
    result = apply_scenario_and_noise(
        value=100,
        date=pd.to_datetime("2025-04-01"),
        channel_name="Meta (Facebook & Instagram)",
        campaign_name="Ramadan Campaign",
        scenario_list=scenarios,
        noise_rules=noise_rules,
        metric="spend"
    )
    assert 294 <= result <= 306, f"Expected ~300 (Ramadan Boost, Meta), got {result}"

def test_apply_scenario_ramadan_boost_google_search():
    result = apply_scenario_and_noise(
        value=100,
        date=pd.to_datetime("2025-04-01"),
        channel_name="Google Search",
        campaign_name="Always-On Search",
        scenario_list=scenarios,
        noise_rules=noise_rules,
        metric="spend"
    )
    assert 196 <= result <= 204, f"Expected ~200 (Ramadan Boost, Google Search), got {result}"

def test_apply_scenario_ramadan_boost_ctr():
    result = apply_scenario_and_noise(
        value=0.015,
        date=pd.to_datetime("2025-04-01"),
        channel_name="Meta (Facebook & Instagram)",
        campaign_name="Ramadan Campaign",
        scenario_list=scenarios,
        noise_rules=noise_rules,
        metric="ctr"
    )
    assert 0.017 <= result <= 0.019, f"Expected ~0.018 (Ramadan Boost, CTR), got {result}"

def test_apply_scenario_white_friday():
    result = apply_scenario_and_noise(
        value=100,
        date=pd.to_datetime("2025-11-15"),
        channel_name="Meta (Facebook & Instagram)",
        campaign_name="White Friday Mega Sale",
        scenario_list=scenarios,
        noise_rules=noise_rules,
        metric="spend"
    )
    assert 490 <= result <= 510, f"Expected ~500 (White Friday Surge), got {result}"

def test_apply_scenario_always_on_white_friday():
    result = apply_scenario_and_noise(
        value=100,
        date=pd.to_datetime("2025-11-15"),
        channel_name="Meta (Facebook & Instagram)",
        campaign_name="Always-On Meta Retargeting",
        scenario_list=scenarios,
        noise_rules=noise_rules,
        metric="spend"
    )
    assert 98 <= result <= 102, f"Expected ~100 (Normal for Always-On in White Friday), got {result}"