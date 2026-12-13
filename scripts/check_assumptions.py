"""Numerical proofs & counterexamples for ASSUMPTIONS.md and GRIEF.md.

Tests every implicit assumption and edge case:
  1. Babinet forward-scatter enhancement at 7/10/14 MHz (lambda = 42.6, 29.6, 21.3 m)
     vs finite-wavelength Rayleigh/Mie/resonance regime (B777 wingspan 60.9 m, length 63.7 m).
  2. Half-wave / full-wave fuselage & wing resonance (thin-wire peak RCS ~ 0.86 * lambda^2).
  3. 110.6 s WSPR coherent averaging dilution vs parallel-to-ray flight (v_perp -> 0).
  4. Deep Rayleigh/Nakagami fade coincidence (does a -30 dB direct fade make the aircraft visible?).
  5. Multi-hop F2-layer fading variance vs aircraft scatter ratio (required RCS for P_D = 0.5).
  6. Overhead 10 km slant range edge case (aircraft directly over Tx/Rx).
"""

from __future__ import annotations

import json
from pathlib import Path
import numpy as np

from src.model_a_bistatic import (
    WSPR_FREQS_HZ,
    babinet_forward_scatter_rcs_m2,
    bistatic_field_ratio,
    first_fresnel_radius_m,
    fresnel_forward_scatter_field_ratio,
    max_coherent_snr_perturbation_db,
    sample_nakagami_amplitude,
    skywave_hop_geometry,
    wavelength_m,
)
from src.model_b_wspr_coherent import (
    WSPR_T_FRAME_S,
    simulate_wspr_trial,
)


