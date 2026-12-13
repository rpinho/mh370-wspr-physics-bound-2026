"""Model A: First-principles HF bistatic radar & forward-scatter Fresnel-zone model.

Computes exact spherical-Earth multi-hop skywave geometry, bistatic radar
scattered-to-direct field ratio (rho = |E_s / E_d|), Babinet / physical-optics
forward-scatter perturbation (A / r_F1^2), and Nakagami-m / Rayleigh fading
SNR perturbation bounds for 7, 10, and 14 MHz WSPR links (1,000-10,000 km).
"""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np

C_LIGHT = 299_792_458.0  # m/s
R_EARTH_M = 6_371_000.0  # m

WSPR_FREQS_HZ = {
    7: 7_038_600.0,
    10: 10_138_700.0,
    14: 14_095_600.0,
}


@dataclass(frozen=True)
class SkywaveGeometry:
    distance_m: float
    h_ion_m: float
    n_hops: int
    elev_rad: float
    direct_slant_m: float
    ray_pierce_slant_m: float  # slant distance from ground bounce/Tx/Rx to h_ac


def wavelength_m(freq_hz: float) -> float:
    return C_LIGHT / freq_hz


def skywave_hop_geometry(
    distance_m: float,
    h_ion_m: float = 300_000.0,
    min_elev_deg: float = 3.0,
    h_ac_m: float = 10_000.0,
) -> SkywaveGeometry:
    """Exact spherical-Earth multi-hop F2-layer skywave geometry."""
    if distance_m <= 0:
        raise ValueError("distance_m must be positive")
    min_elev = np.deg2rad(min_elev_deg)
    # Maximum half-hop central angle at min_elev
    ratio = R_EARTH_M / (R_EARTH_M + h_ion_m)
    psi_max = np.arccos(ratio * np.cos(min_elev)) - min_elev
    d_max_1hop = 2.0 * R_EARTH_M * psi_max
    n_hops = int(max(1, np.ceil(distance_m / d_max_1hop)))

    psi = distance_m / (2.0 * n_hops * R_EARTH_M)
    r_ion = R_EARTH_M + h_ion_m
    s_half = np.sqrt(
        R_EARTH_M**2 + r_ion**2 - 2.0 * R_EARTH_M * r_ion * np.cos(psi)
    )
    direct_slant_m = 2.0 * n_hops * s_half

    # Takeoff elevation angle from spherical law of sines/cosines
    elev_rad = np.arctan2(
        r_ion * np.cos(psi) - R_EARTH_M,
        r_ion * np.sin(psi),
    )
    # Slant distance along the ray from ground point to altitude h_ac_m
    # (R_e + h_ac)^2 = R_e^2 + s^2 + 2 R_e s sin(elev)
    b = R_EARTH_M * np.sin(elev_rad)
    ray_pierce_slant_m = np.sqrt(b**2 + 2.0 * R_EARTH_M * h_ac_m + h_ac_m**2) - b

    return SkywaveGeometry(
        distance_m=distance_m,
        h_ion_m=h_ion_m,
        n_hops=n_hops,
        elev_rad=float(elev_rad),
        direct_slant_m=float(direct_slant_m),
        ray_pierce_slant_m=float(ray_pierce_slant_m),
    )


def radio_horizon_m(h_ac_m: float = 10_000.0, k_refrac: float = 4.0 / 3.0) -> float:
    """Optical/radio horizon distance along Earth's surface for aircraft at h_ac_m."""
    return float(np.sqrt(2.0 * k_refrac * R_EARTH_M * h_ac_m))


def leg_slant_range_m(
    ground_dist_m: float,
    h_ac_m: float = 10_000.0,
    h_ion_m: float = 300_000.0,
    min_elev_deg: float = 3.0,
) -> tuple[float, int]:
    """Slant range and ionospheric hop count from a ground station to aircraft at h_ac_m."""
    d_hor = radio_horizon_m(h_ac_m)
    if ground_dist_m <= d_hor:
        theta = ground_dist_m / R_EARTH_M
        r_ac = R_EARTH_M + h_ac_m
        s = np.sqrt(
            R_EARTH_M**2 + r_ac**2 - 2.0 * R_EARTH_M * r_ac * np.cos(theta)
        )
        return float(s), 0
    geom = skywave_hop_geometry(
        distance_m=ground_dist_m,
        h_ion_m=h_ion_m,
        min_elev_deg=min_elev_deg,
        h_ac_m=h_ac_m,
    )
    # Subtract the short segment from ground to h_ac on the aircraft end
    return float(max(geom.direct_slant_m - geom.ray_pierce_slant_m, ground_dist_m)), geom.n_hops


def babinet_forward_scatter_rcs_m2(area_m2: float, freq_hz: float) -> float:
    """Physical-optics / Babinet forward-scatter RCS: sigma_FS = 4*pi*A^2 / lambda^2."""
    lam = wavelength_m(freq_hz)
    return float(4.0 * np.pi * (area_m2**2) / (lam**2))


