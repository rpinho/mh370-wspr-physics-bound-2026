# REFEREE_R1.md — Independent CLEAN_ROOM Audit

**Target Repo:** `mh370-wspr-physics-bound-2026` (development lane `mh370_wspr_physics_null`)  
**Audited Commit:** `8ec04a27af85369889bf3e0b4e32e8bd9040eb5b` (`8ec04a2`)  
**Audit Date (UTC):** `2026-12-13`  
**Status Note:** SOCIAL EMBARGO (strictly private; no external/social release).

## VERDICT: MINOR REVISION

---

## 1. Executive Summary

The **first-principles electromagnetic, bistatic-radar, Babinet/Fresnel-Kirchhoff, and 110.6 s WSPR-2 baseband physics are completely sound**, with zero equation bugs, zero circularity, and bit-for-bit deterministic reproducibility on Models A and B. The headline physical conclusion — that a Boeing 777-200ER at $10\,\text{km}$ cruise altitude cannot perturb $7/10/14\,\text{MHz}$ skywave WSPR SNR by $\ge 1\,\text{dB}$ or drift by $\ge 1\,\text{Hz/min}$ across $1{,}000\text{--}10{,}000\,\text{km}$ links — survives every mathematical and physical attack.

However, this audit uncovered **two concrete reproducibility/hygiene defects** that prevent an immediate `ACCEPT`:
1. **Stale Cache Mismatch in Model C + Factual Error in `GRIEF.md` Attack 5 (Reproducibility Blocker):** `data/wspr_quiet_20250215.json` is a stale cache file from the *pre-rewrite* `ORDER BY count() DESC LIMIT 250` per-band query (`250 / 250 / 250` unique links across 7/10/14 MHz = `750` links, `158,064` consecutive steps), whereas `data/wspr_quiet_20250315.json` was fetched with the committed `modulo(cityHash64(tx_sign, rx_sign), 50) = 0` query (`3,647` raw links, `939` with $\ge 15$ spots, `6,735` consecutive steps). Because `data/` is `.gitignore`d, a fresh clone with `--include-empirical` **cannot reproduce** the reported `164,799` steps, `1,680` links, or $\sigma = 4.052\,\text{dB}$. Moreover, `GRIEF.md` Attack 5 misattributes this $23\times$ step-count asymmetry to the `mod 50 = 0` hash capturing more high-duty-cycle beacons on `2025-02-15`.
2. **Bare `pytest` Hygiene Failure:** Running bare `.venv/bin/pytest` fails during collection with 2 `ModuleNotFoundError`s (`No module named 'src'`, `No module named 'scripts'`) due to missing `pyproject.toml` / `pytest.ini` (`pythonpath = ["."]`). Only `.venv/bin/python -m pytest` passes (12/12).

Neither defect alters the physics conclusion (the clean `2025-03-15` `mod 50 = 0` window alone gives $\sigma(\Delta\text{SNR}) = 3.566\,\text{dB}$ and $P(|\Delta\text{SNR}| \ge 1\,\text{dB}) = 84.31\%$, still $>1{,}000\times$ above mid-link aircraft scatter). Both fixes are fast and surgical.

---

## 2. Independent Verification of Equations & Headline Numbers

### 2.1 Pre-Registration & Git Audit
- `ee47da9` committed `FREEZE.md` before code (`bbc5e61`) and before empirical fetch (`6ccbcb4`).
- All 5 pre-registered synthetic injection & null gates (`I1–I5`) pass under `.venv/bin/python -m pytest -v` (`12 passed in 4.34s`).
- Post-freeze edit to `src/model_c_empirical_wspr.py` in `6ccbcb4` replaced `ORDER BY count() DESC LIMIT 250` with `modulo(cityHash64(tx_sign, rx_sign), 50) = 0`. This change is scientifically cleaner (avoids top-beacon selection bias) and left all statistical estimators untouched, but was not accompanied by cache invalidation for `2025-02-15` or an explicit amendment note in `STATUS.md`.

