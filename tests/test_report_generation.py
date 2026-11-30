"""Tests for rendering research metrics as a report."""

from __future__ import annotations

from typing import Any

from bigtree.entrypoints.render_research_report import render_report


def test_report_uses_coefficient_sign_and_lists_local_charts() -> None:
    metrics: dict[str, Any] = {
        "analyzed_at_utc": "2026-11-30T08:51:33+00:00",
        "curated_records_analyzed": 50,
        "q1_temporal_analysis": {
            "bangkok_overall_mean_temp_celsius": 30.8,
            "bangkok_overall_max_temp_celsius": 39.3,
            "bangkok_overall_min_temp_celsius": 24.0,
            "mean_diurnal_temperature_range_celsius": 12.5,
            "district_temperature_std_dev": 0.13,
        },
        "q2_group_comparison": {
            "high_green_districts_count": 17,
            "low_green_districts_count": 17,
            "high_green_mean_temp_celsius": 30.81,
            "low_green_mean_temp_celsius": 30.78,
            "is_statistically_significant": False,
            "mann_whitney_u": 134.5,
            "p_value": 0.7305,
        },
        "q3_correlation_analysis": {
            "pearson_r": 0.0713,
            "pearson_p_value": 0.6215,
            "spearman_rho": 0.0253,
            "spearman_p_value": 0.8609,
            "r_squared": 0.0051,
            "regression_slope": 6.189675870346925e-09,
        },
        "multivariate_confounder_analysis": {
            "r_squared": 0.0422,
            "r_squared_adj": 0.0015,
            "f_p_value": 0.3088,
            "beta_green_space": 6.294706456072301e-09,
            "p_value_green_space": 0.6117,
            "beta_river_distance": 3.229064816893788e-06,
            "p_value_river_distance": 0.177,
            "cooling_effect_per_100k_sqm_controlled_celsius": 0.0006,
        },
    }

    report = render_report(metrics, ["reports/visualizations/run/q1.png"])

    assert "สูงกว่า 0.03°C" in report
    assert "อุณหภูมิสูงขึ้นเล็กน้อย" in report
    assert "ยังไม่พบความสัมพันธ์อย่างมีนัยสำคัญ" in report
    assert "`reports/visualizations/run/q1.png`" in report
