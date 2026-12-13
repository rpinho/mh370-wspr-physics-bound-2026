# FREEZE.md — Pre-Registered Physics & Signal-Processing Analysis Plan

**Lane:** `mh370_wspr_physics_null` (Strictly Blind, Clean-Room)  
**Frozen Before:** Any empirical WSPR data fetch (`db2.wspr.live`) or target scoring.  
**Objective:** Establish rigorous first-principles EM/bistatic-radar, coherent WSPR-2 baseband signal-processing, and empirical quiet-ionosphere bounds on whether a Boeing 777-200ER (RCS $\sigma \in [10^2, 10^4]\,\text{m}^2$, projected area $A \in [200, 800]\,\text{m}^2$, altitude $h_{\text{ac}} = 10\,\text{km}$, speed $v \in [220, 270]\,\text{m/s}$) can physically perturb 7, 10, or 14 MHz WSPR SNR by $|\Delta \text{SNR}| \ge 1\,\text{dB}$ or frequency drift by $|\Delta \text{drift}| \ge 1\,\text{Hz/min}$ above skywave multipath/ionospheric fading across $1{,}000\text{--}10{,}000\,\text{km}$ links.

---

## 1. Three Independent Models

### Model A: First-Principles Bistatic Radar & Forward-Scatter Fresnel-Zone Model (`src/model_a_bistatic.py`)
- **Frequencies:** $f \in \{7.0386, 10.1387, 14.0956\}\,\text{MHz}$ ($\lambda \approx 42.59, 29.57, 21.27\,\text{m}$).
- **Spherical-Earth Multi-Hop Skywave Geometry:**
  - Earth radius $R_e = 6371\,\text{km}$, effective F2 reflection height $h_{\text{ion}} \in [250, 350]\,\text{km}$, aircraft altitude $h_{\text{ac}} = 10\,\text{km}$.
  - Link ground distance $D \in [1000, 10000]\,\text{km}$, hop count $N_{\text{hop}} = \lceil D / D_{\max}(h_{\text{ion}}, \theta_{\min}) \rceil$ with minimum takeoff angle $\theta_{\min} = 3^\circ$ (1 to 4+ hops).
  - Exact slant path lengths $R_d$ (direct skywave), $R_1$ (Tx $\to$ aircraft, LOS if within radio horizon else skywave), $R_2$ (aircraft $\to$ Rx, LOS if within radio horizon else skywave).
- **Two Scattering Regimes (computed independently and compared):**
  1. **General Bistatic Scattering ($\beta < 180^\circ$):**
     $$\frac{P_s}{P_d} = \frac{\sigma_b \, R_d^2}{4\pi R_1^2 R_2^2} \cdot L_{\text{extra}}$$
     where $\sigma_b \in [10^2, 10^4]\,\text{m}^2$ (covering both nominal B777-200ER HF RCS $100\text{--}1000\,\text{m}^2$ and an extreme $10\times$ upper bound $10^4\,\text{m}^2$), and $L_{\text{extra}} \le 1$ accounts for any additional ionospheric hop/ground-reflection loss (we evaluate both $L_{\text{extra}} = 1$ optimistic upper bound and realistic ITU-R P.533 absorption/reflection loss).
  2. **Babinet / Physical-Optics Forward Scatter ($\beta \to 180^\circ$, aircraft intersecting the direct ray):**
     $$\sigma_{\text{FS}} = \frac{4\pi A^2}{\lambda^2}, \qquad \left|\frac{E_s}{E_d}\right| = \frac{A}{r_{F1}^2} = \frac{A}{\lambda \frac{R_1 R_2}{R_1 + R_2}}$$
     with projected shadow area $A \in [200, 800]\,\text{m}^2$ (B777-200ER wingspan $60.9\,\text{m}$, length $63.7\,\text{m}$, planform area $\approx 700\text{--}800\,\text{m}^2$, side/oblique area $\approx 200\text{--}400\,\text{m}^2$).
- **Rayleigh / Nakagami-$m$ Skywave Fading Channel:**
  - Direct wave amplitude $|E_d| \sim \text{Nakagami}(m)$ with $m \in \{1.0 \text{ (Rayleigh)}, 2.0, 4.0\}$.
  - Forward-scatter correlation: inside the first Fresnel zone, scattered field fades coherently with the direct wave (correlated fading); for wide-angle bistatic scatter, scattered path fades independently of the direct path. Both correlated and uncorrelated fading bounds are computed.
