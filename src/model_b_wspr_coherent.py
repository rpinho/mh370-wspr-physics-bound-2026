"""Model B: Coherent 110.6-second WSPR-2 4-FSK baseband & Doppler-smearing simulator.

Simulates the exact 162-symbol WSPR-2 4-FSK waveform (T_s = 8192/12000 s,
T_frame = 110.592 s, tone spacing df = 1.46484375 Hz, 2500 Hz reference noise
bandwidth), Watterson/ITU-R F.1487 ionospheric Doppler-spread fading,
time-varying aircraft bistatic/Fresnel-zone echo, and paired SNR/drift
estimation.
"""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np

from src.model_a_bistatic import (
    WSPR_FREQS_HZ,
    bistatic_field_ratio,
    first_fresnel_radius_m,
    fresnel_forward_scatter_field_ratio,
    leg_slant_range_m,
    skywave_hop_geometry,
    wavelength_m,
)

WSPR_N_SYMBOLS = 162
WSPR_DF_HZ = 12000.0 / 8192.0  # 1.46484375 Hz
WSPR_TS_S = 8192.0 / 12000.0  # 0.6826666667 s
WSPR_T_FRAME_S = WSPR_N_SYMBOLS * WSPR_TS_S  # 110.592 s
WSPR_REF_BW_HZ = 2500.0
SAMPLES_PER_SYMBOL = 48  # fs = 48 * 1.46484375 = 70.3125 Hz (Nyquist +/- 35.16 Hz)
FS_HZ = SAMPLES_PER_SYMBOL * WSPR_DF_HZ


@dataclass(frozen=True)
class WsprTrialResult:
    snr_direct_db: float
    snr_total_db: float
    delta_snr_db: float
    drift_direct_hz_min: float
    drift_total_hz_min: float
    delta_drift_hz_min: float
    rho_peak: float
    coherent_dilution: float


