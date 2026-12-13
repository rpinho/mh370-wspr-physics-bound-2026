# MH370 WSPR Physics Null Bound

**First-Principles Electromagnetic, Coherent WSPR-2 Baseband, and Empirical Quiet-Ionosphere Bounds on Commercial Aircraft Detectability in Long-Range HF WSPR Links**

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25162380.svg)](https://doi.org/10.5281/zenodo.25162380)

## Summary

This repository establishes quantitative, reproducible physical and statistical bounds on whether a commercial widebody aircraft (Boeing 777-200ER at $10\,\text{km}$ cruise altitude, bistatic RCS $\sigma_b \in [10^2, 10^4]\,\text{m}^2$, projected area $A \in [200, 800]\,\text{m}^2$, speed $v \in [220, 270]\,\text{m/s}$) can measurably perturb $7, 10,$ or $14\,\text{MHz}$ Weak Signal Propagation Reporter (WSPR-2) skywave links across $1{,}000\text{--}10{,}000\,\text{km}$ by $|\Delta\text{SNR}| \ge 1\,\text{dB}$ or frequency drift by $|\Delta\text{drift}| \ge 1\,\text{Hz/min}$.

Across three independent models — all pre-registered in [`FREEZE.md`](FREEZE.md) prior to any empirical WSPR query and audited by an independent blind `CLEAN_ROOM` referee ([`REFEREE_R1.md`](REFEREE_R1.md), [`REFEREE_R2.md`](REFEREE_R2.md), **`VERDICT: ACCEPT`**) — the physical aircraft perturbation falls **3 to 5 orders of magnitude below** both the $1\,\text{dB}$ threshold and the natural quiet-ionosphere WSPR noise floor.

| Model / Regime | Trials / Sample | Median $\|\Delta\text{SNR}\|$ | Max $\|\Delta\text{SNR}\|$ | $P(\|\Delta\text{SNR}\| \ge 1\,\text{dB})$ | $P_D$ at $P_{FA} = 10^{-2}$ |
|---|---|---:|---:|---:|---:|
| **Model A:** General bistatic ($\sigma_b \in [10^2, 10^4]\,\text{m}^2$) | 4,000 | $1.18 \times 10^{-4}\,\text{dB}$ | $3.84 \times 10^{-3}\,\text{dB}$ | $0.0$ | — |
| **Model A:** Babinet forward scatter, mid-link ($A \in [200, 800]\,\text{m}^2$) | 4,000 | $2.39 \times 10^{-4}\,\text{dB}$ | $3.54 \times 10^{-3}\,\text{dB}$ | $0.0$ | — |
| **Model A:** Babinet forward scatter, near-terminal ray piercing | 4,000 | $2.47 \times 10^{-3}\,\text{dB}$ | $0.0161\,\text{dB}$ | $0.0$ | — |
| **Model B:** Coherent 110.6 s WSPR-2 baseband (`mixed_physical`) | 4,000 sig + 4,000 null | $7.88 \times 10^{-6}\,\text{dB}$ | $0.0842\,\text{dB}$ | $0.0$ | $0.01025$ |
| **Model B:** Coherent 110.6 s WSPR-2 (`near_terminal_worst_case`) | 3,000 sig + 3,000 null | $1.30 \times 10^{-4}\,\text{dB}$ | $0.0651\,\text{dB}$ | $0.0$ | $0.01000$ |
| **Model C:** Empirical quiet-day WSPR (`db2.wspr.live`, 2025-02-15 & 2025-03-15) | 1,529 links / 14,274 steps | $\sigma = 3.694\,\text{dB}$ ($4.195\,\text{dB}$ @ 14 MHz) | — | $85.78\%$ (natural background) | $0.00995$ (all physical B777 bounds) |

Key physical bounds:
- **Exact Babinet = Fresnel identity (Gate I1, $<10^{-10}$ relative error):** Even with full forward-scatter RCS enhancement ($\sigma_{\text{FS}} = 4\pi A^2/\lambda^2 \approx 6{,}945\text{--}17{,}779\,\text{m}^2$ at $14\,\text{MHz}$), the scattered-to-direct field ratio is strictly $|\rho| = A / r_{F1}^2$. At mid-link of a $2{,}000\,\text{km}$ path ($r_{F1} = 3{,}366\,\text{m}$), $|\Delta\text{SNR}_{\max}| = 3.83 \times 10^{-4}\,\text{dB}$.
- **Unphysical $10\,\text{km}$ overhead upper bound ($A = 800\,\text{m}^2$, $14\,\text{MHz}$):** $0.0328\,\text{dB}$ — still $>30\times$ below $1\,\text{dB}$.
- **Single-trial detection-SNR deficit** $20\log_{10}(\sigma / \Delta\text{SNR})$ against the empirical quiet-day floor ($\sigma = 3.694\,\text{dB}$): **$60.4\,\text{dB}$** (vs. max mid-link forward scatter) to **$83.8\,\text{dB}$** (vs. median mid-link forward scatter).
- **Incoherent multi-link stacking required for $3\sigma$:** $4.71 \times 10^5$ simultaneous links piercing a single near-terminal Fresnel zone, or $2.14 \times 10^9$ simultaneous mid-link crossings within the same 2-minute window ([`GRIEF.md`](GRIEF.md) Attack 3).

---

## Repository Contents

- [`FREEZE.md`](FREEZE.md) — Pre-registered physical models, Monte Carlo swarm counts, and mandatory synthetic injection/null gates (`I1–I5`), frozen before any empirical WSPR query.
- [`ASSUMPTIONS.md`](ASSUMPTIONS.md) — Explicit proofs and counterexamples for all 6 implicit physical and statistical assumptions (Babinet forward scatter, half-wave HF resonance, 110.6 s coherent dilution and its $v_\perp = 0$ counterexample, multi-hop F2 fading variance, deep Rayleigh fade coincidence, and spherical-Earth ray-piercing geometry).
- [`GRIEF.md`](GRIEF.md) — Adversarial referee self-attack covering 6 concrete edge cases (Model B vs. Model C noise floor, low-SNR estimator tie-flipping, multi-link stacking, exhaust plasma / acoustic-gravity waves, Model C query provenance & integer quantization, and $50\,\text{m}$ airport-approach boundary).
- [`REFEREE_R1.md`](REFEREE_R1.md) & [`REFEREE_R2.md`](REFEREE_R2.md) — Independent blind `CLEAN_ROOM` referee reports (R1 `MINOR REVISION` $\to$ R2 **`VERDICT: ACCEPT`**).
- [`STATUS.md`](STATUS.md) — Chronological engineering and audit log.
- [`LAUNCH_FACTS.md`](LAUNCH_FACTS.md) — Verified headline numbers, scope boundaries, and release notes.
- `src/` — Core implementations of Model A (`model_a_bistatic.py`), Model B (`model_b_wspr_coherent.py`), and Model C (`model_c_empirical_wspr.py`).
- `scripts/` — `run_full_pipeline.py` (full Monte Carlo + empirical pipeline) and `check_assumptions.py` (assumption proofs & counterexamples).
- `tests/` — Pre-registered injection/null gates (`test_gates_and_physics.py`) and permanent regression tests (`test_regressions.py`).
- `results/` — Committed `summary.json` and `assumptions_checks.json`.
- `data/` — Query-keyed empirical quiet-day WSPR snapshots fetched from `https://db2.wspr.live/` (`wspr_quiet_20250215_6bf8b2243463.json`, `wspr_quiet_20250315_54b1b83fb445.json`) for offline bit-for-bit reproducibility.

---

## Reproducing the Results

Requires Python $\ge 3.10$ with `numpy`, `requests`, and `pytest`.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install numpy requests pytest

# 1. Run all 13 pre-registered gates (I1-I5) and regression tests
pytest -v

# 2. Reproduce assumption proofs & counterexamples (writes results/assumptions_checks.json)
python3 scripts/check_assumptions.py

# 3. Reproduce full Model A + Model B + Model C pipeline (uses bundled data/ caches,
#    or delete data/*.json to re-fetch live from https://db2.wspr.live/)
python3 scripts/run_full_pipeline.py --include-empirical --workers 4
```

---

## Scope & Ethical Note

This work evaluates general HF electromagnetic scattering physics and uses only generic 2025 quiet-ionosphere calibration days (`2025-02-15` and `2025-03-15` UTC) from public `db2.wspr.live` logs. It makes no operational claims about MH370 search areas, historical 2014 flight trajectories, or recovery efforts.

---

## Authorship & AI-Assistance Disclosure

**Author:** Ricardo Pinho (ORCID: [0009-0006-2744-2599](https://orcid.org/0009-0006-2744-2599))

Directed by Ricardo Pinho; analysis and independent blind CLEAN_ROOM refereeing performed by AI agents; numbers reproduced bit-for-bit from a fresh clone. Not externally peer-reviewed.

---

## Citation

If you use this software, derivations, or empirical baseline, please cite:

> Pinho, R. (2026). *First-Principles Electromagnetic, Coherent WSPR-2 Baseband, and Empirical Quiet-Ionosphere Bounds on Commercial Aircraft Detectability in Long-Range HF WSPR Links* (v1.0.0). Zenodo. https://doi.org/10.5281/zenodo.25162380

See [`CITATION.cff`](CITATION.cff) for machine-readable citation metadata.

---

## License

- **Code** (`src/`, `scripts/`, `tests/`, `pyproject.toml`): MIT License.
- **Documentation & Data** (`*.md`, `results/*.json`, `data/*.json`): Creative Commons Attribution 4.0 International (CC-BY-4.0).

See [`LICENSE`](LICENSE) for full terms.
