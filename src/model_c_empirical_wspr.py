"""Model C: Empirical quiet-ionosphere WSPR SNR/drift autocorrelation & anomaly baseline.

Provides both:
  1. Synthetic AR(1) + planted-anomaly generator for pre-unblinding Gate I5 validation.
  2. Public ClickHouse client for db2.wspr.live (fetched ONLY after FREEZE.md commit
     and passing all synthetic injection/null gates).
"""

from __future__ import annotations

from collections import defaultdict
import hashlib
import json
from pathlib import Path
from typing import Any
import numpy as np
import requests


WSPR_LIVE_URL = "https://db2.wspr.live/"


def generate_synthetic_ar1_wspr(
    rng: np.random.Generator,
    n_links: int = 80,
    n_steps: int = 60,
    phi_snr: float = 0.70,
    innov_snr_db: float = 2.0,
    phi_drift: float = 0.30,
    innov_drift_hz_min: float = 0.6,
    planted_snr_jump_db: float = 0.0,
    planted_drift_jump_hz_min: float = 0.0,
    n_planted_links: int = 0,
) -> tuple[list[dict[str, Any]], set[tuple[str, int]]]:
    """Generate synthetic 2-minute WSPR link time series with optional planted anomalies."""
    spots: list[dict[str, Any]] = []
    planted_keys: set[tuple[str, int]] = set()
    bands = [7, 10, 14]
    base_ts = 1_739_577_600  # 2025-02-15T00:00:00Z

    for link_idx in range(n_links):
        tx = f"SYN_TX{link_idx:03d}"
        rx = f"SYN_RX{link_idx:03d}"
        band = int(bands[link_idx % len(bands)])
        dist = float(rng.uniform(1000.0, 10000.0))
        mean_snr = float(rng.uniform(-22.0, 0.0))

        snr_series = np.empty(n_steps, dtype=float)
        drift_series = np.empty(n_steps, dtype=float)
        snr_series[0] = mean_snr + rng.normal(0.0, innov_snr_db / np.sqrt(1.0 - phi_snr**2))
        drift_series[0] = rng.normal(0.0, innov_drift_hz_min / np.sqrt(1.0 - phi_drift**2))

        for t in range(1, n_steps):
            snr_series[t] = (
                mean_snr
                + phi_snr * (snr_series[t - 1] - mean_snr)
                + rng.normal(0.0, innov_snr_db)
            )
            drift_series[t] = phi_drift * drift_series[t - 1] + rng.normal(0.0, innov_drift_hz_min)

        if link_idx < n_planted_links:
            t_inj = n_steps // 2
            snr_series[t_inj] += planted_snr_jump_db
            drift_series[t_inj] += planted_drift_jump_hz_min
            planted_keys.add((f"{tx}|{rx}|{band}", base_ts + t_inj * 120))

        for t in range(n_steps):
            spots.append(
                {
                    "ts": base_ts + t * 120,
                    "tx_sign": tx,
                    "rx_sign": rx,
                    "band": band,
                    "distance": dist,
                    "snr": float(np.round(snr_series[t], 1)),
                    "drift": float(np.round(drift_series[t], 1)),
                }
            )
    return spots, planted_keys


def build_wspr_quiet_query(
    start_utc: str,
    end_utc: str,
    bands: tuple[int, ...] = (7, 10, 14),
    min_dist_km: int = 1000,
    max_dist_km: int = 10000,
    link_hash_mod: int = 50,
) -> str:
    """Build deterministic ClickHouse SQL query for unbiased full-24h link-hashed WSPR spots."""
    band_csv = ",".join(str(b) for b in bands)
    return f"""
    SELECT
        toUnixTimestamp(time) AS ts,
        tx_sign,
        rx_sign,
        band,
        distance,
        snr,
        drift
    FROM wspr.rx
    WHERE time >= '{start_utc}' AND time < '{end_utc}'
      AND band IN ({band_csv})
      AND distance >= {min_dist_km} AND distance <= {max_dist_km}
      AND modulo(cityHash64(tx_sign, rx_sign), {link_hash_mod}) = 0
    ORDER BY tx_sign, rx_sign, band, ts, snr, drift
    FORMAT JSONCompact
    """.strip()


