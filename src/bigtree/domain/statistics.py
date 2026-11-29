"""Pure mathematical and statistical functions for academic hypothesis testing."""

from __future__ import annotations

import math
from typing import Sequence

import numpy as np

from bigtree.domain.models import (
    IntegratedDistrictRecord,
    MultivariateRegressionResult,
    Q2GroupComparisonResult,
    Q3CorrelationResult,
)


def _normal_two_sided_p_value(z_score: float) -> float:
    """Normal-approximation two-sided p-value without SciPy."""
    return float(math.erfc(abs(float(z_score)) / math.sqrt(2.0)))


def _average_ranks(values: np.ndarray) -> np.ndarray:
    """Return one-based average ranks, including ties."""
    order = np.argsort(values, kind="mergesort")
    ranks = np.empty(len(values), dtype=float)
    start = 0
    while start < len(values):
        end = start + 1
        while end < len(values) and values[order[end]] == values[order[start]]:
            end += 1
        ranks[order[start:end]] = (start + 1 + end) / 2.0
        start = end
    return ranks


def compute_diurnal_temperature_range(max_temp: float, min_temp: float) -> float:
    """Calculate Diurnal Temperature Range (DTR) = Daily Max - Daily Min."""
    return round(max_temp - min_temp, 2)


def compute_bivariate_correlation(
    green_spaces: Sequence[float],
    temperatures: Sequence[float],
) -> Q3CorrelationResult:
    """Compute Pearson and Spearman correlation, plus OLS regression metrics."""
    if len(green_spaces) < 3 or len(temperatures) < 3:
        raise ValueError("At least 3 data points required for correlation analysis.")

    x = np.array(green_spaces, dtype=float)
    y = np.array(temperatures, dtype=float)

    # 1. Pearson Linear Correlation
    pearson_r = float(np.corrcoef(x, y)[0, 1])
    pearson_p = _normal_two_sided_p_value(pearson_r * math.sqrt(max(len(x) - 2, 1)))

    # 2. Spearman Monotonic Rank Correlation
    spearman_rho = float(np.corrcoef(_average_ranks(x), _average_ranks(y))[0, 1])
    spearman_p = _normal_two_sided_p_value(spearman_rho * math.sqrt(max(len(x) - 2, 1)))

    # 3. OLS Linear Regression (y = beta1 * x + beta0)
    slope, intercept = np.polyfit(x, y, 1)
    r_squared = float(pearson_r**2)

    # Cooling effect per 100,000 sqm of green area
    cooling_per_100k = float(slope * 100_000.0)

    disclaimer = (
        "ACADEMIC LIMITATION: Correlation does not establish direct causation. "
        "Urban surface temperature is modulated by unobserved covariates including "
        "building height/density, Chao Phraya river breezes, vehicular emissions, "
        "and temporal divergence between green space surveying and meteorological archives."
    )

    return Q3CorrelationResult(
        pearson_r=round(float(pearson_r), 4),
        pearson_p_value=round(float(pearson_p), 4),
        spearman_rho=round(float(spearman_rho), 4),
        spearman_p_value=round(float(spearman_p), 4),
        r_squared=round(r_squared, 4),
        regression_slope=float(slope),
        regression_intercept=round(float(intercept), 4),
        cooling_per_100k_sqm=round(cooling_per_100k, 4),
        academic_disclaimer=disclaimer,
    )


def compare_green_space_cohorts(
    records: Sequence[IntegratedDistrictRecord],
    tertile_split: bool = True,
) -> Q2GroupComparisonResult:
    """Compare temperatures between High and Low Green Space cohorts using parametric and non-parametric tests."""
    if len(records) < 4:
        raise ValueError("At least 4 records required for cohort comparison.")

    sorted_records = sorted(records, key=lambda r: r.green_area_sqm)
    n = len(sorted_records)

    if tertile_split and n >= 6:
        # Compare top 33% against bottom 33% for maximum contrast
        cutoff = math.ceil(n / 3)
        low_cohort = sorted_records[:cutoff]
        high_cohort = sorted_records[-cutoff:]
    else:
        # Standard median split
        mid = n // 2
        low_cohort = sorted_records[:mid]
        high_cohort = sorted_records[mid:]

    low_temps = [r.avg_temperature for r in low_cohort]
    high_temps = [r.avg_temperature for r in high_cohort]

    low_mean = float(np.mean(low_temps))
    high_mean = float(np.mean(high_temps))
    temp_diff = round(low_mean - high_mean, 2)  # Positive means green areas are cooler

    # Two-sample Independent t-test
    low_var = float(np.var(low_temps, ddof=1)) if len(low_temps) > 1 else 0.0
    high_var = float(np.var(high_temps, ddof=1)) if len(high_temps) > 1 else 0.0
    standard_error = math.sqrt(low_var / len(low_temps) + high_var / len(high_temps))
    t_stat = (low_mean - high_mean) / standard_error if standard_error else 0.0
    p_val_t = _normal_two_sided_p_value(t_stat)

    # Non-parametric Mann-Whitney U test (handles non-normal distribution)
    combined = np.asarray(low_temps + high_temps, dtype=float)
    low_rank_sum = float(np.sum(_average_ranks(combined)[: len(low_temps)]))
    u_stat = low_rank_sum - (len(low_temps) * (len(low_temps) + 1) / 2.0)
    mean_u = len(low_temps) * len(high_temps) / 2.0
    sd_u = math.sqrt(len(low_temps) * len(high_temps) * (len(low_temps) + len(high_temps) + 1) / 12.0)
    p_val_u = _normal_two_sided_p_value((u_stat - mean_u) / sd_u) if sd_u else 1.0

    # Primary hypothesis significance evaluated at alpha = 0.05
    is_significant = bool(p_val_u < 0.05)

    summary = (
        f"Low Green Space ({len(low_cohort)} districts) mean: {low_mean:.2f}°C. "
        f"High Green Space ({len(high_cohort)} districts) mean: {high_mean:.2f}°C. "
        f"Observed difference: {temp_diff:+.2f}°C. "
        f"Mann-Whitney U={u_stat:.1f} (p={p_val_u:.4f}). "
        f"Statistically significant at alpha=0.05: {is_significant}."
    )

    return Q2GroupComparisonResult(
        high_green_count=len(high_cohort),
        low_green_count=len(low_cohort),
        high_green_mean_temp=round(high_mean, 2),
        low_green_mean_temp=round(low_mean, 2),
        temperature_difference=temp_diff,
        t_statistic=round(float(t_stat), 4) if not np.isnan(t_stat) else None,
        p_value=round(float(p_val_u), 4),
        mann_whitney_u=round(float(u_stat), 2),
        is_statistically_significant=is_significant,
        summary_text=summary,
    )