def first_fresnel_radius_m(r1_m: float, r2_m: float, freq_hz: float) -> float:
    """First Fresnel zone radius r_F1 = sqrt(lambda * R1 * R2 / (R1 + R2))."""
    lam = wavelength_m(freq_hz)
    return float(np.sqrt(lam * (r1_m * r2_m) / (r1_m + r2_m)))


def bistatic_field_ratio(
    sigma_b_m2: float,
    r1_m: float,
    r2_m: float,
    r_d_m: float,
    extra_loss_linear: float = 1.0,
) -> float:
    """Exact bistatic radar scattered-to-direct electric field ratio |E_s / E_d|.

    From P_s / P_d = (sigma_b * R_d^2) / (4*pi * R_1^2 * R_2^2) * extra_loss_linear.
    """
    power_ratio = (sigma_b_m2 * (r_d_m**2)) / (4.0 * np.pi * (r1_m**2) * (r2_m**2))
    power_ratio *= extra_loss_linear
    return float(np.sqrt(max(power_ratio, 0.0)))


def fresnel_forward_scatter_field_ratio(
    area_m2: float,
    r1_m: float,
    r2_m: float,
    freq_hz: float,
) -> float:
    """Fresnel-Kirchhoff forward-scatter field perturbation |E_s / E_d| = A / r_F1^2."""
    r_f1 = first_fresnel_radius_m(r1_m, r2_m, freq_hz)
    return float(area_m2 / (r_f1**2))


def max_coherent_snr_perturbation_db(rho: float) -> float:
    """Worst-case constructive interference SNR change: 20 * log10(1 + rho)."""
    return float(20.0 * np.log10(1.0 + abs(rho)))


def destructive_snr_perturbation_db(rho: float) -> float:
    """Worst-case destructive interference SNR change: |20 * log10(1 - rho)|."""
    if rho >= 1.0:
        return float("inf")
    return float(abs(20.0 * np.log10(1.0 - abs(rho))))


def sample_nakagami_amplitude(
    rng: np.random.Generator, m: float, size: int | tuple[int, ...]
) -> np.ndarray:
    """Sample unit-mean-power (E[X^2] = 1) Nakagami-m fading amplitudes."""
    # If Y ~ Gamma(shape=m, scale=1/m), then E[Y]=1 and X=sqrt(Y) ~ Nakagami(m, Omega=1).
    power = rng.gamma(shape=m, scale=1.0 / m, size=size)
    return np.sqrt(power)


