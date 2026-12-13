"""Deterministic end-to-end physics & WSPR-2 signal-processing pipeline.

Runs:
  - Model A: 4,000 trials x 3 geometries (general bistatic, mid-link forward scatter,
    near-terminal ray-piercing forward scatter) + analytical distance/frequency grid.
  - Model B: 4,000 aircraft-crossing + 4,000 quiet-ionosphere null 110.6 s WSPR-2
    baseband trials (mixed_physical) + 3,000/3,000 near-terminal worst-case trials.
  - Model C (when --include-empirical is set): Public quiet-day WSPR background
    calibration from db2.wspr.live (2025-02-15 & 2025-03-15 UTC) and Neyman-Pearson
    detectability of Model A/B physical perturbations against empirical noise floors.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import time
from typing import Any
import numpy as np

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
from src.model_b_wspr_coherent import run_wspr_baseband_swarm
from src.model_c_empirical_wspr import (
    analyze_wspr_links,
    compute_empirical_detectability,
    fetch_wspr_quiet_window,
)


def _model_b_chunk(args: tuple[int, int, int, str]) -> dict[str, Any]:
    n_sig, n_null, seed, scenario = args
    res = run_wspr_baseband_swarm(
        n_signal_trials=n_sig,
        n_null_trials=n_null,
        seed=seed,
        scenario=scenario,
    )
    return {
        "sig_delta_snr": res["sig_delta_snr"],
        "sig_delta_drift": res["sig_delta_drift"],
        "sig_rho_peak": res["sig_rho_peak"],
        "sig_dilution": res["sig_dilution"],
        "sig_dist_m": res["sig_dist_m"],
        "null_delta_snr": res["null_delta_snr"],
        "null_delta_drift": res["null_delta_drift"],
    }


def run_model_b_deterministic(
    n_signal: int,
    n_null: int,
    base_seed: int,
    scenario: str,
    n_chunks: int = 4,
    workers: int = 2,
) -> dict[str, Any]:
    """Run Model B in fixed deterministic chunks so output is identical regardless of worker count."""
    sig_per = n_signal // n_chunks
    null_per = n_null // n_chunks
    tasks = [
        (sig_per, null_per, base_seed + k * 10007, scenario)
        for k in range(n_chunks)
    ]
    if workers <= 1:
        parts = [_model_b_chunk(t) for t in tasks]
    else:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            parts = list(ex.map(_model_b_chunk, tasks))

    sig_delta_snr = np.concatenate([p["sig_delta_snr"] for p in parts])
    sig_delta_drift = np.concatenate([p["sig_delta_drift"] for p in parts])
    sig_rho_peak = np.concatenate([p["sig_rho_peak"] for p in parts])
    sig_dilution = np.concatenate([p["sig_dilution"] for p in parts])
    sig_dist_m = np.concatenate([p["sig_dist_m"] for p in parts])
    null_delta_snr = np.concatenate([p["null_delta_snr"] for p in parts])
    null_delta_drift = np.concatenate([p["null_delta_drift"] for p in parts])

    abs_sig_snr = np.abs(sig_delta_snr)
    abs_sig_drift = np.abs(sig_delta_drift)
    abs_null_snr = np.abs(null_delta_snr)
    abs_null_drift = np.abs(null_delta_drift)

    thr_snr_1e2 = float(np.percentile(abs_null_snr, 99.0))
    thr_snr_1e3 = float(np.percentile(abs_null_snr, 99.9))
    thr_drift_1e2 = float(np.percentile(abs_null_drift, 99.0))
    thr_drift_1e3 = float(np.percentile(abs_null_drift, 99.9))

    n_pair = min(len(sig_delta_snr), len(null_delta_snr))
    obs_snr = np.abs(null_delta_snr[:n_pair] + sig_delta_snr[:n_pair])
    obs_drift = np.abs(null_delta_drift[:n_pair] + sig_delta_drift[:n_pair])

    # Distance-binned detectability
    dist_bins = [(1e6, 2e6), (2e6, 4e6), (4e6, 7e6), (7e6, 10.01e6)]
    by_distance: dict[str, dict[str, float]] = {}
    for lo, hi in dist_bins:
        m = (sig_dist_m[:n_pair] >= lo) & (sig_dist_m[:n_pair] < hi)
        if np.any(m):
            by_distance[f"{int(lo/1e3)}-{int(min(hi, 10e6)/1e3)}km"] = {
                "n_trials": float(np.sum(m)),
                "sig_abs_delta_snr_median_db": float(np.median(abs_sig_snr[:n_pair][m])),
                "sig_abs_delta_snr_max_db": float(np.max(abs_sig_snr[:n_pair][m])),
                "sig_abs_delta_drift_max_hz_min": float(np.max(abs_sig_drift[:n_pair][m])),
                "pd_snr_at_pfa_1e2": float(np.mean(obs_snr[m] >= thr_snr_1e2)),
                "pd_snr_at_pfa_1e3": float(np.mean(obs_snr[m] >= thr_snr_1e3)),
            }

    return {
        "summary": {
            "n_signal_trials": float(len(sig_delta_snr)),
            "n_null_trials": float(len(null_delta_snr)),
            "sig_rho_peak_median": float(np.median(sig_rho_peak)),
            "sig_rho_peak_max": float(np.max(sig_rho_peak)),
            "sig_dilution_median": float(np.median(sig_dilution)),
            "sig_abs_delta_snr_median_db": float(np.median(abs_sig_snr)),
            "sig_abs_delta_snr_p95_db": float(np.percentile(abs_sig_snr, 95)),
            "sig_abs_delta_snr_max_db": float(np.max(abs_sig_snr)),
            "sig_frac_ge_1db": float(np.mean(abs_sig_snr >= 1.0)),
            "sig_abs_delta_drift_median_hz_min": float(np.median(abs_sig_drift)),
            "sig_abs_delta_drift_p95_hz_min": float(np.percentile(abs_sig_drift, 95)),
            "sig_abs_delta_drift_max_hz_min": float(np.max(abs_sig_drift)),
            "sig_frac_ge_1hz_min": float(np.mean(abs_sig_drift >= 1.0)),
            "null_delta_snr_mean_db": float(np.mean(null_delta_snr)),
            "null_delta_snr_std_db": float(np.std(null_delta_snr)),
            "null_delta_drift_mean_hz_min": float(np.mean(null_delta_drift)),
            "null_delta_drift_std_hz_min": float(np.std(null_delta_drift)),
            "null_frac_ge_1db": float(np.mean(abs_null_snr >= 1.0)),
            "null_frac_ge_1hz_min": float(np.mean(abs_null_drift >= 1.0)),
            "thr_snr_pfa_1e2_db": thr_snr_1e2,
            "thr_snr_pfa_1e3_db": thr_snr_1e3,
            "pd_snr_at_pfa_1e2": float(np.mean(obs_snr >= thr_snr_1e2)),
            "pd_snr_at_pfa_1e3": float(np.mean(obs_snr >= thr_snr_1e3)),
            "pd_drift_at_pfa_1e2": float(np.mean(obs_drift >= thr_drift_1e2)),
            "pd_drift_at_pfa_1e3": float(np.mean(obs_drift >= thr_drift_1e3)),
        },
        "by_distance": by_distance,
    }


def compute_analytical_reference_grid() -> list[dict[str, float]]:
    """Exact deterministic reference bounds for B777-200ER (A=500 m^2, sigma=1000 m^2)."""
    rows: list[dict[str, float]] = []
    for band, freq_hz in WSPR_FREQS_HZ.items():
        sigma_fs_500 = babinet_forward_scatter_rcs_m2(500.0, freq_hz)
        for dist_km in (1000, 2000, 4000, 7000, 10000):
            dist_m = dist_km * 1000.0
            geom = skywave_hop_geometry(dist_m, h_ion_m=300_000.0, h_ac_m=10_000.0)
            # 1. Mid-link general bistatic (sigma = 1000 m^2)
            r_half = 0.5 * geom.direct_slant_m
            rho_mid_bistatic = bistatic_field_ratio(1000.0, r_half, r_half, geom.direct_slant_m)
            # 2. Mid-link exact forward scatter (A = 500 m^2)
            rho_mid_fs = fresnel_forward_scatter_field_ratio(500.0, r_half, r_half, freq_hz)
            r_f1_mid = first_fresnel_radius_m(r_half, r_half, freq_hz)
            # 3. Near-terminal ray piercing (R1 = ray_pierce_slant_m, A = 500 m^2)
            r1_near = geom.ray_pierce_slant_m
            r2_near = geom.direct_slant_m - r1_near
            rho_near_fs = fresnel_forward_scatter_field_ratio(500.0, r1_near, r2_near, freq_hz)
            r_f1_near = first_fresnel_radius_m(r1_near, r2_near, freq_hz)
            # 4. Unphysical overhead bound (R1 = 10 km, A = 800 m^2 max planform)
            rho_overhead_800 = fresnel_forward_scatter_field_ratio(
                800.0, 10_000.0, geom.direct_slant_m - 10_000.0, freq_hz
            )
            rows.append(
                {
                    "band_mhz": float(band),
                    "distance_km": float(dist_km),
                    "n_hops": float(geom.n_hops),
                    "elev_deg": float(np.rad2deg(geom.elev_rad)),
                    "sigma_fs_500_m2": sigma_fs_500,
                    "r_f1_mid_m": r_f1_mid,
                    "r_f1_near_m": r_f1_near,
                    "delta_snr_mid_bistatic_1000m2_db": max_coherent_snr_perturbation_db(rho_mid_bistatic),
                    "delta_snr_mid_fs_500m2_db": max_coherent_snr_perturbation_db(rho_mid_fs),
                    "delta_snr_near_fs_500m2_db": max_coherent_snr_perturbation_db(rho_near_fs),
                    "delta_snr_overhead_10km_800m2_db": max_coherent_snr_perturbation_db(rho_overhead_800),
                }
            )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--include-empirical", action="store_true")
    parser.add_argument("--out", type=str, default="results/summary.json")
    args = parser.parse_args()

    t0 = time.time()
    out: dict[str, Any] = {}

    print("[1/3] Running Model A (bistatic & Fresnel-zone EM swarms, 4000 trials x 3 modes)...")
    out["model_a"] = {
        "analytical_grid": compute_analytical_reference_grid(),
        "general_bistatic": run_bistatic_swarm(4000, seed=20261213, mode="general_bistatic")["summary"],
        "forward_scatter_midlink": run_bistatic_swarm(4000, seed=20261214, mode="forward_scatter_midlink")["summary"],
        "forward_scatter_near_terminal": run_bistatic_swarm(4000, seed=20261215, mode="forward_scatter_near_terminal")["summary"],
    }

    print(f"[2/3] Running Model B (WSPR-2 110.6 s coherent baseband swarms, workers={args.workers})...")
    out["model_b"] = {
        "mixed_physical_4000x4000": run_model_b_deterministic(
            n_signal=4000, n_null=4000, base_seed=20261220, scenario="mixed_physical", n_chunks=4, workers=args.workers
        ),
        "near_terminal_worst_case_3000x3000": run_model_b_deterministic(
            n_signal=3000, n_null=3000, base_seed=20261230, scenario="near_terminal_worst_case", n_chunks=4, workers=args.workers
        ),
    }

    if args.include_empirical:
        print("[3/3] Running Model C (empirical quiet-day WSPR background from db2.wspr.live)...")
        w1 = fetch_wspr_quiet_window(
            "2025-02-15 00:00:00",
            "2025-02-16 00:00:00",
            cache_path=Path("data/wspr_quiet_20250215.json"),
        )
        w2 = fetch_wspr_quiet_window(
            "2025-03-15 00:00:00",
            "2025-03-16 00:00:00",
            cache_path=Path("data/wspr_quiet_20250315.json"),
        )
        res_w1 = analyze_wspr_links(w1, min_spots_per_link=15)
        res_w2 = analyze_wspr_links(w2, min_spots_per_link=15)
        res_comb = analyze_wspr_links(w1 + w2, min_spots_per_link=15)

        # Neyman-Pearson detectability of Model A/B max physical perturbations against empirical WSPR noise
        max_near_db = out["model_a"]["forward_scatter_near_terminal"]["delta_snr_coh_max_db"]
        max_mid_db = out["model_a"]["forward_scatter_midlink"]["delta_snr_coh_max_db"]
        max_bist_db = out["model_a"]["general_bistatic"]["delta_snr_coh_max_db"]
        max_bb_drift = out["model_b"]["near_terminal_worst_case_3000x3000"]["summary"]["sig_abs_delta_drift_max_hz_min"]

        out["model_c"] = {
            "window_20250215": {
                "summary": res_w1["summary"],
                "by_distance": res_w1["by_distance"],
                "by_band": res_w1["by_band"],
            },
            "window_20250315": {
                "summary": res_w2["summary"],
                "by_distance": res_w2["by_distance"],
                "by_band": res_w2["by_band"],
            },
            "combined": {
                "summary": res_comb["summary"],
                "by_distance": res_comb["by_distance"],
                "by_band": res_comb["by_band"],
            },
            "empirical_detectability": {
                "general_bistatic_max_db": compute_empirical_detectability(res_comb["delta_snr"], max_bist_db),
                "forward_midlink_max_db": compute_empirical_detectability(res_comb["delta_snr"], max_mid_db),
                "forward_near_terminal_max_db": compute_empirical_detectability(res_comb["delta_snr"], max_near_db),
                "hypothetical_1db_perturbation": compute_empirical_detectability(res_comb["delta_snr"], 1.0),
                "hypothetical_3db_perturbation": compute_empirical_detectability(res_comb["delta_snr"], 3.0),
                "hypothetical_10db_perturbation": compute_empirical_detectability(res_comb["delta_snr"], 10.0),
                "drift_near_terminal_max_hz_min": compute_empirical_detectability(res_comb["delta_drift"], max_bb_drift),
            },
        }
    else:
        print("[3/3] Skipping Model C empirical fetch (--include-empirical not set).")

    out["elapsed_s"] = round(time.time() - t0, 2)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"Done in {out['elapsed_s']}s. Saved to {out_path}")


if __name__ == "__main__":
    main()