### 2.2 EM, Bistatic, Babinet/Fresnel & Skywave Geometry (`src/model_a_bistatic.py`)
Every equation was independently derived and checked:
- **Spherical-Earth multi-hop geometry (`skywave_hop_geometry`):** Half-hop central angle $\psi_{\max} = \arccos\!\left(\frac{R_e}{R_e + h_{\text{ion}}}\cos\theta_{\min}\right) - \theta_{\min}$, slant path $s_{\text{half}}$ via spherical law of cosines, elevation $\arctan2(r_{\text{ion}}\cos\psi - R_e,\, r_{\text{ion}}\sin\psi)$, and ray-piercing slant range to $h_{\text{ac}}$ via quadratic law of cosines are all **exact**.
- **Bistatic radar & Babinet/Fresnel identity:**
  $$\frac{P_s}{P_d} = \frac{\sigma_b R_d^2}{4\pi R_1^2 R_2^2}, \qquad \sigma_{\text{FS}} = \frac{4\pi A^2}{\lambda^2} \implies \left|\frac{E_s}{E_d}\right| = \frac{A}{\lambda \frac{R_1 R_2}{R_1 + R_2}} = \frac{A}{r_{F1}^2}$$
  Verified to $< 10^{-10}$ relative error (`Gate I1`). Note that right on the ray ($x=0$), the Fresnel-Kirchhoff forward-scattered field is in quadrature ($-i A / r_{F1}^2$), so `max_coherent_snr_perturbation_db(rho) = 20*log10(1 + rho)` is a **valid conservative upper bound** (realized on the first constructive Fresnel ring).
- **Independent recomputation of Model A (12,000 trials):** Bit-for-bit identical (`max_diff = 0.000e+00`) across all 3 modes:
  - `general_bistatic` (4,000 trials): median `1.183e-4 dB`, max `3.844e-3 dB`, $P(\ge 1\,\text{dB}) = 0.0$.
  - `forward_scatter_midlink` (4,000 trials): median `2.393e-4 dB`, max `3.542e-3 dB`, $P(\ge 1\,\text{dB}) = 0.0$.
  - `forward_scatter_near_terminal` (4,000 trials): median `2.465e-3 dB`, max `0.01614 dB`, $P(\ge 1\,\text{dB}) = 0.0$.
- **Required RCS for $1\,\text{dB}$ mid-link perturbation (`results/assumptions_checks.json`):** Independently verified to $< 10^{-12}$ relative error across $1{,}000\text{--}10{,}000\,\text{km}$: `1.645e10 m²` (1,000 km) to `1.288e12 m²` (10,000 km).
- **Overhead $10\,\text{km}$ edge case ($A = 800\,\text{m}^2$, 14 MHz):** Verified `0.03277 dB` (`< 0.035 dB`).

### 2.3 Coherent 110.6 s WSPR-2 Baseband (`src/model_b_wspr_coherent.py`)
- Exact WSPR-2 waveform parameters ($162$ symbols, $T_s = 8192/12000\,\text{s}$, $T_{\text{frame}} = 110.592\,\text{s}$, $\Delta f = 1.46484375\,\text{Hz}$, $B_{\text{ref}} = 2500\,\text{Hz}$).
- Exact Parseval out-of-band noise PSD normalization (`mean(|X[k]|^2) / (N * FS_HZ)`) and symbol matched-filter noise subtraction (`n0 * WSPR_DF_HZ`).
- Exact Fresnel quadratic phase $\phi_{\text{ac}}(t) = \phi_0 - \pi (d_\perp^2 + v_\perp^2 (t - t_0)^2) / r_{F1}^2$; stationary-phase dilution $r_{F1} / (v_\perp T)$ matches simulated `0.03454` (near-terminal, theory `0.03500`) and `0.12506` (mid-link, theory `0.12086`).
- Parallel-to-ray flight counterexample ($v_\perp = 0$) correctly yields `coherent_dilution = 1.000` (zero dilution) while remaining bounded at `0.00464 dB` near-terminal and `0.000389 dB` mid-link.
- Worker-count determinism (`workers=1` vs `workers=2`) verified via `test_regression_model_b_worker_count_determinism`.

### 2.4 Empirical Quiet-Day WSPR Baseline (`src/model_c_empirical_wspr.py`)
- Recomputing `analyze_wspr_links` on the locally cached JSONs reproduces `summary.json` to machine precision (`max_diff = 5.55e-17`): `1,680` links, `164,799` consecutive steps, $\sigma(\Delta\text{SNR}) = 4.0519\,\text{dB}$, $P(|\Delta\text{SNR}| \ge 1\,\text{dB}) = 86.54\%$.
- **HOWEVER**, inspecting the cached files directly exposed the stale-cache defect documented in Section 3.1.

---

## 3. Detailed Findings

