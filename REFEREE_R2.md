# REFEREE_R2.md — Scoped Verification Pass

**Target Repo:** `mh370-wspr-physics-bound-2026` (development lane `mh370_wspr_physics_null`)  
**Audited Commit:** `ca2f862d62b89b7f9c8e6909f325f666a5159470` (`ca2f862`, building on `4233480`)  
**Audit Date (UTC):** `2026-12-13`  
**Status Note:** SOCIAL EMBARGO (strictly private; no external/social release).

## VERDICT: ACCEPT

---

## 1. R1 Findings Resolution Check

| R1 Item | Status | Verification Evidence |
|---|---|---|
| **Finding 1 (Stale Model C cache + `GRIEF.md` Attack 5)** | **RESOLVED** | `build_wspr_quiet_query` + `resolve_query_cache_path` now key cache filenames by SHA-256 of the exact SQL query (`wspr_quiet_20250215_6bf8b2243463.json`, `wspr_quiet_20250315_54b1b83fb445.json`), plus deterministic `ORDER BY ..., snr, drift` tie-breaker (`ca2f862`). Both windows are cleanly fetched under identical `modulo(cityHash64(tx_sign, rx_sign), 50) = 0` (`2025-02-15`: 45,178 raw spots, 3,404 unique links; `2025-03-15`: 51,672 raw spots, 3,647 unique links). Independent recomputation of `analyze_wspr_links` matches `results/summary.json` bit-for-bit (`max_diff = 0.000e+00`): `1,529` links, `14,274` consecutive steps, $\sigma(\Delta\text{SNR}) = 3.6935\,\text{dB}$, $P(|\Delta\text{SNR}| \ge 1\,\text{dB}) = 85.78\%$. Permanent offline regression test `test_regression_query_keyed_cache_invalidation` added in `tests/test_regressions.py`. `GRIEF.md` Attack 5 and `STATUS.md` transparently disclose the R1 cache fix and post-freeze query amendment. |
| **Finding 2 (Bare `pytest` hygiene)** | **RESOLVED** | Added `pyproject.toml` (`pythonpath = ["."]`, `testpaths = ["tests"]`). Bare `.venv/bin/pytest -v` passes **13/13** in `4.81s` with zero collection errors. |
| **Finding 3 (Non-blocking statistical notes)** | **ADDRESSED** | `GRIEF.md` Attack 5 discloses the integer-dB / integer-Hz tie-boundary effect (`P_D = 0.00995` at `τ = 12 dB`, `0.00109` at `τ = 19 dB`); `ASSUMPTIONS.md` explicitly labels `60.4–83.8 dB` as the single-trial detection-SNR deficit $20\log_{10}(\sigma / \Delta\text{SNR})$. |

---

## 2. Final Sign-Off

All pre-registered gates (`I1–I5`), first-principles EM/Babinet/Fresnel and 110.6 s WSPR-2 baseband derivations, empirical quiet-day WSPR provenance, permanent regression tests, and fresh-clone reproducibility criteria are satisfied at commit `ca2f862`.

**Final Verdict:** **`VERDICT: ACCEPT`** (under SOCIAL EMBARGO).
