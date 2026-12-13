# ASSUMPTIONS.md — Implicit Assumptions: Proofs & Counterexamples

Every implicit physical and statistical assumption in Models A, B, and C is listed below and either **proved** (mathematically + numerically via `scripts/check_assumptions.py` and `results/summary.json`) or **counterexampled** with exact bounds.

---

## Assumption 1: Babinet / Physical-Optics Forward-Scatter Enhancement at 14 MHz ($\lambda = 21.27\,\text{m}$)
- **Claim often invoked:** Forward scatter ($\beta \to 180^\circ$) enhances an aircraft's RCS by $\sigma_{\text{FS}} = 4\pi A^2/\lambda^2$, potentially making a Boeing 777-200ER detectable on HF skywave links.
- **Mathematical & Numerical Proof (and Bound):**
  - At $14.0956\,\text{MHz}$ ($\lambda = 21.269\,\text{m}$), a B777-200ER (wingspan $60.9\,\text{m} \approx 2.86\,\lambda$, length $63.7\,\text{m} \approx 3.00\,\lambda$, planform area $A \approx 500\text{--}800\,\text{m}^2$) is in the upper Mie / physical-optics transition regime.
  - Substituting $\sigma_{\text{FS}} = 4\pi A^2/\lambda^2$ into the exact bistatic radar equation with $R_d = R_1 + R_2$ yields an **exact identity** (verified to $< 10^{-10}$ relative error in Gate I1):
    $$\left|\frac{E_s}{E_d}\right| = \sqrt{\frac{\sigma_{\text{FS}} (R_1 + R_2)^2}{4\pi R_1^2 R_2^2}} = \frac{A}{\lambda \frac{R_1 R_2}{R_1 + R_2}} = \frac{A}{r_{F1}^2}$$
  - While Babinet forward scatter genuinely boosts RCS from $\sim 10^3\,\text{m}^2$ to $\sigma_{\text{FS}} = 6{,}945\,\text{m}^2$ ($A=500\,\text{m}^2$) or $17{,}779\,\text{m}^2$ ($A=800\,\text{m}^2$) at 14 MHz ($7\text{--}18\times$ gain), the first Fresnel zone radius at mid-link of a $2{,}000\,\text{km}$ path is $r_{F1} = 3{,}366\,\text{m}$ ($r_{F1}^2 = 1.13 \times 10^7\,\text{m}^2$).
  - Consequently, $|\rho| = A / r_{F1}^2 = 4.41 \times 10^{-5}$, yielding a maximum coherent SNR perturbation of only **$3.83 \times 10^{-4}\,\text{dB}$** ($0.00038\,\text{dB}$) — **$2{,}600\times$ smaller than $1\,\text{dB}$**.
  - At $7\,\text{MHz}$ ($\lambda = 42.59\,\text{m}$) and $10\,\text{MHz}$ ($\lambda = 29.57\,\text{m}$), $\sigma_{\text{FS}}$ is smaller ($1{,}732$ and $3{,}593\,\text{m}^2$ for $A=500\,\text{m}^2$) and $r_{F1}$ is larger, giving even smaller perturbations ($1.91 \times 10^{-4}\,\text{dB}$ and $2.76 \times 10^{-4}\,\text{dB}$ at $2{,}000\,\text{km}$).
- **Verdict:** **PROVED** — Babinet enhancement is real ($\sim 7\text{--}18\times$ in RCS at 14 MHz), but rigorously bounded by $A/r_{F1}^2 \le 1.86 \times 10^{-3}$ ($\le 0.016\,\text{dB}$) even in the best-case near-terminal ray-piercing geometry.

---

## Assumption 2: Half-Wave / Structural HF Resonance Enhancement
- **Implicit assumption:** Could resonant currents on the $60.9\,\text{m}$ wingspan or $63.7\,\text{m}$ fuselage at $7, 10, 14\,\text{MHz}$ vastly exceed $\sigma = 10^3\text{--}10^4\,\text{m}^2$?
- **Numerical Proof:**
  - The theoretical maximum monostatic RCS of a lossless resonant thin-wire half-wave dipole is $\sigma_{\text{res}} = 0.86\,\lambda^2$ (Ruck et al. 1970; Skolnik):
    - $7\,\text{MHz}$: $0.86 \times 42.59^2 = 1{,}560\,\text{m}^2$ ($\Delta \text{SNR}_{\max} = 1.84 \times 10^{-4}\,\text{dB}$ at $2{,}000\,\text{km}$ mid-link).
    - $10\,\text{MHz}$: $0.86 \times 29.57^2 = 752\,\text{m}^2$ ($\Delta \text{SNR}_{\max} = 1.28 \times 10^{-4}\,\text{dB}$).
    - $14\,\text{MHz}$: $0.86 \times 21.27^2 = 389\,\text{m}^2$ ($\Delta \text{SNR}_{\max} = 9.21 \times 10^{-5}\,\text{dB}$).
  - Higher-order full-wave / $3\lambda/2$ wire resonances scale at most as $O(\lambda^2)$ (not exceeding $\sim 2\text{--}4\,\lambda^2 \approx 1{,}000\text{--}7{,}000\,\text{m}^2$), already encompassed by our $[10^2, 10^4]\,\text{m}^2$ swarm and smaller than the Babinet forward-scatter bound $\sigma_{\text{FS}} = 17{,}779\,\text{m}^2$.