- **Outputs:** Exact $|\rho| = |E_s / E_d|$, power ratio $10\log_{10}(P_s/P_d)$, worst-case coherent $|\Delta \text{SNR}_{\max}| = 20\log_{10}(1 + |\rho|)$, and fading-conditioned detectability $P(|\Delta \text{SNR}| \ge 1\,\text{dB})$.

### Model B: Coherent 110.6-Second WSPR-2 4-FSK Baseband & Doppler-Smearing Simulator (`src/model_b_wspr_coherent.py`)
- **Exact WSPR-2 Waveform:**
  - 162 symbols, $T_s = 8192/12000 \approx 0.68267\,\text{s}$, $T_{\text{frame}} = 110.592\,\text{s}$, 4-FSK tone spacing $\Delta f = 1.46484375\,\text{Hz}$, reference noise bandwidth $B_{\text{ref}} = 2500\,\text{Hz}$.
- **Aircraft Crossing Kinematics & Time-Varying Echo:**
  - Aircraft speed $v \in [220, 270]\,\text{m/s}$, crossing angle $\alpha \in [0, \pi/2]$, closest-approach offset $d_\perp$ from the direct ray.
  - Exact time-varying bistatic phase $\phi_{\text{ac}}(t) = -\frac{2\pi}{\lambda}(R_1(t) + R_2(t) - R_d)$ and instantaneous bistatic Doppler $f_D(t) = \frac{1}{2\pi}\dot{\phi}_{\text{ac}}(t)$.
  - Fresnel-zone transit dilution: for forward scatter, time-varying Fresnel-Kirchhoff weighting $\rho(t)$ across the 110.6 s integration window, capturing both out-of-band Doppler rejection ($|f_D| > 3\,\text{Hz}$) and short transit-time dilution ($T_{F1} = 2 r_{F1} / v_\perp \ll 110.6\,\text{s}$).
- **Ionospheric Channel:**
  - Watterson / ITU-R F.1487 two-path/single-path F2 skywave channel with Gaussian Doppler spread $\sigma_D \in [0.05, 0.5]\,\text{Hz}$ (quiet to moderate mid-latitude F2 layer).
- **Demodulator / Estimators:**
  - Coherent 162-symbol matched-filter SNR estimator (in 2500 Hz reference bandwidth) and segmented-frame linear frequency-drift estimator (Hz/min), run identically on paired `(direct + noise)` vs `(direct + aircraft + noise)` realizations.
- **Outputs:** Exact $\Delta \text{SNR}$ (dB), $\Delta \text{drift}$ (Hz/min), coherent dilution factor relative to instantaneous peak $|\rho_{\max}|$, and empirical detection probability $P_D$ at fixed $P_{FA}$.

### Model C: Empirical Quiet-Ionosphere WSPR Background Baseline (`src/model_c_empirical_wspr.py`)
- **Data Source (Fetched ONLY AFTER git commit of `FREEZE.md` and passing synthetic gates):**
  - Public ClickHouse API `https://db2.wspr.live/`
  - Pre-registered quiet geomagnetic calibration windows (two independent UTC days, chosen strictly as generic recent quiet-ionosphere calibration days unrelated to any historical incident):
    - Window 1: `2025-02-15 00:00:00` to `2025-02-16 00:00:00` UTC
    - Window 2: `2025-03-15 00:00:00` to `2025-03-16 00:00:00` UTC
    (If either window has a geomagnetic storm or API gap, fallback is documented in `STATUS.md` and logged before scoring.)
  - Bands: `7` (40m / 7 MHz), `10` (30m / 10 MHz), `14` (20m / 14 MHz).
  - Distance filter: `1000 <= distance <= 10000` km.
  - Link-level time series: consecutive 2-minute spots for the same `(tx_sign, rx_sign, band)` with at least 15 spots per link.
- **Statistics Computed:**
  - Consecutive-spot step distributions: $\Delta \text{SNR}_t = \text{SNR}_t - \text{SNR}_{t-1}$, $\Delta \text{drift}_t = \text{drift}_t - \text{drift}_{t-1}$.
  - Rolling 1-hour baseline z-scores for SNR and drift.
  - Lag-1, lag-2, lag-5 autocorrelation of SNR and drift.
  - Empirical background anomaly rates: $P(|\Delta \text{SNR}| \ge 1, 2, 3, 5\,\text{dB})$ and $P(|\text{drift}| \ge 1, 2, 3\,\text{Hz/min})$ on quiet links.
  - Distance-binned ($1\text{--}2, 2\text{--}4, 4\text{--}7, 7\text{--}10\,\text{Mm}$) noise floors and Neyman-Pearson detectability of Model A & B physical perturbations against the empirical WSPR noise floor.

