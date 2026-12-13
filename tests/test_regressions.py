"""Permanent pytest regression tests for bugs fixed and physical edge cases."""

from __future__ import annotations

import inspect
import numpy as np

from scripts.run_full_pipeline import run_model_b_deterministic
from src.model_a_bistatic import (
    WSPR_FREQS_HZ,
    fresnel_forward_scatter_field_ratio,
    max_coherent_snr_perturbation_db,
    sample_nakagami_amplitude,
)
from src.model_b_wspr_coherent import WSPR_T_FRAME_S, simulate_wspr_trial
from src.model_c_empirical_wspr import (
    build_wspr_quiet_query,
    fetch_wspr_quiet_window,
    resolve_query_cache_path,
)


def test_regression_no_raw_percent_in_clickhouse_query() -> None:
    """Regression: ClickHouse HTTP query must use modulo() rather than raw '%' (which broke URI encoding)."""
    src = inspect.getsource(build_wspr_quiet_query)
    assert "modulo(cityHash64(" in src
    assert "% " not in src


def test_regression_query_keyed_cache_invalidation(tmp_path, monkeypatch) -> None:
    """Regression: Changing query parameters (e.g. link_hash_mod) must invalidate/separate cache files."""
    base_cache = tmp_path / "wspr_quiet_20250215.json"
    # Plant a stale unhashed cache file (the exact bug caught in REFEREE_R1 Finding 1)
    base_cache.write_text('[{"ts": 0, "tx_sign": "STALE", "rx_sign": "STALE", "band": 14, "distance": 2000, "snr": 0, "drift": 0}]')

    q50 = build_wspr_quiet_query("2025-02-15 00:00:00", "2025-02-16 00:00:00", link_hash_mod=50)
    q100 = build_wspr_quiet_query("2025-02-15 00:00:00", "2025-02-16 00:00:00", link_hash_mod=100)
    p50 = resolve_query_cache_path(base_cache, q50)
    p100 = resolve_query_cache_path(base_cache, q100)
    assert p50 != base_cache
    assert p50 != p100

    # Mock network call so test is offline and deterministic
    calls: list[str] = []

    class _FakeResp:
        def __init__(self, mod_tag: str) -> None:
            self._mod_tag = mod_tag

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, object]:
            return {"data": [[1739577600, f"TX_{self._mod_tag}", "RX1", 14, 2500.0, -10.0, 0.0]]}

    def _fake_get(url: str, params: dict[str, str], timeout: int = 60) -> _FakeResp:
        calls.append(params["query"])
        tag = "50" if ", 50)" in params["query"] else "100"
        return _FakeResp(tag)

    monkeypatch.setattr("src.model_c_empirical_wspr.requests.get", _fake_get)

    # First call for mod=50 must NOT read stale base_cache; it must fetch and write p50
    res50 = fetch_wspr_quiet_window(
        "2025-02-15 00:00:00", "2025-02-16 00:00:00", link_hash_mod=50, cache_path=base_cache
    )
    assert res50[0]["tx_sign"] == "TX_50"
    assert len(calls) == 1
    assert p50.exists()

    # Second call for mod=50 hits cache (no extra network call)
    res50_cached = fetch_wspr_quiet_window(
        "2025-02-15 00:00:00", "2025-02-16 00:00:00", link_hash_mod=50, cache_path=base_cache
    )
    assert res50_cached[0]["tx_sign"] == "TX_50"
    assert len(calls) == 1

    # Call for mod=100 must NOT reuse p50; it must fetch and write p100
    res100 = fetch_wspr_quiet_window(
        "2025-02-15 00:00:00", "2025-02-16 00:00:00", link_hash_mod=100, cache_path=base_cache
    )
    assert res100[0]["tx_sign"] == "TX_100"
    assert len(calls) == 2
    assert p100.exists()


def test_regression_overhead_10km_upper_bound() -> None:
    """Regression: Even directly overhead at R1=10 km with A=800 m^2, 14 MHz perturbation < 0.035 dB."""
    rho = fresnel_forward_scatter_field_ratio(800.0, 10_000.0, 2_000_000.0, WSPR_FREQS_HZ[14])
    delta_db = max_coherent_snr_perturbation_db(rho)
    assert delta_db < 0.035
    assert delta_db > 0.030


def test_regression_parallel_flight_dilution_counterexample() -> None:
    """Regression: Parallel-to-ray flight (v_perp=0) removes 110.6 s dilution (dilution==1.0) yet stays <0.005 dB."""
    rng = np.random.default_rng(2026)
    rho0 = fresnel_forward_scatter_field_ratio(500.0, 45_000.0, 2_055_000.0, WSPR_FREQS_HZ[14])
    res = simulate_wspr_trial(
        rng,
        rho_peak=rho0,
        snr_2500_db=25.0,
        doppler_spread_hz=0.0,
        aircraft_mode="forward_fresnel",
        v_perp_mps=0.0,
        r_f1_m=967.8,
        t_cross_s=0.5 * WSPR_T_FRAME_S,
        d_perp_m=0.0,
    )
    assert abs(res.coherent_dilution - 1.0) < 1e-12
    assert abs(res.delta_snr_db) < 0.005


def test_regression_deep_rayleigh_fade_decoded_bound() -> None:
    """Regression: At physical wide-angle rho=1e-4, 0/50,000 decoded Rayleigh fades reach 1 dB."""
    rng = np.random.default_rng(555)
    a_d = sample_nakagami_amplitude(rng, 1.0, 50_000)
    a_s = sample_nakagami_amplitude(rng, 1.0, 50_000)
    phi = rng.uniform(0.0, 2.0 * np.pi, 50_000)
    e_tot = np.abs(a_d + 1e-4 * a_s * np.exp(1j * phi))
    d_snr = np.abs(20.0 * np.log10(np.maximum(e_tot, 1e-15) / np.maximum(a_d, 1e-15)))
    decoded = 20.0 * np.log10(np.maximum(a_d, 1e-15)) >= -28.0
    assert int(np.sum((d_snr >= 1.0) & decoded)) == 0


def test_regression_model_b_worker_count_determinism() -> None:
    """Regression: Model B chunked runner produces identical numbers for workers=1 and workers=2."""
    r1 = run_model_b_deterministic(
        n_signal=16, n_null=16, base_seed=12345, scenario="mixed_physical", n_chunks=4, workers=1
    )
    r2 = run_model_b_deterministic(
        n_signal=16, n_null=16, base_seed=12345, scenario="mixed_physical", n_chunks=4, workers=2
    )
    assert r1["summary"] == r2["summary"]
