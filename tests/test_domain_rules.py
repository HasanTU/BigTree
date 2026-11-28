"""Pure unit tests for domain business rules and statistical formulas.

100% offline, zero network I/O, zero external API dependencies.
"""

from __future__ import annotations

import pytest

from bigtree.domain.models import IntegratedDistrictRecord
from bigtree.domain.rules import (
    DataCompletenessRule,
    DefaultCuratedQualityPolicy,
    GreenSpaceIndicatorRule,
    RiverProximityRule,
    TemperaturePlausibilityRule,
)
from bigtree.domain.statistics import (
    compare_green_space_cohorts,
    compute_bivariate_correlation,
    compute_diurnal_temperature_range,
    compute_multivariate_confounder_ols,
)


def _make_record(
    district_name: str = "Bang Rak",
    avg_t: float = 31.0,
    max_t: float = 36.0,
    min_t: float = 26.0,
    green_area: float = 50000.0,
    parks_count: int = 4,
    reading_count: int = 720,
    river_dist: float = 1000.0,
) -> IntegratedDistrictRecord:
    return IntegratedDistrictRecord(
        district_name=district_name,
        avg_temperature=avg_t,
        max_temperature=max_t,
        min_temperature=min_t,
        std_temperature=2.5,
        p90_temperature=34.0,
        diurnal_temperature_range=max_t - min_t,
        green_area_sqm=green_area,
        parks_count=parks_count,
        reading_count=reading_count,
        distance_to_chao_phraya_m=river_dist,
    )


def test_temperature_plausibility_valid() -> None:
    rule = TemperaturePlausibilityRule()
    valid_rec = _make_record(avg_t=32.0, max_t=38.0, min_t=27.0)
    assert rule.evaluate(valid_rec) == []


def test_temperature_plausibility_extreme_hot() -> None:
    rule = TemperaturePlausibilityRule()
    hot_rec = _make_record(avg_t=52.0, max_t=55.0, min_t=48.0)
    violations = rule.evaluate(hot_rec)
    assert len(violations) >= 1
    assert any("outside plausible bounds" in v for v in violations)


def test_temperature_plausibility_inverted_min_max() -> None:
    rule = TemperaturePlausibilityRule()
    inverted_rec = _make_record(avg_t=30.0, max_t=25.0, min_t=35.0)
    violations = rule.evaluate(inverted_rec)
    assert any("cannot exceed max" in v for v in violations)


def test_green_space_indicator_negative_bounds() -> None:
    rule = GreenSpaceIndicatorRule()
    bad_rec = _make_record(green_area=-500.0, parks_count=-1)
    violations = rule.evaluate(bad_rec)
    assert len(violations) == 2
    assert "Green area" in violations[0]
    assert "Parks count" in violations[1]


def test_data_completeness_insufficient_samples() -> None:
    rule = DataCompletenessRule(min_readings=24)
    sparse_rec = _make_record(reading_count=5)
    violations = rule.evaluate(sparse_rec)
    assert len(violations) == 1
    assert "Insufficient observation count" in violations[0]


def test_composite_quality_policy_partition() -> None:
    policy = DefaultCuratedQualityPolicy()

    good_1 = _make_record(district_name="Phra Nakhon", avg_t=30.0)
    good_2 = _make_record(district_name="Dusit", avg_t=29.5)
    bad_hot = _make_record(district_name="Volcano_District", avg_t=60.0, max_t=65.0)
    bad_empty = _make_record(district_name="", avg_t=30.0)

    curated, rejected = policy.partition([good_1, good_2, bad_hot, bad_empty])

    assert len(curated) == 2
    assert len(rejected) == 2
    assert [r.district_name for r in curated] == ["Phra Nakhon", "Dusit"]
    assert any("outside plausible bounds" in r.rejection_reasons[0] for r in rejected if r.district_name == "Volcano_District")
    assert any("missing or blank" in r.rejection_reasons[0] for r in rejected if r.district_name == "")


def test_compute_diurnal_temperature_range() -> None:
    dtr = compute_diurnal_temperature_range(max_temp=37.5, min_temp=25.0)
    assert dtr == 12.5