def generate_wspr_waveform(rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Generate continuous-phase 162-symbol WSPR-2 4-FSK complex baseband waveform."""
    symbols = rng.integers(0, 4, size=WSPR_N_SYMBOLS)
    n_total = WSPR_N_SYMBOLS * SAMPLES_PER_SYMBOL
    t = np.arange(n_total, dtype=float) / FS_HZ
    inst_freq = np.repeat(symbols.astype(float) * WSPR_DF_HZ, SAMPLES_PER_SYMBOL)
    phase = 2.0 * np.pi * np.cumsum(inst_freq) / FS_HZ
    return t, np.exp(1j * phase)


def generate_watterson_fading(
    rng: np.random.Generator,
    n_samples: int,
    doppler_spread_hz: float,
    fs_hz: float = FS_HZ,
) -> np.ndarray:
    """Generate unit-mean-power complex Gaussian fading with Gaussian Doppler spectrum."""
    if doppler_spread_hz <= 0.0:
        phi = rng.uniform(0.0, 2.0 * np.pi)
        return np.full(n_samples, np.exp(1j * phi), dtype=np.complex128)
    white = (rng.standard_normal(n_samples) + 1j * rng.standard_normal(n_samples)) / np.sqrt(2.0)
    freqs = np.fft.fftfreq(n_samples, d=1.0 / fs_hz)
    # Gaussian amplitude filter so power spectrum is exp(-f^2 / (2 * sigma_D^2))
    filt = np.exp(-0.25 * (freqs / doppler_spread_hz) ** 2)
    shaped = np.fft.ifft(np.fft.fft(white) * filt)
    rms = np.sqrt(np.mean(np.abs(shaped) ** 2))
    return shaped / max(rms, 1e-12)


def _parabolic_peak_freq(mag_sq: np.ndarray, freqs: np.ndarray, mask: np.ndarray) -> float:
    """Find peak frequency within boolean mask using 3-point parabolic interpolation."""
    idx_candidates = np.flatnonzero(mask)
    local_best = idx_candidates[int(np.argmax(mag_sq[idx_candidates]))]
    if 0 < local_best < len(mag_sq) - 1:
        y0, y1, y2 = np.log(np.maximum(mag_sq[local_best - 1 : local_best + 2], 1e-30))
        denom = y0 - 2.0 * y1 + y2
        delta = 0.5 * (y0 - y2) / denom if abs(denom) > 1e-12 else 0.0
        delta = float(np.clip(delta, -0.5, 0.5))
        df = freqs[1] - freqs[0]
        return float(freqs[local_best] + delta * df)
    return float(freqs[local_best])


def estimate_wspr_snr_and_drift(
    rx: np.ndarray,
    s0: np.ndarray,
    t: np.ndarray,
    true_noise_psd: float | None = None,
) -> tuple[float, float]:
    """Estimate WSPR-2 SNR (in 2500 Hz ref BW) and linear frequency drift (Hz/min).

    1. Strip 4-FSK modulation: z(t) = rx(t) * conj(s0(t)).
    2. Split frame into 4 equal sub-blocks (27.65 s each), locate peak frequency
       via 8x zero-padded FFT, and fit linear drift (Hz/min).
    3. De-drift z(t) and compute symbol-rate matched-filter signal power vs
       out-of-band noise PSD scaled to 2500 Hz.
    """
    z = rx * np.conj(s0)
    n_total = len(z)

    # 1. Segmented linear drift estimation (4 blocks of 27.648 s)
    n_blocks = 4
    block_len = n_total // n_blocks
    n_fft_blk = 1 << int(np.ceil(np.log2(block_len * 8)))
    freqs_blk = np.fft.fftshift(np.fft.fftfreq(n_fft_blk, d=1.0 / FS_HZ))
    window_blk = np.hanning(block_len)
    search_mask = np.abs(freqs_blk) <= 6.0  # +/- 6 Hz around nominal carrier

    t_centers = np.empty(n_blocks, dtype=float)
    f_peaks = np.empty(n_blocks, dtype=float)
    for k in range(n_blocks):
        seg = z[k * block_len : (k + 1) * block_len]
        spec = np.fft.fftshift(np.fft.fft(seg * window_blk, n=n_fft_blk))
        f_peaks[k] = _parabolic_peak_freq(np.abs(spec) ** 2, freqs_blk, search_mask)
        t_centers[k] = 0.5 * (t[k * block_len] + t[(k + 1) * block_len - 1])

    # Linear fit: f(t) = slope * (t - t_mid) + f_mid
    t_mid = float(np.mean(t_centers))
    dt = t_centers - t_mid
    slope_hz_per_s = float(np.sum(dt * (f_peaks - np.mean(f_peaks))) / np.sum(dt**2))
    f_mid = float(np.mean(f_peaks))
    drift_hz_min = slope_hz_per_s * 60.0

    # 2. De-drift & de-offset z(t)
    phase_corr = 2.0 * np.pi * (f_mid * (t - t_mid) + 0.5 * slope_hz_per_s * (t - t_mid) ** 2)
    z_corr = z * np.exp(-1j * phase_corr)

    # 3. Symbol-rate matched filter (162 symbols, coherent over each T_s = 0.6827 s)
    z_sym = z_corr.reshape(WSPR_N_SYMBOLS, SAMPLES_PER_SYMBOL).mean(axis=1)
    p_sig_plus_noise = float(np.mean(np.abs(z_sym) ** 2))

    # Estimate noise PSD from out-of-band FFT bins (|f| in [12, 30] Hz) of z_corr
    if true_noise_psd is not None:
        n0 = true_noise_psd
    else:
        spec_full = np.fft.fft(z_corr)
        freqs_full = np.fft.fftfreq(n_total, d=1.0 / FS_HZ)
        oob_mask = (np.abs(freqs_full) >= 12.0) & (np.abs(freqs_full) <= 30.0)
        # Parseval: E[|X[k]|^2] = N * N_0 * fs  =>  N_0 = mean(|X[k]|^2) / (N * fs)
        n0 = float(np.mean(np.abs(spec_full[oob_mask]) ** 2) / (n_total * FS_HZ))

    # Noise power inside symbol matched filter (bandwidth = 1 / T_s = WSPR_DF_HZ)
    p_noise_in_sym = n0 * WSPR_DF_HZ
    p_sig = max(p_sig_plus_noise - p_noise_in_sym, 1e-12)
    snr_2500_db = float(10.0 * np.log10(p_sig / max(n0 * WSPR_REF_BW_HZ, 1e-30)))
    return snr_2500_db, drift_hz_min


def simulate_wspr_trial(
    rng: np.random.Generator,
    rho_peak: float,
    snr_2500_db: float = -10.0,
    doppler_spread_hz: float = 0.15,
    base_drift_hz_min: float = 0.0,
    aircraft_mode: str = "forward_fresnel",
    v_perp_mps: float = 250.0,
    r_f1_m: float = 2000.0,
    bistatic_doppler_hz: float = 0.0,
    t_cross_s: float | None = None,
    d_perp_m: float = 0.0,
) -> WsprTrialResult:
    """Run one paired (direct vs direct+aircraft) 110.6 s WSPR-2 baseband trial."""
    t, s0 = generate_wspr_waveform(rng)
    n_total = len(t)
    t_mid = 0.5 * WSPR_T_FRAME_S

    h_d = generate_watterson_fading(rng, n_total, doppler_spread_hz)
    drift_phase = np.pi * (base_drift_hz_min / 60.0) * (t - t_mid) ** 2
    y_direct = h_d * np.exp(1j * drift_phase) * s0

    # Complex AWGN calibrated so E[|y_direct|^2] / (N0 * 2500 Hz) = 10^(snr_2500_db/10)
    snr_lin = 10.0 ** (snr_2500_db / 10.0)
    n0 = 1.0 / (snr_lin * WSPR_REF_BW_HZ)
    noise_var = n0 * FS_HZ
    noise = np.sqrt(noise_var / 2.0) * (
        rng.standard_normal(n_total) + 1j * rng.standard_normal(n_total)
    )

    if rho_peak <= 0.0:
        y_ac = np.zeros(n_total, dtype=np.complex128)
        dilution = 0.0
    elif aircraft_mode == "static_injection":
        # Pure coherent in-phase static injection (for Gate I3 calibration)
        y_ac = rho_peak * y_direct
        dilution = 1.0
    elif aircraft_mode == "forward_fresnel":
        t0 = float(rng.uniform(0.1 * WSPR_T_FRAME_S, 0.9 * WSPR_T_FRAME_S)) if t_cross_s is None else t_cross_s
        phi0 = float(rng.uniform(0.0, 2.0 * np.pi))
        # Exact Fresnel phase across the 1st Fresnel zone
        phi_ac = phi0 - np.pi * (d_perp_m**2 + (v_perp_mps * (t - t0)) ** 2) / (r_f1_m**2)
        ac_mod = rho_peak * np.exp(1j * phi_ac)
        y_ac = ac_mod * y_direct
        dilution = float(abs(np.mean(np.exp(1j * phi_ac))))
    elif aircraft_mode == "general_bistatic":
        phi0 = float(rng.uniform(0.0, 2.0 * np.pi))
        h_s = generate_watterson_fading(rng, n_total, doppler_spread_hz)
        ac_mod = rho_peak * h_s * np.exp(1j * (phi0 + 2.0 * np.pi * bistatic_doppler_hz * t))
        y_ac = ac_mod * np.exp(1j * drift_phase) * s0
        dilution = float(abs(np.mean(np.exp(1j * 2.0 * np.pi * bistatic_doppler_hz * t))))
    else:
        raise ValueError(f"Unknown aircraft_mode: {aircraft_mode}")

    snr_dir, drift_dir = estimate_wspr_snr_and_drift(y_direct + noise, s0, t)
    snr_tot, drift_tot = estimate_wspr_snr_and_drift(y_direct + y_ac + noise, s0, t)

    return WsprTrialResult(
        snr_direct_db=snr_dir,
        snr_total_db=snr_tot,
        delta_snr_db=snr_tot - snr_dir,
        drift_direct_hz_min=drift_dir,
        drift_total_hz_min=drift_tot,
        delta_drift_hz_min=drift_tot - drift_dir,
        rho_peak=rho_peak,
        coherent_dilution=dilution,
    )


def run_wspr_baseband_swarm(
    n_signal_trials: int = 4000,
    n_null_trials: int = 4000,
    seed: int = 20261214,
    scenario: str = "mixed_physical",
) -> dict[str, dict[str, float] | np.ndarray]:
    """Run >=3,000 synthetic aircraft-crossing trials + >=3,000 quiet-ionosphere null trials.

    Scenarios:
      - 'mixed_physical': 50% general bistatic + 25% mid-link forward scatter
        + 25% near-terminal ray-piercing forward scatter (all physical B777-200ER).
      - 'near_terminal_worst_case': 100% near-terminal forward scatter (best case for detection).
    """
    rng = np.random.default_rng(seed)
    freqs = np.array([WSPR_FREQS_HZ[7], WSPR_FREQS_HZ[10], WSPR_FREQS_HZ[14]])

    # 1. Aircraft-crossing trials
    sig_delta_snr = np.empty(n_signal_trials, dtype=float)
    sig_delta_drift = np.empty(n_signal_trials, dtype=float)
    sig_rho_peak = np.empty(n_signal_trials, dtype=float)
    sig_dilution = np.empty(n_signal_trials, dtype=float)
    sig_dist_m = np.empty(n_signal_trials, dtype=float)

    for i in range(n_signal_trials):
        freq_hz = float(rng.choice(freqs))
        lam = wavelength_m(freq_hz)
        dist_m = float(10.0 ** rng.uniform(np.log10(1_000_000.0), np.log10(10_000_000.0)))
        h_ion = float(rng.uniform(250_000.0, 350_000.0))
        v_ac = float(rng.uniform(220.0, 270.0))
        snr_0 = float(rng.uniform(-22.0, 5.0))
        doppler_spread = float(rng.uniform(0.05, 0.40))
        geom = skywave_hop_geometry(dist_m, h_ion_m=h_ion, h_ac_m=10_000.0)
        sig_dist_m[i] = dist_m

        if scenario == "near_terminal_worst_case":
            submode = "forward_near"
        else:
            u_mode = rng.random()
            if u_mode < 0.50:
                submode = "general"
            elif u_mode < 0.75:
                submode = "forward_mid"
            else:
                submode = "forward_near"

        if submode == "general":
            u = float(rng.uniform(0.05, 0.95))
            sigma_b = float(10.0 ** rng.uniform(2.0, 4.0))
            r1, _ = leg_slant_range_m(u * dist_m, h_ac_m=10_000.0, h_ion_m=h_ion)
            r2, _ = leg_slant_range_m((1.0 - u) * dist_m, h_ac_m=10_000.0, h_ion_m=h_ion)
            rho = bistatic_field_ratio(sigma_b, r1, r2, geom.direct_slant_m)
            f_d = float(rng.uniform(-2.0 * v_ac / lam, 2.0 * v_ac / lam))
            res = simulate_wspr_trial(
                rng,
                rho_peak=rho,
                snr_2500_db=snr_0,
                doppler_spread_hz=doppler_spread,
                aircraft_mode="general_bistatic",
                bistatic_doppler_hz=f_d,
            )
        elif submode == "forward_mid":
            u = float(rng.uniform(0.10, 0.90))
            area = float(rng.uniform(200.0, 800.0))
            r1 = u * geom.direct_slant_m
            r2 = (1.0 - u) * geom.direct_slant_m
            rho = fresnel_forward_scatter_field_ratio(area, r1, r2, freq_hz)
            r_f1 = first_fresnel_radius_m(r1, r2, freq_hz)
            alpha = float(rng.uniform(0.0, 0.5 * np.pi))
            v_perp = max(v_ac * np.sin(alpha), 1.0)
            res = simulate_wspr_trial(
                rng,
                rho_peak=rho,
                snr_2500_db=snr_0,
                doppler_spread_hz=doppler_spread,
                aircraft_mode="forward_fresnel",
                v_perp_mps=v_perp,
                r_f1_m=r_f1,
            )
        else:  # forward_near
            area = float(rng.uniform(200.0, 800.0))
            r1 = geom.ray_pierce_slant_m
            r2 = max(geom.direct_slant_m - r1, 1.0)
            rho = fresnel_forward_scatter_field_ratio(area, r1, r2, freq_hz)
            r_f1 = first_fresnel_radius_m(r1, r2, freq_hz)
            alpha = float(rng.uniform(0.0, 0.5 * np.pi))
            v_perp = max(v_ac * np.sin(alpha), 1.0)
            res = simulate_wspr_trial(
                rng,
                rho_peak=rho,
                snr_2500_db=snr_0,
                doppler_spread_hz=doppler_spread,
                aircraft_mode="forward_fresnel",
                v_perp_mps=v_perp,
                r_f1_m=r_f1,
            )

        sig_delta_snr[i] = res.delta_snr_db
        sig_delta_drift[i] = res.delta_drift_hz_min
        sig_rho_peak[i] = res.rho_peak
        sig_dilution[i] = res.coherent_dilution

    # 2. Quiet-ionosphere null trials (independent consecutive 2-min frames, zero aircraft)
    null_delta_snr = np.empty(n_null_trials, dtype=float)
    null_delta_drift = np.empty(n_null_trials, dtype=float)

    for i in range(n_null_trials):
        snr_0 = float(rng.uniform(-22.0, 5.0))
        doppler_spread = float(rng.uniform(0.05, 0.40))
        # Consecutive 2-minute quiet-ionosphere frames (independent fading + AWGN realizations)
        r1 = simulate_wspr_trial(rng, rho_peak=0.0, snr_2500_db=snr_0, doppler_spread_hz=doppler_spread)
        r2 = simulate_wspr_trial(rng, rho_peak=0.0, snr_2500_db=snr_0, doppler_spread_hz=doppler_spread)
        null_delta_snr[i] = r2.snr_direct_db - r1.snr_direct_db
        null_delta_drift[i] = r2.drift_direct_hz_min - r1.drift_direct_hz_min

    # Compute exact summary metrics
    abs_sig_snr = np.abs(sig_delta_snr)
    abs_sig_drift = np.abs(sig_delta_drift)
    abs_null_snr = np.abs(null_delta_snr)
    abs_null_drift = np.abs(null_delta_drift)

    # Neyman-Pearson thresholds from null distribution at P_FA = 1e-2 and 1e-3
    thr_snr_1e2 = float(np.percentile(abs_null_snr, 99.0))
    thr_snr_1e3 = float(np.percentile(abs_null_snr, 99.9))
    thr_drift_1e2 = float(np.percentile(abs_null_drift, 99.0))
    thr_drift_1e3 = float(np.percentile(abs_null_drift, 99.9))

    # Realistic observed delta = null_fading + aircraft_perturbation
    # (paired using recycled null draws)
    n_pair = min(n_signal_trials, n_null_trials)
    obs_snr = np.abs(null_delta_snr[:n_pair] + sig_delta_snr[:n_pair])
    obs_drift = np.abs(null_delta_drift[:n_pair] + sig_delta_drift[:n_pair])

    summary = {
        "n_signal_trials": float(n_signal_trials),
        "n_null_trials": float(n_null_trials),
        "sig_abs_delta_snr_median_db": float(np.median(abs_sig_snr)),
        "sig_abs_delta_snr_p95_db": float(np.percentile(abs_sig_snr, 95)),
        "sig_abs_delta_snr_max_db": float(np.max(abs_sig_snr)),
        "sig_frac_ge_1db": float(np.mean(abs_sig_snr >= 1.0)),
        "sig_abs_delta_drift_median_hz_min": float(np.median(abs_sig_drift)),
        "sig_abs_delta_drift_p95_hz_min": float(np.percentile(abs_sig_drift, 95)),
        "sig_abs_delta_drift_max_hz_min": float(np.max(abs_sig_drift)),
        "sig_frac_ge_1hz_min": float(np.mean(abs_sig_drift >= 1.0)),
        "sig_dilution_median": float(np.median(sig_dilution)),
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
    }
    return {
        "sig_delta_snr": sig_delta_snr,
        "sig_delta_drift": sig_delta_drift,
        "sig_rho_peak": sig_rho_peak,
        "sig_dilution": sig_dilution,
        "sig_dist_m": sig_dist_m,
        "null_delta_snr": null_delta_snr,
        "null_delta_drift": null_delta_drift,
        "summary": summary,
    }