- **Verdict:** **PROVED** — HF structural resonance cannot exceed the physical-optics forward-scatter upper bound and falls $5\text{--}9$ orders of magnitude short of the $1.64 \times 10^{10}\text{--}1.29 \times 10^{12}\,\text{m}^2$ required for $1\,\text{dB}$ mid-link perturbation.

---

## Assumption 3: 110.6-Second WSPR-2 Coherent Averaging Dilution
- **Implicit assumption:** Does the $110.592\,\text{s}$ WSPR-2 frame always dilute an aircraft's forward-scatter perturbation?
- **Proof AND Concrete Counterexample:**
  - **Typical crossing (Proved):** When an aircraft crosses the direct ray at perpendicular speed $v_\perp = 250\,\text{m/s}$, the Fresnel-zone transit time is $T_{F1} = 2 r_{F1} / v_\perp$.
    - Near-terminal ($R_1 = 45\,\text{km}, r_{F1} = 967.8\,\text{m}$): $T_{F1} = 7.74\,\text{s}$, yielding a coherent Fresnel-integral dilution factor of **$0.0345$** ($29\times$ attenuation), reducing the instantaneous $4.64 \times 10^{-3}\,\text{dB}$ peak to $1.45 \times 10^{-4}\,\text{dB}$.
    - Mid-link ($R_1 = R_2 = 1{,}050\,\text{km}, r_{F1} = 3{,}341.6\,\text{m}$): $T_{F1} = 26.73\,\text{s}$, dilution factor **$0.125$** ($8\times$ attenuation).
    - Across 4,000 mixed physical trials (Model B), median coherent dilution is **$0.00545$** ($183\times$ attenuation, including out-of-band Doppler rejection for $|f_D| > 3\,\text{Hz}$).
  - **Concrete Counterexample (Parallel-to-Ray Flight, $v_\perp \to 0$):** If the aircraft flies strictly parallel to the skywave ray inside the first Fresnel zone ($v_\perp = 0\,\text{m/s}$), the dilution factor is **$1.000$** (zero dilution!). Even in this counterexample, the undiluted perturbation is still bounded by Model A's instantaneous $|\Delta \text{SNR}_{\max}|$: **$0.00464\,\text{dB}$** near-terminal ($45\,\text{km}$) and **$0.000389\,\text{dB}$** mid-link ($1{,}050\,\text{km}$) — still $> 200\times$ below $1\,\text{dB}$.
- **Verdict:** **COUNTEREXAMPLED FOR $v_\perp = 0$, PROVED FOR GENERIC CROSSINGS** — Dilution is real ($8\text{--}183\times$) for cross-track trajectories, and even removing dilution completely ($v_\perp = 0$) leaves the signal $> 200\times$ below $1\,\text{dB}$.

---

## Assumption 4: Multi-Hop F2-Layer Fading Variance vs. Aircraft Scatter Ratio
- **Implicit assumption:** Skywave multipath and ionospheric fading variance vastly exceed any physical aircraft perturbation across $1{,}000\text{--}10{,}000\,\text{km}$.
- **Empirical & Numerical Proof:**
  - **Idealized Watterson F2 channel (Model B, 4,000 null trials):** Even with zero slow ionospheric absorption/MUF drift, consecutive 2-minute WSPR frames have $\sigma(\Delta \text{SNR}) = 0.175\,\text{dB}$ and $\sigma(\Delta \text{drift}) = 0.202\,\text{Hz/min}$. Against this idealized floor, the physical aircraft perturbation ($\text{P95} = 3.86 \times 10^{-4}\,\text{dB}$) has $z \approx 2.2 \times 10^{-3}$, yielding $P_D = 0.01025$ at $P_{FA} = 0.010$ (zero statistical power).
  - **Empirical quiet-ionosphere WSPR baseline (Model C, `db2.wspr.live`, unbiased `modulo(cityHash64(tx_sign, rx_sign), 50) = 0` full-24h sample across 2025-02-15 & 2025-03-15 UTC; 1,529 links, 14,274 consecutive 2-min steps):**
    - Real consecutive 2-minute $\sigma(\Delta \text{SNR}) = \mathbf{3.694\,\text{dB}}$ ($4.195\,\text{dB}$ on 14 MHz), with $85.78\%$ of quiet-day steps exhibiting $|\Delta \text{SNR}| \ge 1\,\text{dB}$ and $39.76\%$ exhibiting $|\Delta \text{SNR}| \ge 3\,\text{dB}$.
    - Real consecutive 2-minute $\sigma(\Delta \text{drift}) = \mathbf{0.279\,\text{Hz/min}}$, with $11.84\%$ of quiet-day spots having $|\text{drift}| \ge 1\,\text{Hz/min}$.
    - Ratio of empirical quiet-day noise floor ($3.694\,\text{dB}$) to the maximum physical mid-link aircraft perturbation ($3.54 \times 10^{-3}\,\text{dB}$) is **$1{,}043\times$** (a single-trial detection-SNR deficit of $20\log_{10}(\sigma / \Delta\text{SNR}) = 60.4\,\text{dB}$); relative to median mid-link perturbation ($2.39 \times 10^{-4}\,\text{dB}$), the ratio is **$15{,}437\times$** ($20\log_{10}(\sigma / \Delta\text{SNR}) = 83.8\,\text{dB}$ detection-SNR deficit).
