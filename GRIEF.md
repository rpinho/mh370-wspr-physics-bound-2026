# GRIEF.md — Adversarial Referee Attack on Our Own Result

Written as the harshest possible referee attempting to break our null-detectability bound. Every attack is quantified and either refuted with exact numbers or explicitly disclosed as a scope boundary.

---

## Attack 1: "Your Model B null noise floor ($\sigma_{\Delta \text{SNR}} = 0.175\,\text{dB}$) is $21\times$ smaller than real WSPR ($\sigma_{\Delta \text{SNR}} = 3.69\,\text{dB}$). Doesn't that mean Model B is miscalibrated?"
- **Diagnosis:** Valid critique of Model B's channel realism! Model B simulates a *stationary* Watterson F2 channel with constant mean power between consecutive 2-minute frames (capturing only intra-frame Doppler spread and AWGN), whereas real HF skywave links experience slow non-stationary F2-layer absorption, Faraday polarization rotation, MUF fluctuations, traveling ionospheric disturbances (TIDs), and QRM/man-made noise between frames.
- **Direction of bias:** This makes Model B **conservatively optimistic** (easier to detect an aircraft by $21\times$ than in reality!). Even against this unrealistically quiet $0.175\,\text{dB}$ floor, Model B finds $P_D = 0.01025$ at $P_{FA} = 0.010$ (zero detectability). Adding realistic $3.69\,\text{dB}$ slow fading (Model C) only buries the aircraft signal $21\times$ deeper.
- **Disclosure:** Explicitly disclosed; both idealized (Model B) and empirical (Model C) noise floors are reported side-by-side.

---

## Attack 2: "In Model B, one trial out of 4,000 had $|\Delta \text{SNR}| = 0.084\,\text{dB}$ and $|\Delta \text{drift}| = 0.079\,\text{Hz/min}$ even though $\rho_{\max} = 0.00171$ (max physical $\Delta \text{SNR} = 0.015\,\text{dB}$). Is that a bug?"
- **Diagnosis:** Investigated! At low SNR ($\sim -20\,\text{dB}$) with Watterson fading, one of the 4 sub-blocks in the segmented FFT drift estimator can have two nearly tied noise+fading local maxima; a $10^{-4}$ perturbation tips `argmax` from one local peak to the adjacent peak, shifting the estimated frequency slope by $0.079\,\text{Hz/min}$ and slightly changing the de-drifted SNR estimate by $0.084\,\text{dB}$.
- **Impact:** This is a genuine nonlinear threshold behavior of peak-tracking estimators at low SNR (and also occurs in real WSPR-2 decoders near $-25\,\text{dB}$). Crucially: (a) it is still $> 11\times$ below $1\,\text{dB}$ and $1\,\text{Hz/min}$, (b) it happens equally in both directions with zero systematic detectability ($P_D = P_{FA}$), and (c) it is documented honestly rather than hidden.

---

## Attack 3: "What if you incoherently or coherently stack $N$ simultaneous WSPR links crossing the same aircraft?"
- **Quantitative check:**
  - To lift a single-link mid-link perturbation of $\Delta \text{SNR} \approx 2.39 \times 10^{-4}\,\text{dB}$ (Model A median forward scatter) to $3\sigma$ above the empirical quiet-day noise floor ($\sigma = 3.694\,\text{dB}$) via incoherent stacking requires:
    $$N_{\text{links}} = \left(\frac{3 \times 3.694}{2.393 \times 10^{-4}}\right)^2 \approx \mathbf{2.14 \times 10^{9}\text{ simultaneous links}}$$
    all intersecting the exact same aircraft within the same 2-minute window!
  - Even for the absolute best-case near-terminal ray-piercing perturbation ($0.01614\,\text{dB}$), achieving $3\sigma$ against $3.694\,\text{dB}$ requires $N_{\text{links}} = (11.08 / 0.01614)^2 \approx \mathbf{4.71 \times 10^5}$ simultaneous links piercing a single $1\,\text{km}$ Fresnel zone!
  - The global WSPR network has $\sim 10^2\text{--}10^3$ active links per band worldwide — at least $3\text{--}6$ orders of magnitude too few even if every link on Earth passed through the same aircraft.

---