def compute_multivariate_confounder_ols(
    green_spaces: Sequence[float],
    river_distances: Sequence[float],
    temperatures: Sequence[float],
) -> MultivariateRegressionResult:
    """Perform Multivariate Ordinary Least Squares (OLS) Regression.

    Model: Temperature ~ beta_0 + beta_1 * GreenSpace + beta_2 * RiverDistance

    Isolates the vegetative cooling effect from Chao Phraya river breezes.
    """
    n = len(temperatures)
    if n < 4 or len(green_spaces) != n or len(river_distances) != n:
        raise ValueError("At least 4 observations with matched lengths required for multivariate OLS.")

    y = np.array(temperatures, dtype=float)
    x1 = np.array(green_spaces, dtype=float)
    x2 = np.array(river_distances, dtype=float)

    # Design matrix X: [1, GreenSpace, RiverDistance]
    X = np.column_stack([np.ones(n), x1, x2])
    k = X.shape[1] - 1  # Number of predictors (k = 2)
    df_resid = n - k - 1  # Degrees of freedom for residuals

    # OLS closed-form solution: beta = (X^T X)^(-1) X^T y
    xtx = X.T @ X
    try:
        inv_xtx = np.linalg.inv(xtx)
    except np.linalg.LinAlgError as err:
        raise ValueError("Multicollinearity issue: Matrix is singular.") from err

    betas = inv_xtx @ X.T @ y
    intercept, beta_green, beta_river = betas[0], betas[1], betas[2]

    # Fitted values and residuals
    y_pred = X @ betas
    residuals = y - y_pred
    sse = float(np.sum(residuals**2))  # Sum of Squared Errors
    sst = float(np.sum((y - np.mean(y))**2))  # Total Sum of Squares

    r_squared = 1.0 - (sse / sst) if sst > 0 else 0.0
    # Adjusted R-squared
    r_squared_adj = 1.0 - ((1.0 - r_squared) * (n - 1) / df_resid) if df_resid > 0 else r_squared

    # Residual variance and standard errors of coefficients
    mse = sse / df_resid if df_resid > 0 else 0.0
    se_betas = np.sqrt(np.diagonal(inv_xtx) * mse)

    # t-statistics and two-tailed p-values for predictors
    t_stats = betas / se_betas
    p_values = [_normal_two_sided_p_value(t) for t in t_stats]

    p_val_green = float(p_values[1])
    p_val_river = float(p_values[2])

    # Overall F-statistic
    ssr = sst - sse
    f_stat = (ssr / k) / mse if mse > 0 else 0.0
    f_p_val = _normal_two_sided_p_value(math.sqrt(f_stat)) if mse > 0 else 1.0

    # Cooling effect per 100,000 sqm controlled for river proximity
    cooling_controlled = float(beta_green * 100_000.0)

    # Academic Interpretation
    interpretation = (
        f"Multivariate OLS (N={n}): Controlled for river proximity, "
        f"green space coefficient beta_1 = {beta_green:.6e} (p={p_val_green:.4f}). "
        f"River distance coefficient beta_2 = {beta_river:.6e} (p={p_val_river:.4f}). "
        f"Model R² = {r_squared:.4f} (Adj R² = {r_squared_adj:.4f}, F={f_stat:.2f}, p={f_p_val:.4f}). "
        f"Net vegetative cooling per 100,000 sqm is {cooling_controlled:+.4f}°C."
    )

    return MultivariateRegressionResult(
        r_squared=round(r_squared, 4),
        r_squared_adj=round(r_squared_adj, 4),
        f_statistic=round(f_stat, 4),
        f_p_value=round(f_p_val, 4),
        intercept=round(float(intercept), 4),
        beta_green_space=float(beta_green),
        p_value_green_space=round(p_val_green, 4),
        beta_river_distance=float(beta_river),
        p_value_river_distance=round(p_val_river, 4),
        cooling_per_100k_sqm_controlled=round(cooling_controlled, 4),
        confounder_interpretation=interpretation,
    )