---

## 2. Pre-Registered Swarm Counts & Pass Gates

### Monte Carlo Swarm Counts
- **Synthetic aircraft-crossing trials:** $N_{\text{sig}} = 4{,}000$ ($\ge 3{,}000$ required) spanning:
  - $f \in \{7.0386, 10.1387, 14.0956\}\,\text{MHz}$
  - $D \in [1000, 10000]\,\text{km}$ (log-uniform / stratified across distance bins)
  - $\sigma_b \in [10^2, 10^4]\,\text{m}^2$ (log-uniform) and $A \in [200, 800]\,\text{m}^2$
  - Bistatic geometry (both general off-axis crossings and exact forward-scatter ray crossings), grazing/elevation angles, hop counts (1–4 hops), aircraft speed $v \in [220, 270]\,\text{m/s}$, and Nakagami-$m$ fading.
- **Quiet-ionosphere null trials:** $N_{\text{null}} = 4{,}000$ ($\ge 3{,}000$ required) with zero aircraft ($\rho = 0$) under matched ionospheric fading and AWGN conditions.

### Mandatory Synthetic Injection & Null Pass Gates (MUST pass BEFORE fetching empirical WSPR data)
1. **Gate I1 (Babinet = Fresnel Identity):** Model A bistatic radar equation with $\sigma_{\text{FS}} = 4\pi A^2/\lambda^2$ matches Fresnel-Kirchhoff $|\rho| = A/r_{F1}^2$ to $< 10^{-10}$ relative error across all frequencies and distances.
2. **Gate I2 (Strong-Reflector Injection — Model A):** Synthetic reflector with $\sigma_b = 10^{11}\,\text{m}^2$ at $D = 2000\,\text{km}$ produces $|\Delta \text{SNR}| \ge 2.0\,\text{dB}$ with $P_D > 0.95$.
3. **Gate I3 (WSPR-2 Baseband Injection — Model B):** Static coherent injection $\rho = 0.25$ recovers $\Delta \text{SNR} = +1.94 \pm 0.25\,\text{dB}$ (noiseless) and $P_D > 0.99$ at $\text{SNR}_0 = 0\,\text{dB}$; linear carrier drift injection of $+2.0\,\text{Hz/min}$ recovers $+2.0 \pm 0.25\,\text{Hz/min}$.
4. **Gate I4 (Null Calibration — Model B):** On $N_{\text{null}} \ge 3{,}000$ zero-aircraft trials, mean $\Delta \text{SNR} = 0.00 \pm 0.05\,\text{dB}$, mean $\Delta \text{drift} = 0.00 \pm 0.05\,\text{Hz/min}$, and false-alarm rate at $3\sigma$ matches nominal calibration within $2\times$.
5. **Gate I5 (Synthetic Time-Series Injection — Model C):** Before touching `db2.wspr.live`, Model C recovers $> 95\%$ of planted $+4\sigma$ SNR/drift anomalies in synthetic AR(1) WSPR streams and maintains calibrated false-alarm rates on pure AR(1) nulls.

---

## 3. Decision & Reporting Criteria
- Report exact physical upper bounds on $|\Delta \text{SNR}|$ (dB) and $|\Delta \text{drift}|$ (Hz/min) for Boeing 777-200ER across $1{,}000\text{--}10{,}000\,\text{km}$ for both general bistatic and optimal forward-scatter geometries.
- Report exact detectability probability $P_D$ vs distance at fixed $P_{FA} = 10^{-2}$ and $10^{-3}$ against both simulated ionospheric fading (Model B) and empirical quiet-day WSPR background statistics (Model C).
- Document every implicit assumption in `ASSUMPTIONS.md` with mathematical/numerical proof or concrete counterexample.
- Attack our own result in `GRIEF.md` (including extreme edge cases: aircraft directly over Tx/Rx at $10\,\text{km}$ range, resonant half-wave dipole/fuselage enhancement at $7/10/14\,\text{MHz}$, deep Rayleigh fade coincidence, multi-aircraft/meteor/ionospheric-wave confounders).
- Verify all unit + regression tests in `tests/` and reproduce identical deterministic numbers on a clean fresh-clone rerun.