def run_bistatic_swarm(
    n_trials: int = 4000,
    seed: int = 20261213,
    mode: str = "general_bistatic",
    fixed_sigma_m2: float | None = None,
    fixed_distance_m: float | None = None,
    extra_hop_loss_db: float = 0.0,
) -> dict[str, np.ndarray | dict[str, float]]:
    """Run Monte Carlo swarm of aircraft-crossing bistatic/forward-scatter trials.

    Modes:
      - 'general_bistatic': aircraft anywhere along/near link (u in [0.02, 0.98]),
        RCS log-uniform in [10^2, 10^4] m^2, independent Nakagami fading.
      - 'forward_scatter_midlink': aircraft pierces direct ray near mid-link
        (u in [0.1, 0.9]), Babinet forward-scatter A in [200, 800] m^2,
        correlated Fresnel-zone fading.
      - 'forward_scatter_near_terminal': aircraft pierces the skywave ray at
        R_1 = ray_pierce_slant_m(10 km, elev) near Tx or Rx (absolute best-case
        physical geometry for a 10 km altitude aircraft).
    """
    rng = np.random.default_rng(seed)
    freqs = np.array([WSPR_FREQS_HZ[7], WSPR_FREQS_HZ[10], WSPR_FREQS_HZ[14]])
    freq_arr = rng.choice(freqs, size=n_trials)

    if fixed_distance_m is not None:
        dist_arr = np.full(n_trials, fixed_distance_m, dtype=float)
    else:
        # Log-uniform across 1,000 - 10,000 km
        dist_arr = 10.0 ** rng.uniform(np.log10(1_000_000.0), np.log10(10_000_000.0), size=n_trials)

    h_ion_arr = rng.uniform(250_000.0, 350_000.0, size=n_trials)
    h_ac = 10_000.0
    m_fading_arr = rng.choice([1.0, 2.0, 4.0], size=n_trials)

    if fixed_sigma_m2 is not None:
        sigma_arr = np.full(n_trials, fixed_sigma_m2, dtype=float)
    else:
        sigma_arr = 10.0 ** rng.uniform(2.0, 4.0, size=n_trials)

    area_arr = rng.uniform(200.0, 800.0, size=n_trials)
    u_arr = rng.uniform(0.05, 0.95, size=n_trials)
    cross_offset_m = rng.uniform(0.0, 100_000.0, size=n_trials)
    phase_arr = rng.uniform(0.0, 2.0 * np.pi, size=n_trials)

    rho_arr = np.empty(n_trials, dtype=float)
    delta_snr_coh_db = np.empty(n_trials, dtype=float)
    delta_snr_faded_db = np.empty(n_trials, dtype=float)
    n_hops_arr = np.empty(n_trials, dtype=int)
    r_eff_arr = np.empty(n_trials, dtype=float)

    for i in range(n_trials):
        geom = skywave_hop_geometry(dist_arr[i], h_ion_m=h_ion_arr[i], h_ac_m=h_ac)
        n_hops_arr[i] = geom.n_hops

        if mode == "general_bistatic":
            d1 = np.hypot(u_arr[i] * dist_arr[i], cross_offset_m[i])
            d2 = np.hypot((1.0 - u_arr[i]) * dist_arr[i], cross_offset_m[i])
            r1, h1 = leg_slant_range_m(d1, h_ac_m=h_ac, h_ion_m=h_ion_arr[i])
            r2, h2 = leg_slant_range_m(d2, h_ac_m=h_ac, h_ion_m=h_ion_arr[i])
            extra_hops = max(0, (h1 + h2) - geom.n_hops)
            loss_lin = 10.0 ** (-extra_hop_loss_db * extra_hops / 10.0)
            rho = bistatic_field_ratio(sigma_arr[i], r1, r2, geom.direct_slant_m, loss_lin)
            r_eff = (r1 * r2) / (r1 + r2)
            # Independent Nakagami fading for wide-angle scatter
            a_d = float(sample_nakagami_amplitude(rng, m_fading_arr[i], 1)[0])
            a_s = float(sample_nakagami_amplitude(rng, m_fading_arr[i], 1)[0])
            # Total field vs direct field (holding direct realization fixed to isolate aircraft effect)
            e_d = max(a_d, 1e-6)
            e_tot = abs(e_d + rho * a_s * np.exp(1j * phase_arr[i]))
            d_snr_faded = 20.0 * np.log10(max(e_tot, 1e-12) / e_d)
        elif mode == "forward_scatter_midlink":
            r1 = u_arr[i] * geom.direct_slant_m
            r2 = (1.0 - u_arr[i]) * geom.direct_slant_m
            r_eff = (r1 * r2) / (r1 + r2)
            rho = fresnel_forward_scatter_field_ratio(area_arr[i], r1, r2, freq_arr[i])
            # Forward scatter inside 1st Fresnel zone fades coherently with direct ray
            e_tot = abs(1.0 + rho * np.exp(1j * phase_arr[i]))
            d_snr_faded = 20.0 * np.log10(max(e_tot, 1e-12))
        elif mode == "forward_scatter_near_terminal":
            r1 = geom.ray_pierce_slant_m
            r2 = max(geom.direct_slant_m - r1, 1.0)
            r_eff = (r1 * r2) / (r1 + r2)
            rho = fresnel_forward_scatter_field_ratio(area_arr[i], r1, r2, freq_arr[i])
            e_tot = abs(1.0 + rho * np.exp(1j * phase_arr[i]))
            d_snr_faded = 20.0 * np.log10(max(e_tot, 1e-12))
        else:
            raise ValueError(f"Unknown mode: {mode}")

        rho_arr[i] = rho
        r_eff_arr[i] = r_eff
        delta_snr_coh_db[i] = max_coherent_snr_perturbation_db(rho)
        delta_snr_faded_db[i] = abs(d_snr_faded)

    summary = {
        "n_trials": float(n_trials),
        "rho_median": float(np.median(rho_arr)),
        "rho_p95": float(np.percentile(rho_arr, 95)),
        "rho_max": float(np.max(rho_arr)),
        "power_ratio_db_median": float(20.0 * np.log10(max(np.median(rho_arr), 1e-30))),
        "power_ratio_db_max": float(20.0 * np.log10(max(np.max(rho_arr), 1e-30))),
        "delta_snr_coh_median_db": float(np.median(delta_snr_coh_db)),
        "delta_snr_coh_p95_db": float(np.percentile(delta_snr_coh_db, 95)),
        "delta_snr_coh_max_db": float(np.max(delta_snr_coh_db)),
        "delta_snr_faded_median_db": float(np.median(delta_snr_faded_db)),
        "delta_snr_faded_p95_db": float(np.percentile(delta_snr_faded_db, 95)),
        "delta_snr_faded_max_db": float(np.max(delta_snr_faded_db)),
        "frac_ge_1db_coh": float(np.mean(delta_snr_coh_db >= 1.0)),
        "frac_ge_1db_faded": float(np.mean(delta_snr_faded_db >= 1.0)),
    }
    return {
        "freq_hz": freq_arr,
        "distance_m": dist_arr,
        "sigma_m2": sigma_arr,
        "area_m2": area_arr,
        "n_hops": n_hops_arr,
        "r_eff_m": r_eff_arr,
        "rho": rho_arr,
        "delta_snr_coh_db": delta_snr_coh_db,
        "delta_snr_faded_db": delta_snr_faded_db,
        "summary": summary,
    }