def test_compare_green_space_cohorts() -> None:
    records = [
        _make_record("D1_Low", avg_t=34.0, green_area=10000.0),
        _make_record("D2_Low", avg_t=33.5, green_area=15000.0),
        _make_record("D3_Mid", avg_t=32.0, green_area=50000.0),
        _make_record("D4_Mid", avg_t=31.5, green_area=60000.0),
        _make_record("D5_High", avg_t=29.0, green_area=200000.0),
        _make_record("D6_High", avg_t=28.5, green_area=250000.0),
    ]

    result = compare_green_space_cohorts(records, tertile_split=True)
    assert result.high_green_count == 2
    assert result.low_green_count == 2
    assert result.low_green_mean_temp > result.high_green_mean_temp
    assert result.temperature_difference > 0  # Green areas are cooler
    assert result.mann_whitney_u is not None


def test_compute_bivariate_correlation() -> None:
    # Synthetic negative correlation (more green space -> cooler temperature)
    greens = [10000.0, 20000.0, 30000.0, 40000.0, 50000.0, 60000.0]
    temps = [35.0, 34.1, 33.0, 32.2, 31.0, 29.8]

    result = compute_bivariate_correlation(greens, temps)
    assert result.pearson_r < -0.9  # Strong negative correlation
    assert result.spearman_rho < -0.9
    assert result.r_squared > 0.8
    assert result.regression_slope < 0.0  # Negative slope
    assert "ACADEMIC LIMITATION" in result.academic_disclaimer

# =====================================================================
# Task: Multivariate Confounder & River Proximity Domain Tests
# =====================================================================

def test_river_proximity_rule_valid() -> None:
    """Verify that plausible river distances pass quality evaluation."""
    rule = RiverProximityRule(max_allowable_distance_m=60000.0)
    valid_rec = _make_record(district_name="Bang Rak", river_dist=450.0)
    assert rule.evaluate(valid_rec) == []


def test_river_proximity_rule_negative_distance() -> None:
    """Verify negative river distances trigger quality violation."""
    rule = RiverProximityRule()
    neg_rec = _make_record(district_name="Faulty_District", river_dist=-150.0)
    violations = rule.evaluate(neg_rec)
    assert len(violations) == 1
    assert "cannot be negative" in violations[0]


def test_river_proximity_rule_exceeds_maximum_bound() -> None:
    """Verify distances exceeding Bangkok metropolitan bounds (>60km) trigger violation."""
    rule = RiverProximityRule(max_allowable_distance_m=60000.0)
    far_rec = _make_record(district_name="Distant_District", river_dist=75000.0)
    violations = rule.evaluate(far_rec)
    assert len(violations) == 1
    assert "exceeds plausible Bangkok limit" in violations[0]


def test_compute_multivariate_confounder_ols_synthetic() -> None:
    """Verify Multivariate OLS cleanly isolates vegetative cooling effect from river proximity."""
    # สร้างข้อมูลจำลองทางคณิตศาสตร์ที่ทราบค่าสัมประสิทธิ์แน่นอน:
    # Model: Temp = 35.0 - (0.0001 * GreenSpace) + (0.0002 * RiverDistance)
    greens = [10000.0, 50000.0, 10000.0, 50000.0, 25000.0, 40000.0]
    rivers = [500.0, 500.0, 10000.0, 10000.0, 5000.0, 2000.0]
    temps = [
        35.0 - (0.0001 * g) + (0.0002 * r)
        for g, r in zip(greens, rivers)
    ]

    result = compute_multivariate_confounder_ols(greens, rivers, temps)

    # 1. Model Fit
    assert result.r_squared > 0.99
    assert abs(result.intercept - 35.0) < 1e-4

    # 2. Coefficient Estimates & Directionality
    # Green space beta must be negative (cooling effect)
    assert abs(result.beta_green_space - (-0.0001)) < 1e-6
    assert result.p_value_green_space < 0.05

    # River distance beta must be positive (farther from river breeze is warmer)
    assert abs(result.beta_river_distance - 0.0002) < 1e-6
    assert result.p_value_river_distance < 0.05

    # 3. Cooling Effect Metric (per 100,000 sqm)
    assert abs(result.cooling_per_100k_sqm_controlled - (-10.0)) < 1e-3
    assert "Multivariate OLS" in result.confounder_interpretation


def test_compute_multivariate_confounder_ols_insufficient_data() -> None:
    """Verify exception raised when fewer than 4 observations are provided."""
    with pytest.raises(ValueError, match="At least 4 observations with matched lengths required"):
        compute_multivariate_confounder_ols(
            green_spaces=[10000.0, 20000.0],
            river_distances=[500.0, 800.0],
            temperatures=[32.0, 31.0],
        )
