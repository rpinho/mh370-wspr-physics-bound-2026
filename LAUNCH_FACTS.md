# LAUNCH_FACTS.md

> **SOCIAL EMBARGO: no X/social until Ricardo's green light**
>
> Do NOT post to X, Instagram, TikTok, or any other social channel, and do NOT contact any search operator, government agency, or family member without explicit approval from Ricardo Pinho.

---

## Release Metadata

- **Title:** First-Principles Electromagnetic, Coherent WSPR-2 Baseband, and Empirical Quiet-Ionosphere Bounds on Commercial Aircraft Detectability in Long-Range HF WSPR Links
- **Author:** Ricardo Pinho (ORCID: `0009-0006-2744-2599`)
- **Repository:** `https://github.com/rpinho/mh370-wspr-physics-bound-2026`
- **Zenodo DOI:** `10.5281/zenodo.25162380` (`https://doi.org/10.5281/zenodo.25162380`; concept DOI `10.5281/zenodo.25162379`)
- **Release Date (UTC):** `2026-12-13`
- **License:** MIT (code) / CC-BY-4.0 (documentation & data)
- **Verification Status:** Internal blind `CLEAN_ROOM` referee **R2 `VERDICT: ACCEPT`** (`REFEREE_R2.md`, resolving all `REFEREE_R1.md` items); **not externally peer-reviewed**.
- **AI-Assistance Disclosure:** Directed by Ricardo Pinho; analysis and independent blind CLEAN_ROOM refereeing performed by AI agents; numbers reproduced bit-for-bit from a fresh clone. Not externally peer-reviewed.

---

## Core Verified Claims (From `results/summary.json` & `results/assumptions_checks.json`)

1. **Question Tested:** Can a Boeing 777-200ER at $10\,\text{km}$ cruise altitude ($\sigma_b \in [10^2, 10^4]\,\text{m}^2$, projected shadow area $A \in [200, 800]\,\text{m}^2$, speed $v \in [220, 270]\,\text{m/s}$) physically perturb $7, 10,$ or $14\,\text{MHz}$ skywave WSPR SNR by $|\Delta\text{SNR}| \ge 1\,\text{dB}$ or frequency drift by $|\Delta\text{drift}| \ge 1\,\text{Hz/min}$ across $1{,}000\text{--}10{,}000\,\text{km}$ links?
2. **Answer:** **No — by 3 to 5 orders of magnitude.**
3. **Model A — First-Principles Bistatic Radar & Babinet/Fresnel Forward Scatter (12,000 trials across 3 geometries):**
   - Exact identity verified to $< 10^{-10}$ relative error (Gate I1): $|\rho| = |E_s / E_d| = A / r_{F1}^2$ where $\sigma_{\text{FS}} = 4\pi A^2/\lambda^2$.
   - General bistatic ($4{,}000$ trials): median $|\Delta\text{SNR}| = 1.18 \times 10^{-4}\,\text{dB}$, max $= 3.84 \times 10^{-3}\,\text{dB}$, $P(\ge 1\,\text{dB}) = 0.0$.
   - Forward scatter mid-link ($4{,}000$ trials): median $= 2.39 \times 10^{-4}\,\text{dB}$, max $= 3.54 \times 10^{-3}\,\text{dB}$, $P(\ge 1\,\text{dB}) = 0.0$.
   - Forward scatter near-terminal ray piercing ($4{,}000$ trials): median $= 2.47 \times 10^{-3}\,\text{dB}$, max $= 0.0161\,\text{dB}$, $P(\ge 1\,\text{dB}) = 0.0$.
   - Unphysical $10\,\text{km}$ directly-overhead NVIS bound ($A = 800\,\text{m}^2$, $14\,\text{MHz}$): $0.0328\,\text{dB}$ (still $>30\times$ below $1\,\text{dB}$).
   - Required mid-link RCS to produce $1\,\text{dB}$ perturbation: $1.64 \times 10^{10}\,\text{m}^2$ ($1{,}000\,\text{km}$) to $1.29 \times 10^{12}\,\text{m}^2$ ($10{,}000\,\text{km}$).