def resolve_query_cache_path(cache_path: Path, query: str) -> Path:
    """Key cache filename by SHA-256 hash of exact SQL query to prevent stale-cache reuse."""
    qhash = hashlib.sha256(query.encode("utf-8")).hexdigest()[:12]
    return cache_path.with_name(f"{cache_path.stem}_{qhash}{cache_path.suffix}")


def fetch_wspr_quiet_window(
    start_utc: str,
    end_utc: str,
    bands: tuple[int, ...] = (7, 10, 14),
    min_dist_km: int = 1000,
    max_dist_km: int = 10000,
    link_hash_mod: int = 50,
    cache_path: Path | None = None,
    timeout_s: int = 60,
) -> list[dict[str, Any]]:
    """Fetch quiet-day WSPR spots from public db2.wspr.live ClickHouse API.

    Uses deterministic link-level hashing `modulo(cityHash64(tx_sign, rx_sign), link_hash_mod) = 0`
    and query-hash-keyed cache filenames so any SQL/parameter change automatically invalidates
    stale cache files.
    """
    query = build_wspr_quiet_query(
        start_utc=start_utc,
        end_utc=end_utc,
        bands=bands,
        min_dist_km=min_dist_km,
        max_dist_km=max_dist_km,
        link_hash_mod=link_hash_mod,
    )
    resolved_cache = resolve_query_cache_path(cache_path, query) if cache_path is not None else None
    if resolved_cache is not None and resolved_cache.exists():
        with resolved_cache.open("r", encoding="utf-8") as f:
            return json.load(f)

    resp = requests.get(WSPR_LIVE_URL, params={"query": query}, timeout=timeout_s)
    resp.raise_for_status()
    payload = resp.json()
    all_spots: list[dict[str, Any]] = []
    for row in payload.get("data", []):
        all_spots.append(
            {
                "ts": int(row[0]),
                "tx_sign": str(row[1]),
                "rx_sign": str(row[2]),
                "band": int(row[3]),
                "distance": float(row[4]),
                "snr": float(row[5]),
                "drift": float(row[6]),
            }
        )

    if resolved_cache is not None:
        resolved_cache.parent.mkdir(parents=True, exist_ok=True)
        with resolved_cache.open("w", encoding="utf-8") as f:
            json.dump(all_spots, f)
    return all_spots


def _autocorr_lag(x: np.ndarray, lag: int) -> float | None:
    if len(x) <= lag + 2:
        return None
    x0 = x[:-lag] - np.mean(x[:-lag])
    x1 = x[lag:] - np.mean(x[lag:])
    denom = float(np.sqrt(np.sum(x0**2) * np.sum(x1**2)))
    if denom <= 1e-12:
        return None
    return float(np.sum(x0 * x1) / denom)