def main() -> None:
    out: dict[str, object] = {}

    # 1. Babinet forward-scatter enhancement & resonant dipole comparison at 7, 10, 14 MHz
    babinet_table = {}
    for band, f_hz in WSPR_FREQS_HZ.items():
        lam = wavelength_m(f_hz)
        # B777-200ER dimensions: wingspan 60.9 m, length 63.7 m
        # Half-wave resonant thin-wire peak monostatic RCS: sigma_res = 0.86 * lambda^2
        sigma_halfwave_dipole = 0.86 * (lam**2)
        # Physical-optics Babinet forward-scatter RCS for A = 500 m^2 and A = 800 m^2
        sigma_fs_500 = babinet_forward_scatter_rcs_m2(500.0, f_hz)
        sigma_fs_800 = babinet_forward_scatter_rcs_m2(800.0, f_hz)
        # At D = 2000 km mid-link (R1=R2=1050 km)
        rho_res_2000 = bistatic_field_ratio(sigma_halfwave_dipole, 1_050_000.0, 1_050_000.0, 2_100_000.0)
        rho_fs500_2000 = fresnel_forward_scatter_field_ratio(500.0, 1_050_000.0, 1_050_000.0, f_hz)
        babinet_table[f"{band}MHz"] = {
            "lambda_m": round(lam, 3),
            "wingspan_over_lambda": round(60.9 / lam, 2),
            "sigma_halfwave_dipole_m2": round(sigma_halfwave_dipole, 1),
            "sigma_fs_500m2_m2": round(sigma_fs_500, 1),
            "sigma_fs_800m2_m2": round(sigma_fs_800, 1),
            "delta_snr_resonant_dipole_2000km_db": max_coherent_snr_perturbation_db(rho_res_2000),
            "delta_snr_fs500_2000km_db": max_coherent_snr_perturbation_db(rho_fs500_2000),
        }
    out["babinet_and_resonance"] = babinet_table

    # 2. 110.6 s coherent averaging dilution vs parallel flight (v_perp -> 0)
    rng = np.random.default_rng(31415)
    dilution_cases = {}
    for label, r1_m, r2_m in [
        ("near_terminal_45km", 45_000.0, 2_055_000.0),
        ("midlink_1050km", 1_050_000.0, 1_050_000.0),
    ]:
        f_hz = WSPR_FREQS_HZ[14]
        r_f1 = first_fresnel_radius_m(r1_m, r2_m, f_hz)
        rho0 = fresnel_forward_scatter_field_ratio(500.0, r1_m, r2_m, f_hz)
        # Analytical Fresnel transit time T_F1 = 2 * r_F1 / v_perp
        cases = {}
        for v_perp in (250.0, 50.0, 5.0, 0.0):
            res = simulate_wspr_trial(
                rng,
                rho_peak=rho0,
                snr_2500_db=25.0,  # high SNR to isolate exact deterministic dilution
                doppler_spread_hz=0.0,
                aircraft_mode="forward_fresnel",
                v_perp_mps=v_perp,
                r_f1_m=r_f1,
                t_cross_s=0.5 * WSPR_T_FRAME_S,
                d_perp_m=0.0,
            )
            cases[f"v_perp_{int(v_perp)}mps"] = {
                "r_f1_m": round(r_f1, 1),
                "t_f1_s": round(2.0 * r_f1 / v_perp, 2) if v_perp > 0 else float("inf"),
                "rho_peak": rho0,
                "max_instantaneous_db": max_coherent_snr_perturbation_db(rho0),
                "coherent_dilution": res.coherent_dilution,
                "observed_delta_snr_db": abs(res.delta_snr_db),
            }
        dilution_cases[label] = cases
    out["coherent_dilution_vs_parallel_flight"] = dilution_cases

    # 3. Deep Rayleigh fade coincidence test (N = 200,000 draws)
    # Suppose direct path has Rayleigh fading |E_d| ~ Rayleigh (m=1) and wide-angle
    # aircraft scatter has independent Rayleigh fading with rho = 1e-4 (optimistic).
    # Even when |E_d| fades by 30 dB (amplitude 0.0316), rho_eff = 1e-4 / 0.0316 = 3.16e-3 -> 0.027 dB!
    # For |Delta SNR| >= 1 dB, need |rho * a_s / a_d| >= 0.122 => a_d <= 8.2 * rho * a_s.
    # For Rayleigh, P(a_d / a_s <= c) = c^2 / (1 + c^2) ~ c^2 = 67 * rho^2 ~ 6.7e-7!
    # AND in those 6.7e-7 cases, the direct wave itself faded by 20*log10(a_d) ~ -70 dB (far below -28 dB WSPR decode threshold!).
    n_fade = 200_000
    a_d = sample_nakagami_amplitude(rng, 1.0, n_fade)
    a_s = sample_nakagami_amplitude(rng, 1.0, n_fade)
    phi = rng.uniform(0.0, 2.0 * np.pi, n_fade)
    fade_results = {}
    for rho_val in (1e-5, 1e-4, 1e-3, 1e-2):
        e_tot = np.abs(a_d + rho_val * a_s * np.exp(1j * phi))
        d_snr = np.abs(20.0 * np.log10(np.maximum(e_tot, 1e-15) / np.maximum(a_d, 1e-15)))
        # Decode condition: assume nominal SNR = 0 dB (very strong WSPR link); decode fails if direct fades below -28 dB
        decoded = (20.0 * np.log10(np.maximum(a_d, 1e-15))) >= -28.0
        fade_results[f"rho_{rho_val:.0e}"] = {
            "p_delta_ge_1db_unconditional": float(np.mean(d_snr >= 1.0)),
            "p_delta_ge_1db_given_decoded_0db_link": float(np.mean((d_snr >= 1.0) & decoded)),
            "max_delta_db_given_decoded_0db_link": float(np.max(d_snr[decoded])),
        }
    out["deep_rayleigh_fade_coincidence"] = fade_results

    # 4. Required RCS (m^2) to produce 1 dB coherent perturbation (rho = 0.12202)
    rho_1db = 10.0 ** (1.0 / 20.0) - 1.0  # 0.122018
    req_rcs = {}
    for dist_km in (1000, 2000, 4000, 7000, 10000):
        geom = skywave_hop_geometry(dist_km * 1000.0)
        r_half = 0.5 * geom.direct_slant_m
        # rho^2 = sigma * R_d^2 / (4*pi * R1^2 * R2^2) => sigma = rho^2 * 4*pi * R1^2 * R2^2 / R_d^2
        # For R1=R2=R_d/2: sigma = rho^2 * pi * R_d^2 / 4
        sigma_mid_1db = (rho_1db**2) * np.pi * (geom.direct_slant_m**2) / 4.0
        # Near-terminal R1 = ray_pierce_slant_m
        r1 = geom.ray_pierce_slant_m
        r2 = geom.direct_slant_m - r1
        sigma_near_1db = (rho_1db**2) * 4.0 * np.pi * (r1**2) * (r2**2) / (geom.direct_slant_m**2)
        req_rcs[f"{dist_km}km"] = {
            "sigma_required_midlink_1db_m2": sigma_mid_1db,
            "ratio_to_1000m2_b777_midlink": sigma_mid_1db / 1000.0,
            "sigma_required_near_terminal_1db_m2": sigma_near_1db,
            "ratio_to_1000m2_b777_near_terminal": sigma_near_1db / 1000.0,
        }
    out["required_rcs_for_1db"] = req_rcs

    # 5. Overhead 10 km slant range edge case (unphysical for low-angle skywave, NVIS only)
    overhead = {}
    for band, f_hz in WSPR_FREQS_HZ.items():
        rho_800 = fresnel_forward_scatter_field_ratio(800.0, 10_000.0, 2_000_000.0, f_hz)
        overhead[f"{band}MHz"] = {
            "r_f1_m": round(first_fresnel_radius_m(10_000.0, 2_000_000.0, f_hz), 1),
            "rho_800m2": rho_800,
            "max_delta_snr_db": max_coherent_snr_perturbation_db(rho_800),
        }
    out["overhead_10km_edge_case"] = overhead

    Path("results/assumptions_checks.json").parent.mkdir(parents=True, exist_ok=True)
    with Path("results/assumptions_checks.json").open("w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print("Saved results/assumptions_checks.json")


if __name__ == "__main__":
    main()