- **Verdict:** **PROVED** — Both idealized and empirical ionospheric fading exceed the physical aircraft signal by $3\text{--}5$ orders of magnitude.

---

## Assumption 5: Deep Rayleigh Fade Coincidence ("What if the Direct Ray Fades by $-30\,\text{dB}$?")
- **Implicit assumption:** Could an independent deep Rayleigh fade of the direct skywave temporarily amplify the relative aircraft scatter $|\rho_{\text{eff}}| = \rho a_s / a_d$ above $1\,\text{dB}$?
- **Numerical Proof ($N = 200{,}000$ Rayleigh draws in `scripts/check_assumptions.py`):**
  - First, for **forward scatter**, the aircraft sits *inside* the direct ray's first Fresnel zone, so direct and scattered waves share the same ionospheric path and fade **coherently** ($a_s = a_d$), making fade amplification physically impossible.
  - Second, for **wide-angle bistatic scatter** (where $a_s$ and $a_d$ are independent Rayleigh variables, and physical $\rho \le 4.4 \times 10^{-4}$), achieving $|\Delta \text{SNR}| \ge 1\,\text{dB}$ requires $a_d \le 8.2\,\rho\,a_s$, which occurs with probability $\approx 67\,\rho^2 \le 1.3 \times 10^{-5}$ — AND during such an extreme fade ($20\log_{10} a_d \approx -65\,\text{dB}$), the direct WSPR signal drops far below the $-28\,\text{dB}$ decode threshold and is never decoded!
  - Conditioning on a very strong $0\,\text{dB}$ nominal WSPR link remaining above the $-28\,\text{dB}$ decode threshold:
    - At $\rho = 10^{-4}$: $P(|\Delta \text{SNR}| \ge 1\,\text{dB} \mid \text{decoded}) = \mathbf{0.0}$ ($0 / 200{,}000$), max perturbation $= 0.0426\,\text{dB}$.
    - At $\rho = 10^{-3}$ (above every physical wide-angle trial): $P(|\Delta \text{SNR}| \ge 1\,\text{dB} \mid \text{decoded}) = \mathbf{0.0}$ ($0 / 200{,}000$), max perturbation $= 0.432\,\text{dB}$.
- **Verdict:** **PROVED** — Deep Rayleigh fade coincidence cannot produce a decoded $\ge 1\,\text{dB}$ aircraft perturbation.

---

## Assumption 6: Spherical-Earth Skywave Ray-Piercing Geometry
- **Implicit assumption:** An aircraft at $10\,\text{km}$ altitude can only intersect a skywave ray (enabling forward scatter) where the ray passes through $10\,\text{km}$ altitude.
- **Mathematical Proof:**
  - For a ray leaving the ground at elevation $\theta \in [7.5^\circ, 28^\circ]$ (typical of $1{,}000\text{--}10{,}000\,\text{km}$ F2 hops at $h_{\text{ion}} = 300\,\text{km}$), the ray crosses $h_{\text{ac}} = 10\,\text{km}$ at slant distance $R_{\text{pierce}} = 21\text{--}73\,\text{km}$ from Tx, Rx, or an intermediate ground-reflection point, and spends $> 90\%$ of the link at altitudes $50\text{--}300\,\text{km}$ (far above $10\,\text{km}$).
  - Even if an aircraft were directly overhead of a Tx/Rx station at $R_1 = 10\,\text{km}$ (impossible for a low-angle long-range skywave; NVIS only) with maximum belly area $A = 800\,\text{m}^2$, $r_{F1} = 460\,\text{m}$ at 14 MHz and $|\Delta \text{SNR}_{\max}| = \mathbf{0.0328\,\text{dB}}$ — still $30\times$ below $1\,\text{dB}$.
- **Verdict:** **PROVED** — No geometric placement of a $10\,\text{km}$-altitude B777-200ER along a $1{,}000\text{--}10{,}000\,\text{km}$ HF link can reach $1\,\text{dB}$.