### Finding 1 [MAJOR — Reproducibility & Provenance]: Stale `wspr_quiet_20250215.json` Cache & Misdiagnosis in `GRIEF.md`
- **Evidence:**
  - `data/wspr_quiet_20250215.json` (timestamp `11:46`, before commit `6ccbcb4`) contains **exact `250` unique links on 7 MHz, `250` on 10 MHz, and `250` on 14 MHz (`750` total)** — the exact signature of the superseded `ORDER BY count() DESC LIMIT 250` query from commit `bbc5e61`.
  - `data/wspr_quiet_20250315.json` (timestamp `11:51`, after the query rewrite) contains `3,647` raw links (`939` with $\ge 15$ spots) from the committed `modulo(cityHash64(tx_sign, rx_sign), 50) = 0` query.
  - Because `fetch_wspr_quiet_window()` blindly trusts `cache_path.exists()` without validating query parameters, `2025-02-15` was never re-fetched.
  - Consequently: (a) `results/summary.json` mixes two incompatible sampling schemes (`top-250 busiest links/band` on Feb 15 vs `unbiased 2% hash` on Mar 15); (b) a clean fresh-clone rerun with `--include-empirical` will **not** reproduce `164,799` steps or `σ = 4.052 dB`; and (c) `GRIEF.md` Attack 5's explanation ("the `mod 50 = 0` link hash captured more high-duty-cycle 2-minute continuous beacons" on `2025-02-15`) is factually incorrect.
- **Required Fix:**
  1. Include query parameters (or a hash of the SQL query) in the cache filename/metadata so query changes automatically invalidate stale caches.
  2. Delete `data/wspr_quiet_20250215.json`, re-fetch both windows cleanly under the committed `modulo(cityHash64(tx_sign, rx_sign), 50) = 0` query, re-run Model C, and update `results/summary.json`, `STATUS.md`, `ASSUMPTIONS.md`, and `GRIEF.md` Attack 5 (and log the post-freeze fetch-query amendment cleanly).
  3. Add a permanent pytest regression test in `tests/test_regressions.py` ensuring `fetch_wspr_quiet_window` invalidates/separates caches when `link_hash_mod` or query parameters change.

### Finding 2 [MINOR — Test Hygiene]: Bare `pytest` Fails Collection
- **Evidence:** Running `.venv/bin/pytest -v` in repo root exits with code `2` (`ModuleNotFoundError: No module named 'src'` in `tests/test_gates_and_physics.py:8` and `No module named 'scripts'` in `tests/test_regressions.py:8`).
- **Required Fix:** Add `pyproject.toml` (or `pytest.ini`) with:
  ```toml
  [tool.pytest.ini_options]
  pythonpath = ["."]
  testpaths = ["tests"]
  ```
  and verify bare `.venv/bin/pytest -v` passes `12/12` (plus the new cache regression test).

### Finding 3 [OBSERVATION — Non-Blocking Statistical Notes]
- **Discrete integer-dB tie boundary in `compute_empirical_detectability`:** Because `wspr.live` SNR is quantized to 1 dB integers (`thr = 14.0 dB` at $P_{FA} = 10^{-2}$), adding any infinitesimal symmetric perturbation $\pm\epsilon$ moves half of the discrete atom at `|ΔSNR| = 14` to `14 - ε < 14`, lowering `pd_pfa_1e-2` from `0.010` to `0.00905`. This is benign and does not affect the null conclusion, but is worth a 1-sentence disclosure.
- **"61–85 dB" framing in `ASSUMPTIONS.md`:** `20*log10(4.052 / 3.54e-3) = 61.17 dB` and `20*log10(4.052 / 2.39e-4) = 84.58 dB` express the single-trial detection-power deficit $10\log_{10}((\Delta\text{SNR}/\sigma)^2)$ (consistent with the $N_{\text{links}} \propto (\sigma/\Delta\text{SNR})^2$ scaling in `GRIEF.md` Attack 3). Explicitly labeling this as "detection-SNR deficit ($20\log_{10}(\sigma/\Delta\text{SNR})$)" avoids any ambiguity about taking dB of a ratio of dB quantities.
- **Model B threshold reuse:** `thr_snr_1e2` and `obs_snr` share the same `null_delta_snr` vector (common-random-numbers pairing). Benign (actually reduces variance on $P_D - P_{FA}$), noted for completeness.

---

## 4. Re-Audit Acceptance Criteria
This lane will convert immediately to **`VERDICT: ACCEPT`** upon:
1. Fixing Finding 1 (query-keyed cache, clean re-fetch of `2025-02-15` under `mod 50 = 0`, updated `summary.json` / `STATUS.md` / `ASSUMPTIONS.md` / `GRIEF.md`, plus regression test) and verifying fresh-clone Model C reproducibility.
2. Fixing Finding 2 (`pyproject.toml` with `pythonpath = ["."]`) so bare `.venv/bin/pytest` passes cleanly.