## Attack 4: "What about non-EM / secondary mechanisms like ionized jet exhaust plumes, contrails, or acoustic-gravity waves?"
- **Scope & physics check:**
  - Our Models A and B bound **electromagnetic scattering from the metallic airframe** (including full Babinet forward scatter and structural HF resonance).
  - Could a jet exhaust plume at $10\,\text{km}$ altitude scatter 14 MHz waves strongly? At $10\,\text{km}$ ($p \approx 0.26\,\text{atm}$), combustion electron density in a turbofan exhaust is $n_e \lesssim 10^8\text{--}10^9\,\text{m}^{-3}$ and recombines within milliseconds (meters behind the nozzle) due to high atmospheric collision frequency ($\nu \sim 10^{11}\,\text{s}^{-1}$). The plasma frequency is $f_p \approx 9\sqrt{n_e} \lesssim 0.3\,\text{MHz} \ll 14\,\text{MHz}$, with high collisional damping — its HF RCS is orders of magnitude *smaller* than the metallic airframe.
  - Acoustic-gravity waves from subsonic cruise at $10\,\text{km}$ are damped by viscosity/thermal conduction before reaching the $300\,\text{km}$ F2 layer (unlike supersonic/rocket launches or megaton explosions).
  - **Disclosure:** Explicitly noted as outside the metallic-airframe EM model, with order-of-magnitude plasma physics showing it cannot bridge the $60\text{--}85\,\text{dB}$ deficit.

---

## Attack 5: "How sensitive is Model C to the sampling query, day-to-day geomagnetic variation, and 1-dB / 1-Hz integer quantization?"
- **Provenance & Audit Fix:** In an earlier draft (`8ec04a2`), an unkeyed cache file for `2025-02-15` had been left over from the pre-rewrite `ORDER BY count() DESC LIMIT 250` query while `2025-03-15` used `modulo(cityHash64(tx_sign, rx_sign), 50) = 0`. Cache paths are now keyed by the SHA-256 hash of the exact SQL query (`resolve_query_cache_path`), enforced by `test_regression_query_keyed_cache_invalidation`, and both days were cleanly re-fetched under the identical `mod 50 = 0` query.
- **Day-to-day consistency (identical unbiased 2% link-hash query):**
  - `2025-02-15`: `799` links, `7,428` consecutive steps, $\sigma(\Delta \text{SNR}) = 3.805\,\text{dB}$, $P(|\Delta \text{SNR}| \ge 1\,\text{dB}) = 87.13\%$, $\sigma(\Delta \text{drift}) = 0.258\,\text{Hz/min}$.
  - `2025-03-15`: `939` links, `6,735` consecutive steps, $\sigma(\Delta \text{SNR}) = 3.566\,\text{dB}$, $P(|\Delta \text{SNR}| \ge 1\,\text{dB}) = 84.31\%$, $\sigma(\Delta \text{drift}) = 0.298\,\text{Hz/min}$.
  - Combined: `1,529` links, `14,274` consecutive steps, $\sigma(\Delta \text{SNR}) = 3.694\,\text{dB}$ ($4.195\,\text{dB}$ on 14 MHz), $P(|\Delta \text{SNR}| \ge 1\,\text{dB}) = 85.78\%$.
- **Integer quantization tie-boundary disclosure:** Because `wspr.live` reports SNR in integer dB and drift in integer Hz/min, the empirical 99th percentile sits on discrete integer atoms (`12.0 dB` for $|\Delta\text{SNR}|$, `1.0 Hz/min` for $|\Delta\text{drift}|$). Adding any infinitesimal symmetric perturbation $\pm\epsilon$ moves half of the tie-boundary atom below threshold (giving $P_D = 0.00995$ vs $0.010$ for SNR, and $0.0276$ vs the discrete null rate $P(|\Delta\text{drift}| \ge 1.0) = 0.0488$ for drift at $\tau = 1.0\,\text{Hz/min}$; at $P_{FA} = 10^{-3}$, $\tau = 3.0\,\text{Hz/min}$, $P_D = 0.000946$). This discrete-atom boundary effect is benign and does not change the null detectability conclusion.

---

## Attack 6: "Could an aircraft flying 50 meters above a WSPR transmit or receive antenna perturb the link?"
- **Concession & exact boundary:** YES! At $R_1 = 50\,\text{m}$ (aircraft on final approach directly over a ground station, $h_{\text{ac}} \neq 10\,\text{km}$), $r_{F1} = \sqrt{21.27 \times 50} = 32.6\,\text{m}$ ($r_{F1}^2 = 1{,}063\,\text{m}^2$), so a $500\,\text{m}^2$ aircraft produces $|\rho| \approx 0.47$ ($\Delta \text{SNR} \approx 3.3\,\text{dB}$) while crossing in $T_{F1} = 65 / 70 \approx 0.9\,\text{s}$ (still diluted $\sim 120\times$ by the $110.6\,\text{s}$ WSPR frame to $\sim 0.03\,\text{dB}$, though noticeable on short CW/radar pulses!).
- **Relevance to MH370 ($10\,\text{km}$ cruise altitude over open ocean):** Zero — at $h_{\text{ac}} = 10\,\text{km}$, $R_1 \ge 10{,}000\,\text{m}$ always, bounding $|\Delta \text{SNR}_{\max}| \le 0.033\,\text{dB}$ even directly overhead and $\le 0.0035\,\text{dB}$ mid-link.