4. **Model B — Coherent 110.6-Second WSPR-2 4-FSK Baseband Simulator (7,000 signal + 7,000 null trials under Watterson F2 fading):**
   - `mixed_physical` ($4{,}000 \times 4{,}000$): median $|\Delta\text{SNR}| = 7.88 \times 10^{-6}\,\text{dB}$, P95 $= 3.86 \times 10^{-4}\,\text{dB}$, max $= 0.0842\,\text{dB}$, $P(\ge 1\,\text{dB}) = 0.0$; median $|\Delta\text{drift}| = 7.48 \times 10^{-9}\,\text{Hz/min}$, max $= 0.0790\,\text{Hz/min}$, $P(\ge 1\,\text{Hz/min}) = 0.0$; $P_D = 0.01025$ at $P_{FA} = 0.01$ and $0.00100$ at $P_{FA} = 0.001$.
   - `near_terminal_worst_case` ($3{,}000 \times 3{,}000$): median $|\Delta\text{SNR}| = 1.30 \times 10^{-4}\,\text{dB}$, P95 $= 1.01 \times 10^{-3}\,\text{dB}$, max $= 0.0651\,\text{dB}$, $P(\ge 1\,\text{dB}) = 0.0$; $P_D = 0.01000$ at $P_{FA} = 0.01$ and $0.00133$ at $P_{FA} = 0.001$.
   - Even with zero crossing dilution (parallel-to-ray flight $v_\perp = 0$), perturbation remains bounded at $0.00464\,\text{dB}$ near-terminal and $0.000389\,\text{dB}$ mid-link (`ASSUMPTIONS.md` Assumption 3).
5. **Model C — Empirical Quiet-Ionosphere WSPR Baseline (`db2.wspr.live`, unbiased `modulo(cityHash64(tx_sign, rx_sign), 50) = 0`, 2025-02-15 & 2025-03-15 UTC):**
   - Combined sample: `1,529` links ($\ge 15$ spots each), `14,274` consecutive 2-minute steps across $7, 10, 14\,\text{MHz}$ and $1{,}000\text{--}10{,}000\,\text{km}$.
   - Quiet-day step noise: $\sigma(\Delta\text{SNR}) = 3.694\,\text{dB}$ ($4.195\,\text{dB}$ on $14\,\text{MHz}$), $P(|\Delta\text{SNR}| \ge 1\,\text{dB}) = 85.78\%$, $P(|\Delta\text{SNR}| \ge 3\,\text{dB}) = 39.76\%$; $\sigma(\Delta\text{drift}) = 0.279\,\text{Hz/min}$, $P(|\text{drift}| \ge 1\,\text{Hz/min}) = 11.84\%$.
   - Single-trial detection-SNR deficit $20\log_{10}(\sigma / \Delta\text{SNR})$: $60.4\,\text{dB}$ relative to max mid-link forward scatter ($3.54 \times 10^{-3}\,\text{dB}$) and $83.8\,\text{dB}$ relative to median ($2.39 \times 10^{-4}\,\text{dB}$).
   - Empirical Neyman-Pearson detectability of all physical B777 perturbations: $P_D = 0.00995$ at $P_{FA} = 10^{-2}$ ($\tau = 12\,\text{dB}$) and $P_D = 0.00109$ at $P_{FA} = 10^{-3}$ ($\tau = 19\,\text{dB}$) — indistinguishable from chance.
   - Multi-link incoherent stacking required to reach $3\sigma$: $4.71 \times 10^5$ simultaneous links (near-terminal worst case) to $2.14 \times 10^9$ simultaneous links (median mid-link).

---

## Scope Boundaries & Non-Claims

- Bounds electromagnetic scattering from a metallic commercial airframe at $10\,\text{km}$ altitude (including Babinet forward scatter, structural HF resonance, and Rayleigh fade coincidence).
- Does **not** analyze historical 2014-03-08 WSPR logs or make any claims about MH370's trajectory, crash location, or search operations; all empirical data are generic 2025 quiet-ionosphere calibration days (`2025-02-15` and `2025-03-15` UTC).
- Does **not** rule out short-range perturbations for an aircraft flying $\sim 50\,\text{m}$ directly over a ground antenna (`GRIEF.md` Attack 6).
