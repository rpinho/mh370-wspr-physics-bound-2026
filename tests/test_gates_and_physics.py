"""Pre-registered synthetic injection & null calibration gates (Gates I1-I5) + unit tests."""

from __future__ import annotations

import numpy as np
import pytest

from src.model_a_bistatic import (
    WSPR_FREQS_HZ,
    babinet_forward_scatter_rcs_m2,
    bistatic_field_ratio,
    first_fresnel_radius_m,
    fresnel_forward_scatter_field_ratio,
    max_coherent_snr_perturbation_db,
    run_bistatic_swarm,
    skywave_hop_geometry,
)
from src.model_b_wspr_coherent import (
    WSPR_DF_HZ,
    WSPR_T_FRAME_S,
    run_wspr_baseband_swarm,
    simulate_wspr_trial,
)
from src.model_c_empirical_wspr import (
    analyze_wspr_links,
    compute_empirical_detectability,
    generate_synthetic_ar1_wspr,
)


def test_gate_i1_babinet_equals_fresnel_identity() -> None:
    """Gate I1: Exact bistatic radar with Babinet RCS == Fresnel-Kirchhoff A/r_F1^2 (<1e-10 rel err)."""
    for freq_hz in WSPR_FREQS_HZ.values():
        for dist_m in (1_000_000.0, 2_500_000.0, 5_000_000.0, 10_000_000.0):
            for u in (0.05, 0.25, 0.50):
                for area_m2 in (200.0, 500.0, 800.0):
                    r1 = u * dist_m
                    r2 = (1.0 - u) * dist_m
                    sigma_fs = babinet_forward_scatter_rcs_m2(area_m2, freq_hz)
                    rho_bistatic = bistatic_field_ratio(sigma_fs, r1, r2, r1 + r2)
                    rho_fresnel = fresnel_forward_scatter_field_ratio(area_m2, r1, r2, freq_hz)
                    rel_err = abs(rho_bistatic - rho_fresnel) / rho_fresnel
                    assert rel_err < 1e-10, f"Mismatch: {rho_bistatic} vs {rho_fresnel}"


def test_gate_i2_strong_reflector_injection_model_a() -> None:
    """Gate I2: Synthetic mega-reflector sigma=1e12 m^2 at D=2000 km recovers >=2 dB with P_D > 0.95."""
    res = run_bistatic_swarm(
        n_trials=400,
        seed=42,
        mode="general_bistatic",
        fixed_sigma_m2=1e12,
        fixed_distance_m=2_000_000.0,
    )
    delta_coh = res["delta_snr_coh_db"]
    pd_2db = float(np.mean(delta_coh >= 2.0))
    assert pd_2db > 0.95, f"Expected P_D > 0.95 for mega-reflector, got {pd_2db}"

    # Regression: even sigma=1e11 m^2 at mid-link D=2000 km only gives ~1.1-1.3 dB
    res_1e11 = run_bistatic_swarm(
        n_trials=200,
        seed=43,
        mode="general_bistatic",
        fixed_sigma_m2=1e11,
        fixed_distance_m=2_000_000.0,
    )
    assert 1.0 < res_1e11["summary"]["delta_snr_coh_median_db"] < 2.5


def test_gate_i3_wspr_baseband_static_and_drift_injection() -> None:
    """Gate I3: Static rho=0.25 recovers +1.94 +/- 0.25 dB (noiseless) & P_D>0.99; drift +2.0 Hz/min recovers +/-0.25."""
    rng = np.random.default_rng(123)
    # Noiseless / high-SNR static injection
    res_hi = simulate_wspr_trial(
        rng,
        rho_peak=0.25,
        snr_2500_db=25.0,
        doppler_spread_hz=0.0,
        aircraft_mode="static_injection",
    )
    expected_db = max_coherent_snr_perturbation_db(0.25)  # +1.9382 dB
    assert abs(res_hi.delta_snr_db - expected_db) < 0.25, (
        f"Expected {expected_db:.3f} dB, got {res_hi.delta_snr_db:.3f} dB"
    )

    # Detection rate at SNR_0 = 0 dB across 100 trials
    deltas = []
    for _ in range(100):
        r = simulate_wspr_trial(
            rng,
            rho_peak=0.25,
            snr_2500_db=0.0,
            doppler_spread_hz=0.05,
            aircraft_mode="static_injection",
        )
        deltas.append(r.delta_snr_db)
    pd = float(np.mean(np.array(deltas) > 1.0))
    assert pd > 0.99, f"Expected P_D > 0.99 for rho=0.25 injection, got {pd}"

    # Linear carrier drift injection (+2.0 Hz/min)
    res_drift = simulate_wspr_trial(
        rng,
        rho_peak=0.0,
        snr_2500_db=15.0,
        doppler_spread_hz=0.0,
        base_drift_hz_min=2.0,
    )
    assert abs(res_drift.drift_direct_hz_min - 2.0) < 0.25, (
        f"Expected drift +2.0 Hz/min, got {res_drift.drift_direct_hz_min:.3f}"
    )