def analyze_wspr_links(
    spots: list[dict[str, Any]],
    min_spots_per_link: int = 15,
) -> dict[str, Any]:
    """Compute consecutive-step SNR/drift distributions, autocorrelation, and z-scores."""
    by_link: dict[tuple[str, str, int], list[dict[str, Any]]] = defaultdict(list)
    for sp in spots:
        key = (sp["tx_sign"], sp["rx_sign"], int(sp["band"]))
        by_link[key].append(sp)

    delta_snr_all: list[float] = []
    delta_drift_all: list[float] = []
    raw_drift_all: list[float] = []
    step_dist_all: list[float] = []
    step_band_all: list[int] = []
    z_snr_records: list[tuple[str, int, float, float]] = []  # (link_id, ts, z_snr, z_drift)

    ac_snr = {1: [], 2: [], 5: []}
    ac_drift = {1: [], 2: [], 5: []}
    n_links_used = 0

    for (tx, rx, band), rows in by_link.items():
        if len(rows) < min_spots_per_link:
            continue
        rows.sort(key=lambda r: r["ts"])
        # Deduplicate identical timestamps per link
        dedup: list[dict[str, Any]] = []
        last_ts = -1
        for r in rows:
            if r["ts"] != last_ts:
                dedup.append(r)
                last_ts = r["ts"]
        if len(dedup) < min_spots_per_link:
            continue

        n_links_used += 1
        ts_arr = np.array([r["ts"] for r in dedup], dtype=int)
        snr_arr = np.array([r["snr"] for r in dedup], dtype=float)
        drift_arr = np.array([r["drift"] for r in dedup], dtype=float)
        dist_med = float(np.median([r["distance"] for r in dedup]))
        link_id = f"{tx}|{rx}|{band}"

        raw_drift_all.extend(drift_arr.tolist())

        # Consecutive 2-minute steps (110 to 130 s apart)
        dt = np.diff(ts_arr)
        consec_mask = (dt >= 110) & (dt <= 130)
        if np.any(consec_mask):
            dsnr = np.diff(snr_arr)[consec_mask]
            ddrift = np.diff(drift_arr)[consec_mask]
            delta_snr_all.extend(dsnr.tolist())
            delta_drift_all.extend(ddrift.tolist())
            step_dist_all.extend([dist_med] * len(dsnr))
            step_band_all.extend([band] * len(dsnr))

        # Autocorrelation on full link series
        for lag in (1, 2, 5):
            r_s = _autocorr_lag(snr_arr, lag)
            if r_s is not None:
                ac_snr[lag].append(r_s)
            r_d = _autocorr_lag(drift_arr, lag)
            if r_d is not None:
                ac_drift[lag].append(r_d)

        # Rolling +/- 30-min (1-hour total) leave-one-out baseline z-scores
        for idx in range(len(dedup)):
            t_cur = ts_arr[idx]
            bg_mask = (np.abs(ts_arr - t_cur) <= 1800) & (np.arange(len(dedup)) != idx)
            if int(np.sum(bg_mask)) >= 6:
                bg_snr = snr_arr[bg_mask]
                bg_drift = drift_arr[bg_mask]
                z_s = (snr_arr[idx] - float(np.mean(bg_snr))) / max(float(np.std(bg_snr, ddof=1)), 0.5)
                z_d = (drift_arr[idx] - float(np.mean(bg_drift))) / max(
                    float(np.std(bg_drift, ddof=1)), 0.25
                )
                z_snr_records.append((link_id, int(t_cur), float(z_s), float(z_d)))

    dsnr_np = np.array(delta_snr_all, dtype=float)
    ddrift_np = np.array(delta_drift_all, dtype=float)
    raw_drift_np = np.array(raw_drift_all, dtype=float)
    dist_np = np.array(step_dist_all, dtype=float)
    band_np = np.array(step_band_all, dtype=int)
    z_snr_np = np.array([r[2] for r in z_snr_records], dtype=float) if z_snr_records else np.array([])
    z_drift_np = np.array([r[3] for r in z_snr_records], dtype=float) if z_snr_records else np.array([])

    abs_dsnr = np.abs(dsnr_np)
    abs_ddrift = np.abs(ddrift_np)
    abs_raw_drift = np.abs(raw_drift_np)

    # Distance-binned summary
    dist_bins = [(1000, 2000), (2000, 4000), (4000, 7000), (7000, 10001)]
    by_distance: dict[str, dict[str, float]] = {}
    for lo, hi in dist_bins:
        m = (dist_np >= lo) & (dist_np < hi)
        if np.any(m):
            by_distance[f"{lo}-{min(hi, 10000)}km"] = {
                "n_steps": float(np.sum(m)),
                "delta_snr_std_db": float(np.std(dsnr_np[m])),
                "delta_snr_mad_db": float(np.median(np.abs(dsnr_np[m] - np.median(dsnr_np[m])))),
                "p_abs_dsnr_ge_1db": float(np.mean(abs_dsnr[m] >= 1.0)),
                "p_abs_dsnr_ge_3db": float(np.mean(abs_dsnr[m] >= 3.0)),
                "delta_drift_std_hz_min": float(np.std(ddrift_np[m])),
                "p_abs_ddrift_ge_1hz": float(np.mean(abs_ddrift[m] >= 1.0)),
            }

    # Band-binned summary
    by_band: dict[str, dict[str, float]] = {}
    for b in (7, 10, 14):
        m = band_np == b
        if np.any(m):
            by_band[f"{b}MHz"] = {
                "n_steps": float(np.sum(m)),
                "delta_snr_std_db": float(np.std(dsnr_np[m])),
                "p_abs_dsnr_ge_1db": float(np.mean(abs_dsnr[m] >= 1.0)),
                "p_abs_dsnr_ge_3db": float(np.mean(abs_dsnr[m] >= 3.0)),
                "delta_drift_std_hz_min": float(np.std(ddrift_np[m])),
                "p_abs_ddrift_ge_1hz": float(np.mean(abs_ddrift[m] >= 1.0)),
            }

    summary = {
        "n_links_used": float(n_links_used),
        "n_consec_steps": float(len(dsnr_np)),
        "n_zscore_points": float(len(z_snr_np)),
        "delta_snr_mean_db": float(np.mean(dsnr_np)) if len(dsnr_np) else 0.0,
        "delta_snr_std_db": float(np.std(dsnr_np)) if len(dsnr_np) else 0.0,
        "delta_snr_p95_abs_db": float(np.percentile(abs_dsnr, 95)) if len(abs_dsnr) else 0.0,
        "delta_snr_p99_abs_db": float(np.percentile(abs_dsnr, 99)) if len(abs_dsnr) else 0.0,
        "p_abs_dsnr_ge_1db": float(np.mean(abs_dsnr >= 1.0)) if len(abs_dsnr) else 0.0,
        "p_abs_dsnr_ge_2db": float(np.mean(abs_dsnr >= 2.0)) if len(abs_dsnr) else 0.0,
        "p_abs_dsnr_ge_3db": float(np.mean(abs_dsnr >= 3.0)) if len(abs_dsnr) else 0.0,
        "p_abs_dsnr_ge_5db": float(np.mean(abs_dsnr >= 5.0)) if len(abs_dsnr) else 0.0,
        "delta_drift_std_hz_min": float(np.std(ddrift_np)) if len(ddrift_np) else 0.0,
        "raw_drift_std_hz_min": float(np.std(raw_drift_np)) if len(raw_drift_np) else 0.0,
        "p_abs_raw_drift_ge_1hz": float(np.mean(abs_raw_drift >= 1.0)) if len(abs_raw_drift) else 0.0,
        "p_abs_raw_drift_ge_2hz": float(np.mean(abs_raw_drift >= 2.0)) if len(abs_raw_drift) else 0.0,
        "p_abs_ddrift_ge_1hz": float(np.mean(abs_ddrift >= 1.0)) if len(abs_ddrift) else 0.0,
        "p_abs_z_snr_ge_3": float(np.mean(np.abs(z_snr_np) >= 3.0)) if len(z_snr_np) else 0.0,
        "p_abs_z_drift_ge_3": float(np.mean(np.abs(z_drift_np) >= 3.0)) if len(z_drift_np) else 0.0,
        "autocorr_snr_lag1_median": float(np.median(ac_snr[1])) if ac_snr[1] else 0.0,
        "autocorr_snr_lag2_median": float(np.median(ac_snr[2])) if ac_snr[2] else 0.0,
        "autocorr_snr_lag5_median": float(np.median(ac_snr[5])) if ac_snr[5] else 0.0,
        "autocorr_drift_lag1_median": float(np.median(ac_drift[1])) if ac_drift[1] else 0.0,
    }
    return {
        "summary": summary,
        "by_distance": by_distance,
        "by_band": by_band,
        "delta_snr": dsnr_np,
        "delta_drift": ddrift_np,
        "step_dist": dist_np,
        "z_records": z_snr_records,
    }


def compute_empirical_detectability(
    bg_delta: np.ndarray,
    perturbation_abs: float,
    pfa_list: tuple[float, ...] = (1e-2, 1e-3),
) -> dict[str, float]:
    """Neyman-Pearson detection probability of a fixed perturbation against empirical background."""
    abs_bg = np.abs(bg_delta)
    out: dict[str, float] = {}
    for pfa in pfa_list:
        thr = float(np.percentile(abs_bg, 100.0 * (1.0 - pfa)))
        # Symmetric perturbation (+ or - with equal probability)
        pd_pos = float(np.mean(np.abs(bg_delta + perturbation_abs) >= thr))
        pd_neg = float(np.mean(np.abs(bg_delta - perturbation_abs) >= thr))
        key = f"pfa_{pfa:.0e}".replace("-0", "-")
        out[f"thr_{key}"] = thr
        out[f"pd_{key}"] = 0.5 * (pd_pos + pd_neg)
    return out