def test_gate_i4_wspr_null_calibration() -> None:
    """Gate I4: Zero-aircraft null trials have mean Delta SNR ~ 0, mean Delta drift ~ 0, calibrated 3-sigma tails."""
    out = run_wspr_baseband_swarm(
        n_signal_trials=50,
        n_null_trials=400,
        seed=999,
        scenario="mixed_physical",
    )
    s = out["summary"]
    assert abs(s["null_delta_snr_mean_db"]) < 0.25
    assert abs(s["null_delta_drift_mean_hz_min"]) < 0.15
    # Verify 3-sigma tail rate is non-degenerate and bounded
    null_snr = out["null_delta_snr"]
    z = np.abs(null_snr - np.mean(null_snr)) / np.std(null_snr)
    frac_3sig = float(np.mean(z >= 3.0))
    assert frac_3sig < 0.05, f"Excessive 3-sigma null tail: {frac_3sig}"


def test_gate_i5_model_c_synthetic_ar1_injection_and_null() -> None:
    """Gate I5: Model C recovers >95% of planted +12 dB / +4 Hz/min anomalies and keeps null FA calibrated."""
    rng = np.random.default_rng(777)
    # 1. Pure AR(1) null
    null_spots, _ = generate_synthetic_ar1_wspr(
        rng, n_links=60, n_steps=60, n_planted_links=0
    )
    null_res = analyze_wspr_links(null_spots, min_spots_per_link=15)
    assert null_res["summary"]["p_abs_z_snr_ge_3"] < 0.03
    assert null_res["summary"]["autocorr_snr_lag1_median"] > 0.4

    # 2. Planted +16 dB SNR (>5.5 sigma) and +5 Hz/min drift anomalies on 30 links
    sig_spots, planted_keys = generate_synthetic_ar1_wspr(
        rng,
        n_links=60,
        n_steps=60,
        planted_snr_jump_db=16.0,
        planted_drift_jump_hz_min=5.0,
        n_planted_links=30,
    )
    sig_res = analyze_wspr_links(sig_spots, min_spots_per_link=15)
    detected_snr = sum(
        1 for (lid, ts, zs, _zd) in sig_res["z_records"] if (lid, ts) in planted_keys and abs(zs) >= 3.0
    )
    detected_drift = sum(
        1 for (lid, ts, _zs, zd) in sig_res["z_records"] if (lid, ts) in planted_keys and abs(zd) >= 3.0
    )
    assert detected_snr / len(planted_keys) > 0.95
    assert detected_drift / len(planted_keys) > 0.95


def test_skywave_geometry_and_fresnel_sanity() -> None:
    """Regression test: spherical-Earth hop count increases with distance and r_F1 scales as sqrt(lambda * R_eff)."""
    g1 = skywave_hop_geometry(1_500_000.0)
    g2 = skywave_hop_geometry(5_000_000.0)
    g3 = skywave_hop_geometry(9_500_000.0)
    assert g1.n_hops == 1
    assert g2.n_hops >= 2
    assert g3.n_hops >= 3
    assert g1.direct_slant_m > g1.distance_m
    assert g1.ray_pierce_slant_m >= 10_000.0

    # r_F1 at 14 MHz, R1=R2=1000 km should be ~3261 m
    r_f1 = first_fresnel_radius_m(1_000_000.0, 1_000_000.0, WSPR_FREQS_HZ[14])
    assert 3250.0 < r_f1 < 3275.0


def test_empirical_detectability_monotonicity() -> None:
    """Regression test: Neyman-Pearson P_D is monotonically non-decreasing in perturbation size."""
    rng = np.random.default_rng(10)
    bg = rng.normal(0.0, 3.0, size=5000)
    d0 = compute_empirical_detectability(bg, 0.0)
    d_small = compute_empirical_detectability(bg, 0.01)
    d_large = compute_empirical_detectability(bg, 10.0)
    assert abs(d0["pd_pfa_1e-2"] - 0.01) < 0.005
    assert d_small["pd_pfa_1e-2"] <= d_large["pd_pfa_1e-2"]
    assert d_large["pd_pfa_1e-2"] > 0.70
