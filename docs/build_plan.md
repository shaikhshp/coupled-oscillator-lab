# Coupled Driven–Damped Oscillator Simulator
## Team implementation plan, feature checklist, and numerical specification

**Course:** Undergraduate Classical Mechanics I  
**Project:** Interactive numerical laboratory for coupled, driven, damped harmonic oscillators  
**Recommended stack:** Python 3, PySide6, PyQtGraph, NumPy, SciPy (analytical checks), pytest  
**Status:** Implementation plan; the program and results are **not yet claimed to exist**  
**Team:** Three people  
**Companion physics reference:** `physics_notes.tex` / `.pdf`  
**Theory:** T1–T5 are derived in the updated reference; actual validation and experimental results (T6) remain to be generated.

> **Working target:** Build a correct **two-mass simulator first**. Use matrix-based code from day one so we can extend to `N` masses, but do not make arbitrary `N` a prerequisite for the first working demo.

## 0. What we want the finished program to do

A user should be able to configure the physical system, choose what is enabled, choose initial conditions, run or pause a real-time animation, and inspect quantitative graphs that agree with both the governing equations and numerical validation tests.

The app should answer physical questions, not just draw moving blocks:

- How do two coupled oscillators exchange energy?
- What do the in-phase and out-of-phase normal modes look like?
- How do the two normal frequencies change as coupling increases?
- How do damping and driving modify transient motion and steady-state response?
- Which mass responds most strongly to a drive at a chosen frequency?
- Why can the **COM amplitude** be small even when the individual masses move strongly?
- How much mechanical energy has been injected by the drive and lost to damping?
- How accurately do Euler, Euler–Cromer, and RK4 reproduce conservation laws?

---

# Part I — scope and success criteria

## 1. Recommended scope tiers

### Tier A — required, physically complete demonstration

- [ ] Two horizontal masses with left/right wall springs and one coupling spring.
- [ ] Independent mass, spring, and grounded viscous damping parameters.
- [ ] Optional harmonic forcing on each mass at a shared drive frequency.
- [ ] User-specified positions and velocities at `t=0`.
- [ ] Custom, tested fixed-step **RK4** solver.
- [ ] Live animation of both masses and springs.
- [ ] Pause, resume, restart, simulation-speed and timestep controls.
- [ ] Live displacement/velocity plots, phase portraits, COM position/velocity.
- [ ] Total kinetic/potential/mechanical energy and damping-loss/input-work plots.
- [ ] Analytical normal-mode frequencies and a mode-excitation preset.
- [ ] At least one analytical resonance/amplitude curve.
- [ ] Automated tests against exact known solutions and energy identities.

### Tier B — strong finished semester project

- [ ] Configurable `N`-mass chain (e.g. `1–8` interactively; no hard-coded mass limit in physics engine).
- [ ] Fixed–fixed, fixed–free, and free–free boundary presets.
- [ ] Normal-mode shapes and mass-normalized modal coordinates.
- [ ] Coupling/damping/drive toggles independent of display overlays.
- [ ] Live velocity/force/drive arrows and COM marker.
- [ ] Frequency-response amplitudes and phases for **every mass and COM**.
- [ ] Numerical frequency sweep using time-domain integration and sinusoidal fit.
- [ ] Energy accounting residual and a numerical error panel.
- [ ] FFT spectrum for selected masses and COM.
- [ ] Euler and Euler–Cromer comparison mode.
- [ ] Presets, save/load configuration, CSV/PNG exports.

### Tier C — impressive optional features

- [ ] Drag a mass in the graphics scene to set its starting displacement.
- [ ] N-mass animation with dynamic spring layout.
- [ ] Experimental **coupling strength vs modal frequencies** plot.
- [ ] Split-view comparison of two parameter sets or integrators.
- [ ] Exact linear state-space solution (matrix exponential) as another benchmark.
- [ ] Coupling dashpots / damping between neighboring masses.
- [ ] Arbitrary periodic or impulse forces; drive phase difference.
- [ ] Live per-spring energy and individual-force inspection.
- [ ] Animated eigenmode shapes, phase-lag phasors, and modal participation.
- [ ] Record a demo video or export an animated GIF.
- [ ] Preset examples for antiresonance and free–free zero mode.

**Scope rule:** Finishing Tier A correctly is better than an unstable Tier C. If time is limited, cut features before cutting testing.

## 2. Definition of done

A graded demo is complete only if we can:

1. Run a two-mass animation without crashes or visible solver instability.
2. Explain and show exactly which equations the solver implements.
3. Calculate both undamped normal frequencies and excite their mode shapes.
4. Display per-mass **and COM** displacement, amplitude, frequency and phase information with correct units.
5. Show an energy-balance check for a conservative and a driven/damped case.
6. Generate a reproducible frequency-response plot and explain the peaks.
7. Compare at least two numerical solvers or timesteps using evidence.
8. Export a configuration and at least three labeled, report-quality figures.
9. Start the program from a clean environment using the documented instructions.
10. Have test results and known limitations ready for questions.

---

# Part II — physical and numerical model

## 3. Units and coordinate conventions

**Use SI units internally; convert only at the display layer.**

| Symbol | Meaning | Units | Input convention |
|---|---|---|---|
| `m[i]` | mass | kg | positive |
| `k_ground[i]` | spring anchoring mass `i` | N/m | nonnegative |
| `k_link[i]` | spring connecting masses `i` and `i+1` | N/m | nonnegative |
| `b_ground[i]` | velocity damping to fixed frame | N·s/m | nonnegative |
| `c_link[i]` | relative-velocity damper across a link | N·s/m | nonnegative |
| `x[i]` | displacement from static equilibrium | m | signed |
| `v[i]` | velocity | m/s | signed |
| `F_amp[i]` | harmonic drive amplitude | N | signed or nonnegative with phase convention |
| `phase[i]` | drive phase | rad | GUI may display degrees |
| `Omega` | drive angular frequency | rad/s | nonnegative |
| `f` | ordinary frequency | Hz | `f = Omega/(2π)` |
| `h` | solver timestep | s | positive |

**Important distinctions:** `x[i]` is a displacement, not the pixel position of a block; the GUI draws a base equilibrium coordinate plus a scaled `x[i]`. `ω_j` refers to **normal-mode angular frequencies**, while `Ω` refers to the **driving angular frequency**. FFT plots should normally show `f` in Hz; analytical response may show `Ω` in rad/s, with an explicit switch if desired.

## 4. Model equations

Baseline two-mass form:

\[
\begin{aligned}
m_1\ddot x_1+b_1\dot x_1+(k_1+k_c)x_1-k_cx_2 &= F_1(t),\\
m_2\ddot x_2+b_2\dot x_2+(k_2+k_c)x_2-k_cx_1 &= F_2(t).
\end{aligned}
\]

General `N`-mass matrix form:

\[
\boxed{M\ddot{\mathbf x}+C\dot{\mathbf x}+K\mathbf x=\mathbf F(t).}
\]

The matrix assembly should come from physical **links**, not a special case for `N=2`:

\[
M=\mathrm{diag}(m_i),\qquad
K=\mathrm{diag}(k_{\mathrm{ground},i})+B^T\mathrm{diag}(k_{\mathrm{link},i})B,
\]

\[
C=\mathrm{diag}(b_{\mathrm{ground},i})+B^T\mathrm{diag}(c_{\mathrm{link},i})B.
\]

`B` has a `-1` and `+1` in each row for the two masses joined by that link. Set `c_link` to all zeros in the initial implementation.

**Default drive:**

\[
F_i(t)=A_i\cos(\Omega t+\phi_i).
\]

This makes a single global drive frequency with a user-selectable amplitude and phase at each mass. It also supports negative effective force without adding another force model. A force impulse or chirp can be added as a separate implementation later.

### 4.1 Real-time state vector

For numerical integration, use

\[
\mathbf y=(\mathbf x,\mathbf v,W,Q)^T,
\]

where `W` is **cumulative work done by driving**, and `Q` is **cumulative dissipated energy**. Then

\[
\begin{aligned}
\dot{\mathbf x}&=\mathbf v,\\
\dot{\mathbf v}&=M^{-1}(\mathbf F-C\mathbf v-K\mathbf x),\\
\dot W&=\mathbf F^T\mathbf v,\\
\dot Q&=\mathbf v^TC\mathbf v.
\end{aligned}
\]

**Why integrate `W` and `Q` as extra state variables?** A simple trapezoidal rule applied after an RK4 step can make the measured energy residual look worse than the RK4 trajectory error itself. Integrating both with the **same RK4 stages** gives a more consistent validation diagnostic.

Initial conditions:

\[
\mathbf y(0)=(\mathbf x_0,\mathbf v_0,0,0)^T.
\]

**Computed observables** (never store redundant editable copies):

\[
T=\frac12\mathbf v^TM\mathbf v,\quad
V=\frac12\mathbf x^TK\mathbf x,\quad E=T+V,
\]

\[
E_{\mathrm{bal}}=E(t)-E(0)-W(t)+Q(t).
\]

The center-of-mass (COM) observables are

\[
x_{\mathrm{CM}}=\frac{\sum_i m_ix_i}{\sum_i m_i},\qquad
v_{\mathrm{CM}}=\frac{\sum_i m_iv_i}{\sum_i m_i}.
\]

A useful additional decomposition is

\[
T_{\mathrm{CM}}=\tfrac12\left(\sum_i m_i\right)v_{\mathrm{CM}}^2,
\qquad T_{\mathrm{internal}}=T-T_{\mathrm{CM}}\ge0.
\]

**Do not label `T_CM` as a complete "COM energy" without deriving an appropriate potential.** For an anchored chain, external wall forces mean the COM is generally not a free oscillator and its motion cannot always be assigned an independent conserved mechanical energy.

### 4.2 Force components to display

At any state:

- `F_spring = -K @ x` (vector of net spring forces on masses).
- `F_damping = -C @ v` (vector of net damping forces).
- `F_drive = drive(t)`.
- `F_total = F_spring + F_damping + F_drive`.
- `acceleration = F_total / masses` (elementwise).

For detailed force inspection, separately calculate grounded spring forces and each neighboring link force. A spring between `i` and `i+1` has extension `x[i+1] - x[i]`, and opposite reaction forces on each mass. Verify the signs numerically for a simple stretched link.

## 5. Two-mass preset for implementation and tests

**Recommended default—not a measured result:**

```yaml
system:
  count: 2
  mass_kg: [1.0, 1.0]
  spring_ground_N_per_m: [9.0, 9.0]
  spring_link_N_per_m: [4.0]
  damping_ground_Ns_per_m: [0.20, 0.20]
  damping_link_Ns_per_m: [0.0]
  drive_amplitude_N: [1.0, 0.0]
  drive_phase_rad: [0.0, 0.0]
  drive_omega_rad_per_s: 3.0
initial_state:
  x_m: [0.10, 0.0]
  v_m_per_s: [0.0, 0.0]
numerics:
  integrator: rk4
  timestep_s: 0.005
```

In the **conservative** version of this example (`b=0`, no drive), the exact normal frequencies are

\[
\omega_s=\sqrt{9/1}=3\ \mathrm{rad/s},\qquad
\omega_a=\sqrt{(9+2\cdot4)/1}=\sqrt{17}\approx4.1231\ \mathrm{rad/s}.
\]

These values are excellent regression tests. For the symmetric in-phase preset, use `x0 = [0.1, 0.1]`, `v0 = [0,0]`; for the antisymmetric preset, `[0.1, -0.1]`. **Disable damping and drive for pure-mode demonstrations.**

## 6. Numerical methods

### 6.1 RK4 as default

- [ ] Implement `rhs(t, y, config)` without any Qt imports.
- [ ] Implement `rk4_step(rhs, t, y, h)`.
- [ ] Use floating-point arrays of a documented dtype (e.g. `float64`).
- [ ] Integrate both trajectory and power-integral states.
- [ ] Use arrays rather than hand-written `x1`, `v1`, `x2`, `v2` computations.
- [ ] Unit-test the solver on `x'' + ω²x = 0`.

Pseudocode:

```python
# Only the interface / sequence is specified here; tested source comes later.
k1 = rhs(t, y, config)
k2 = rhs(t + h/2, y + (h/2)*k1, config)
k3 = rhs(t + h/2, y + (h/2)*k2, config)
k4 = rhs(t + h, y + h*k3, config)
y_next = y + (h/6)*(k1 + 2*k2 + 2*k3 + k4)
```

**Do not update UI widgets from inside `rhs` or the integrator.**

### 6.2 Comparison methods

- [ ] Euler `y_next = y + h*rhs(t,y)`.
- [ ] Euler–Cromer: update velocity before position. Specify exactly how damping/drive and the integrated `W`,`Q` variables are approximated.
- [ ] Optional velocity Verlet only for the **conservative, velocity-independent force** case; it is not a universal drop-in for velocity-dependent damping.
- [ ] Use SciPy `solve_ivp` only as a secondary reference/validation solver if helpful.
- [ ] Report where each numerical method is applicable, rather than calling any method unconditionally "more physical."

### 6.3 Time-step selection

The highest normal frequency and the drive frequency set the fastest physical scale:

\[
\omega_{\mathrm{fast}}=\max(\max_j\omega_j,\Omega).
\]

A starting guideline is to use many numerical steps per fastest period, for example **at least 50–100 steps as a first pass**, and then verify convergence. This is not a general stability proof; stiff/highly damped regimes may demand smaller steps or a different solver. An explicit method can still become unstable for too-large timesteps.

- [ ] Default `h = 0.005 s` for the sample preset.
- [ ] Offer advanced timestep editing.
- [ ] Detect nonfinite states or unreasonable growth; stop the run with an error rather than plotting nonsense.
- [ ] Run a benchmark with `h`, `h/2`, and `h/4`.
- [ ] Check RK4 global error scaling in a known smooth problem.
- [ ] Display the current simulated seconds, number of substeps, and selected method.

### 6.4 Real-time clock vs simulation time

**Separate four concepts:** solver step `h`, visual refresh interval, simulation speed multiplier, and elapsed wall-clock time.

Example: one screen update every ~16 ms and a solver step of `0.005 s`. Use an accumulator to decide how many `h`-steps correspond to the selected simulated elapsed time. Qt timer callbacks can arrive irregularly, so never assume the callback interval is exact.

```text
QTimer GUI tick (~60 Hz target)
   ↓
read elapsed monotonic wall time
   ↓
accumulator += elapsed * playback_speed
   ↓
while accumulator >= h and steps < safety_budget:
    model.step(h)
    accumulator -= h
   ↓
update scene + plotted curves once
```

If computations cannot keep up, display a "simulation behind real time" warning. Avoid silently dropping physics steps. A pause should freeze simulation time and the animation. Single-step should perform exactly one solver step while paused.

### 6.5 Parameter changes during the simulation

**Recommendation for v1:** Changes to masses, spring constants, damping coefficients, topology, or solver timestep are **pending** until the user presses **Apply + Restart**. This keeps the state/energy history interpretable.

- [ ] Mark edited fields as pending while running.
- [ ] Keep `Pause` and `Restart` accessible.
- [ ] Validate all parameters before applying.
- [ ] Reset `W`, `Q`, `E0`, plot history, and simulation clock on restart.
- [ ] Optional advanced live updates only after defining behavior and adding vertical event markers.

If spring constants change mid-motion, the potential energy itself changes even without a drive; the simple equation `E(t)-E(0) = W-Q` is then incomplete unless **parameter-change work** is accounted for. Avoid this inconsistency in the first version.

---

# Part III — analysis functions and plots

## 7. Normal modes

For the **undamped, unforced** model, solve

\[
K\phi_j=\omega_j^2M\phi_j.
\]

Use `scipy.linalg.eigh(K, M)` for a symmetric generalized eigenvalue problem. It returns real eigenvalues/eigenvectors for appropriate positive-definite `M` and symmetric `K`. Alternatively use a mass-weighted symmetric matrix with `numpy.linalg.eigh`:

\[
\widetilde K=M^{-1/2}KM^{-1/2}.
\]

- [ ] Solve and sort eigenpairs by increasing `ω²`.
- [ ] Clip tiny *round-off-sized* negative eigenvalues to zero only when justified; do **not** hide significant negative eigenvalues.
- [ ] Confirm `Phi.T @ M @ Phi ≈ I`.
- [ ] Confirm `K @ Phi ≈ M @ Phi @ diag(omega**2)`.
- [ ] Establish a deterministic sign convention for displaying eigenvectors (sign is physically arbitrary).
- [ ] Compute modal displacements `q = Phi.T @ M @ x` and speeds `qdot = Phi.T @ M @ v`.
- [ ] Support **Excite mode j**: `x0 = A * Phi[:, j] / max(abs(Phi[:, j]))`, `v0=0`.
- [ ] Display mode frequency in **rad/s and Hz**.
- [ ] If all external springs are zero, handle `ω=0` as a valid rigid-translation mode.

**GUI panels:** animated shape selector, frequency table, mode-shape bar chart, `q_j(t)` and modal energy curves. The exact undamped eigenmodes remain a useful basis with damping/drive, but modal amplitudes can interact if the damping matrix is not diagonal in that basis. Explain this in a tooltip.

## 8. Analytical frequency response (instantaneous parameter analysis)

With harmonic driving vector `Fhat` at angular frequency `Ω`, solve

\[
D(\Omega)\widehat X=\widehat F,
\quad
D(\Omega)=K-\Omega^2M+i\Omega C.
\]

- [ ] Build `Fhat[i] = amplitude[i] * exp(1j * phase[i])`.
- [ ] Evaluate `np.linalg.solve(D, Fhat)` for every frequency in the sweep.
- [ ] Flag singular or ill-conditioned systems; don't present infinite response as finite.
- [ ] Compute per-mass amplitudes `abs(Xhat[i])` and phases `angle(Xhat[i])`.
- [ ] Compute COM complex response **before** taking the magnitude:

  \[
  \widehat X_{\mathrm{CM}}=\frac{\sum_i m_i\widehat X_i}{\sum_i m_i},\qquad A_{\mathrm{CM}}=|\widehat X_{\mathrm{CM}}|.
  \]

  **Never** substitute `weighted average(abs(Xhat))`: phase cancellation is part of the COM physics.

- [ ] Compute relative/internal response `Xhat[i+1]-Xhat[i]` if that view is enabled.
- [ ] Show where the selected drive frequency lies on the response curve.
- [ ] Draw vertical guidelines at the undamped normal-mode frequencies, explicitly labeled as **normal modes**, not automatically as exact peak positions.
- [ ] Provide linear and optional logarithmic amplitude scales.
- [ ] Plot phase vs frequency, possibly with unwrap toggle; phase of a vanishing signal is undefined.
- [ ] Generate curves quickly in a background worker if a very large sweep is requested.

**Amplitude chart required series:** `A_1(Ω), A_2(Ω), ..., A_N(Ω), A_CM(Ω)` with individual visibility toggles. Phase chart: corresponding `φ_i(Ω)` and optional COM phase. For `N>8`, avoid forcing every line to be simultaneously visible; let the user select masses.

## 9. Numerical frequency sweeps (real ODE integration)

The analytical complex response gives the theoretical steady state; a separate numerical sweep tests the *actual time-integrator solution*.

Per frequency `Ω_k`:

1. Copy/freeze the same system parameters and forcing locations.
2. Use a reproducible initial state (usually rest) and reset the numerical clock.
3. Integrate a transient-removal period. For weak damping this may be many cycles.
4. Verify or warn about insufficient settling.
5. Sample a fixed integer number of complete drive cycles at a constant rate.
6. Fit each selected `x_i(t)` using `a cos(Ωt) + b sin(Ωt) + c`.
7. Convert to amplitude `sqrt(a²+b²)` and phase `atan2(-b, a)` under the chosen `e^{iΩt}` convention.
8. Compute the COM signal from **instantaneous mass-weighted positions**, then fit it separately.
9. Record numerical results and compare against direct complex-response predictions.
10. Report warnings rather than silently accepting a bad fit.

Use `numpy.linalg.lstsq` for the three-column design matrix. Include a fit residual or goodness-of-fit measure. Damping that is too weak may prevent a unique driven steady state over a reasonable duration; the UI should explain that limitation. At `Ω=0`, the trigonometric fit is degenerate; handle the static response separately (`K X = F` when invertible).

**Worker design:** `FrequencySweepWorker(QObject)` + `QThread`, using signals for `progress`, `result`, `warning`, `finished`, and `failed`. Support Cancel. Never touch Qt plot widgets from the worker thread. Ignore late results if the user has since changed the parameters (`config_hash` or generation ID).

**Plots:** analytical response as smooth solid curves; measured numerical points or dashed curves as comparison. Include a chart of relative amplitude error (where theoretical amplitude is not effectively zero) and phase difference on meaningful signals.

## 10. Frequency spectra / FFT

A frequency spectrum answers "what frequencies are present in this sampled signal?" It is **not** identical to a normal-mode calculation or a drive-frequency slider.

- [ ] Record uniformly sampled `x_i(t)`, `v_i(t)` and COM signal.
- [ ] Choose a selected time interval and report its duration `T` and sample spacing `Δt`.
- [ ] Optionally remove the mean (DC) and apply a Hann window; note how windowing changes amplitude interpretation.
- [ ] Compute `np.fft.rfft` and `np.fft.rfftfreq`.
- [ ] Label horizontal axis in Hz, with a user toggle for `rad/s` (`2πf`).
- [ ] Explain resolution `Δf ≈ 1/T` and Nyquist frequency `f_N=1/(2Δt)`.
- [ ] Show spectra for one mass, selected multiple masses, or COM.
- [ ] Overlay markers at the undamped natural frequencies when scientifically appropriate.
- [ ] Support log y-scale if amplitudes span several orders of magnitude.

**Caveat:** At long times in a linear, damped system driven by a single sinusoid, the steady response generally oscillates at the **drive frequency**. A transient FFT may show natural modes that disappear as transients decay. The UI must distinguish **transient spectrum**, **steady-state spectrum**, and **theoretical normal frequencies**.

## 11. Time plots and phase space

### Time-series tab

- [ ] Positions `x_i(t)` for selectable masses; user can also show `x_CM(t)`.
- [ ] Velocities `v_i(t)` and `v_CM(t)`.
- [ ] Optional accelerations and force components.
- [ ] Highlight the most recently simulated time.
- [ ] Sliding-window mode (e.g. past 15 or 30 simulated seconds) plus full-history mode.
- [ ] Pause → zoom/pan/inspect exact values.
- [ ] Show legends with units and consistent mass labels/colors.

### Phase-space tab

- [ ] For each mass: `(x_i, v_i)` in a selectable or tiled phase portrait.
- [ ] For COM: `(x_CM, v_CM)` in its own phase portrait.
- [ ] Optional internal coordinate: `(x_{i+1}-x_i, v_{i+1}-v_i)`.
- [ ] Time-gradient or fading history if performance allows.
- [ ] Current-state marker and direction arrow.
- [ ] Equal-area/auto-range options; axes must show correct units.

**Teaching examples:** conservative single mode → closed curve; damping without drive → inward spiral; damped driven steady state → attracting periodic orbit. Because coupled motion combines frequencies, a single-mass projection may show beats and more complicated loops even though the full system is linear.

## 12. Energy dashboard

**At minimum display both instantaneous powers and cumulative energies.**

- [ ] Total `T(t)`, `V(t)`, `E(t)`.
- [ ] Optional breakdown: outer springs, each link spring, kinetic per mass.
- [ ] `P_drive(t)` and `P_loss(t)` (W).
- [ ] `W_drive(t)` and `Q_loss(t)` (J).
- [ ] Energy accounting comparison: `E(t)` and `E0 + W_drive - Q_loss`.
- [ ] Residual `E_balance(t)` and normalized residual `E_balance / max(E_scale, ε)`.
- [ ] COM kinetic `T_CM` and internal kinetic `T_internal`, labeled precisely.
- [ ] Current numerical method, timestep, and warning state.
- [ ] Crosshair/hover readout at selected time.

**Do not plot `Q_loss` as negative energy lost** if the rest of the UI treats it as a positive cumulative quantity. Keep the sign convention consistent: `P_loss ≥ 0`, `Q_loss ≥ 0`, `E = E0 + W_drive - Q_loss`. If a user turns off driving but leaves damping on, energy should drop or remain constant (never increase for a physically valid positive semidefinite `C`).

## 13. Compare analytical vs numerical frequency-domain information

The Frequency/Response workspace should distinguish four quantities and show them in separate lanes or labels:

| Quantity | Comes from | What it means |
|---|---|---|
| `ω_j` | `eigh(K,M)` | natural-mode angular frequency of the **undamped** system |
| `Ω` | user control | external driving angular frequency |
| `f` spectral peaks | FFT of sampled trajectory | frequencies actually present in the chosen time window |
| `A_i(Ω)`, `A_CM(Ω)` | complex response or numerical fit | magnitude of **steady-state displacement** at selected driving frequency |

The user should never have to guess whether a peak is a mode, a transient frequency, or the external drive.

---

# Part IV — PySide6 GUI and interaction design

## 14. Recommended main window

```text
┌───────────────────────────────────────────────────────────────────────────────┐
│ Coupled Oscillator Lab    [Preset ▼] [Save] [Load] [Export] [Help]          │
├──────────────────────────────────────────────────┬────────────────────────────┤
│  LIVE PHYSICAL SCENE                             │  SYSTEM / PARAMETERS       │
│                                                  │  N [2]  Boundary [fixed]   │
│  WALL ~~~~ [m1] ~~~~ [m2] ~~~~ WALL               │  mass table                │
│         →v1            ←v2                       │  spring/damping table      │
│      ↑ drive arrows / COM marker                 │  drive/phase table         │
│                                                  │  initial x/v table         │
│  time 8.42 s | speed 1.0x | RK4 | h=0.005 s      │  show/hide overlays        │
│                                                  │  [Apply + Restart]         │
├──────────────────────────────────────────────────┴────────────────────────────┤
│ [Run/Pause] [Restart] [Step] [Slow] [1x] [Fast]  [Status / warnings]        │
├───────────────────────────────────────────────────────────────────────────────┤
│ Time | Energy | Phase Space | Modes | Response | FFT | Diagnostics | Compare │
│                                                                               │
│              interactive PyQtGraph plot area                                 │
│                                                                               │
└───────────────────────────────────────────────────────────────────────────────┘
```

Use **QMainWindow**, central **QSplitter** for the scene/controls, a bottom **QTabWidget** or docked plots, a status bar, and a `QToolBar` for primary playback actions. Save a default layout that is readable on a laptop. Panels should be resizable and do not need fixed pixel coordinates.

## 15. Physical animation panel (Qt Graphics View)

**Technology:** `QGraphicsScene` + `QGraphicsView`. Create persistent scene items for walls, masses, spring polylines, optional dampers/force arrows, background axis, and COM marker. At each frame only update their geometry; avoid destroying/recreating every graphics object.

### Required scene features

- [ ] Fixed left/right wall drawings (or hide a wall if the boundary is free).
- [ ] All masses labeled by index, with visual size reasonably reflecting mass (with clamped scaling so a huge mass does not dominate the scene).
- [ ] All available springs, with live extension/compression shown by coil geometry.
- [ ] Highlight the actively driven mass(es).
- [ ] Optional visual damping marker/element per mass.
- [ ] Equilibrium-position ghost or dashed line.
- [ ] Actual numerical displacement expressed in the tooltip.
- [ ] Smooth 30–60 Hz UI refresh target, independently of numerical timestep.
- [ ] Responsive sizing, zoom, and auto-fit.
- [ ] COM indicator at its correct mass-weighted location.
- [ ] Separate visual scale controls for positions, arrows, and time.
- [ ] Optional acceleration, net spring force, damping force, and drive force arrows.

### Animation coordinate mapping

```python
scene_x[i] = equilibrium_pixel_x[i] + pixels_per_meter * state.x[i]
```

Keep the visual scaling separate from physics. A one-meter displacement is generally much larger than a pedagogical spring drawing permits. **Do not apply image collision logic** to the ODE in v1. If graphics blocks overlap because the scale is too large, warn or auto-rescale; do not silently fake elastic collisions.

### Arrow overlays

- `Velocity`: direction and magnitude per mass (`m/s`).
- `Acceleration`: direction and magnitude (`m/s²`).
- `Net force`: resultant Newton force (`N`).
- `Drive`: external harmonic force (`N`), preferably a distinct visual style.
- `Damping`: force opposing local (or relative) motion.
- `Spring`: net elastic force or optional individual link forces.

Each overlay must include a key and scale. Offer a normalized arrow-length mode for readability **but make clear that normalized lengths do not show true magnitude**.

## 16. Parameter and feature controls

### Physical setup (changes physics)

- [ ] Number of masses `N` (spinbox; MVP fixed at 2).
- [ ] Boundary preset: fixed–fixed / fixed–free / free–free.
- [ ] Mass table: `m_i` (kg).
- [ ] Ground-spring table: `k_ground[i]` (N/m).
- [ ] Link-spring table: `k_link[i]` (N/m).
- [ ] Ground damping table: `b_ground[i]` (N·s/m).
- [ ] Optional link damping table: `c_link[i]` (N·s/m).
- [ ] Global drive frequency `Ω` (rad/s) and optional Hz display.
- [ ] Per-mass drive amplitude `A_i` (N) and phase `φ_i` (deg displayed, rad internally).
- [ ] Global toggles `Enable coupling`, `Enable damping`, `Enable driving`.
- [ ] Initial-condition table: `x_i(0)` and `v_i(0)`.
- [ ] Presets: one-mode, beating, high damping, resonance, free–free.

**Important:** A checkbox such as `Enable damping` should set the **effective** damping coefficients to zero during that run without deleting saved parameter values. When re-enabled, the previous values reappear. Distinguish physical toggles from display toggles.

### Display-only controls (do not alter physics)

- [ ] Show/hide velocity vectors.
- [ ] Show/hide acceleration, net force, damping-force, and drive-force vectors.
- [ ] Show/hide spring labels and force values.
- [ ] Show/hide COM and equilibrium markers.
- [ ] Show/hide trails/temporal history.
- [ ] Choose masses visible in each plot and whether to include COM.
- [ ] Choose rad/s or Hz for frequency axes.
- [ ] Choose graph history window and auto/manual axis ranges.
- [ ] Change playback speed without changing the physical time step.

### Input ergonomics

Use a `QDoubleSpinBox` for precise numbers and an optional slider for intuitive exploration. A parameter row should show label, units, current value, bounds, and whether editing requires restart. Use logarithmic mapping for quantities spanning orders of magnitude (e.g. damping) rather than a linear slider that is difficult to control near zero.

## 17. Initial-condition editor

The initial conditions are a major educational feature, not a hidden file setting.

- [ ] Editable table of `x0[i]` and `v0[i]`.
- [ ] Preset: equilibrium/at rest.
- [ ] Preset: displace only mass 1.
- [ ] Preset: symmetric/in-phase normal mode.
- [ ] Preset: antisymmetric/out-of-phase normal mode.
- [ ] Preset: selected eigenmode `j` (general `N`).
- [ ] Optional drag-a-mass while paused, then "release" to start.
- [ ] Optional random initial displacement using a recorded seed.

When mode-excitation is selected, update initial conditions from the current eigenvectors, not from hard-coded `[1,1]` except in the symmetric two-mass special case. Allow the user to tune the mode amplitude after selection.

## 18. Playback and state transitions

Define an explicit controller state machine:

```text
STOPPED --Run--> RUNNING --Pause--> PAUSED --Run--> RUNNING
   ^                  |                    |
   |                  +----Restart---------+
   +-----------------------Restart---------+
PAUSED --Single Step--> PAUSED (one h increment)
any state --Apply + Restart--> STOPPED with new config
```

- [ ] A button must reflect the actual state (Run vs Pause).
- [ ] Restart returns the exact stored initial state and clears logs.
- [ ] Single step works only while paused.
- [ ] Changing the preset validates and reinitializes the model.
- [ ] A simulation error stops the timer and surfaces a readable message.
- [ ] Closing the app cancels or joins worker threads safely.
- [ ] A long-running frequency sweep can be canceled without freezing the GUI.

## 19. Tabs and windows: complete inventory

| Page | Required data and displays | Controls | Tier |
|---|---|---|---|
| **Live Simulation** | Animated masses/springs, labels, COM marker, velocity arrows, drive arrows | speed, pause, overlays, zoom | A |
| **Time Domain** | `x_i(t)`, `v_i(t)`, `x_CM(t)`, `v_CM(t)` | select masses/COM, window | A |
| **Energy & Power** | `T,V,E`, drive input power, damping loss power, `W,Q`, energy residual | curve selection, normalized error | A |
| **Phase Space** | `(x_i,v_i)` for each mass, `(x_CM,v_CM)`, optional internal coordinate | multi-select, trails | A |
| **Normal Modes** | frequencies, mode shapes, mode excitation, `q_j(t)` | mode selector, overlay | A/B |
| **Frequency Response** | analytic amplitude and phase for each mass and COM, drive-frequency cursor, mode markers | sweep range, mass toggles, phase unwrap | B |
| **Numerical Sweep** | measured amplitude/phase points over analytic curves, error metrics | launch/cancel, progress, settle rules | B |
| **FFT/Spectrum** | spectrum per mass and COM, peak markers | window selection, Hz/rad/s, DC/windowing | B |
| **Diagnostics** | timestep, integrator, energy balance, solver convergence, performance | compare h, test preset | B |
| **Compare** | two synchronized parameter sets or two integrators | duplicate run, pin experiment | C |

For laptop usability, **Normal Modes** and **Numerical Sweep** can initially live as subtabs under a larger **Analysis** tab. A separate "settings" dialog can hold infrequently used expert controls.

## 20. GUI polish checklist

- [ ] Window opens to the sample two-mass system without requiring the user to set every field.
- [ ] Dark and light palettes both have adequate plot contrast.
- [ ] All axes show units and legends; no unlabeled lines.
- [ ] Consistent colors for the same mass across scene and plots.
- [ ] COM has its own consistent distinct line style.
- [ ] Tooltips explain terms like eigenmode, drive phase, damping, and steady state.
- [ ] Floating-point input uses a sensible number of decimals/scientific notation when needed.
- [ ] Disabled controls explain why they are disabled.
- [ ] Presets and graph exports use meaningful names.
- [ ] The status bar shows simulation time, method, timestep, and warnings.
- [ ] Do not create dozens of persistent plot curves the user never selected.
- [ ] Layout looks usable at typical 1366×768 laptop resolution.
- [ ] Animation stays smooth while short analytical computations update.

---

# Part V — software organization and implementation interfaces

## 21. Suggested repository layout

```text
coupled-oscillator-lab/
├── README.md
├── pyproject.toml
├── requirements.txt                 # optional, lock via uv/pip-tools if desired
├── LICENSE                         # decide before public release
├── docs/
│   ├── physics_notes.tex
│   ├── build_plan.md
│   ├── model_decisions.md
│   └── figures/
├── src/oscillator_lab/
│   ├── __init__.py
│   ├── app.py                       # Qt application entry point
│   ├── physics/
│   │   ├── config.py                # immutable config dataclasses + validation
│   │   ├── matrices.py              # M, C, K assembly
│   │   ├── forces.py                # drive vector, force decomposition
│   │   ├── ode.py                   # rhs and observables
│   │   ├── integrators.py           # Euler, Euler-Cromer, RK4
│   │   └── simulator.py             # time/state, stepping, reset
│   ├── analysis/
│   │   ├── modes.py                 # eigenfrequencies and eigenvectors
│   │   ├── energy.py                # T, V, P, W, Q, residual
│   │   ├── com.py                   # COM and internal coordinates
│   │   ├── response.py              # complex harmonic response
│   │   ├── steady_state.py          # fit amplitude/phase
│   │   ├── sweep.py                 # batch numerical frequency sweep
│   │   └── spectrum.py              # FFT
│   ├── gui/
│   │   ├── main_window.py           # layout, toolbars, tabs
│   │   ├── controller.py            # playback state machine
│   │   ├── oscillator_scene.py      # persistent graphics objects
│   │   ├── parameter_panel.py       # tables, sliders, validation
│   │   ├── initial_conditions.py
│   │   ├── tabs/
│   │   │   ├── time_tab.py
│   │   │   ├── energy_tab.py
│   │   │   ├── phase_tab.py
│   │   │   ├── modes_tab.py
│   │   │   ├── response_tab.py
│   │   │   ├── spectrum_tab.py
│   │   │   └── diagnostics_tab.py
│   │   └── workers.py              # QObject/QThread wrappers
│   └── io/
│       ├── presets.py              # preset definitions
│       ├── config_json.py          # load/save schema
│       └── export.py               # CSV and figures
├── tests/
│   ├── test_matrix_assembly.py
│   ├── test_exact_sho.py
│   ├── test_integrators.py
│   ├── test_normal_modes.py
│   ├── test_energy_balance.py
│   ├── test_com.py
│   ├── test_frequency_response.py
│   ├── test_steady_state.py
│   └── test_gui_smoke.py
└── examples/
    ├── conservative_two_mass.json
    ├── beating.json
    ├── driven_damped.json
    └── resonance_comparison.json
```

The key architectural rule: **no PySide6 or PyQtGraph imports in `physics/` or `analysis/`.** This lets us run and test the mechanics without starting a GUI and allows future replacements for the GUI.

## 22. Core data types and contracts

Use `dataclass(frozen=True)` or a similarly well-defined immutable configuration with validated arrays. Keep state and config separate.

```python
@dataclass(frozen=True)
class SystemConfig:
    masses: np.ndarray             # (N,), kg
    k_ground: np.ndarray           # (N,), N/m
    k_link: np.ndarray             # (N-1,), N/m
    b_ground: np.ndarray           # (N,), Ns/m
    c_link: np.ndarray             # (N-1,), Ns/m
    drive_amplitude: np.ndarray    # (N,), N
    drive_phase: np.ndarray        # (N,), radians
    drive_omega: float             # rad/s

@dataclass(frozen=True)
class InitialConditions:
    x0: np.ndarray                 # (N,), m
    v0: np.ndarray                 # (N,), m/s

@dataclass
class SimulationState:
    t: float                       # simulated seconds
    y: np.ndarray                  # shape (2*N + 2,), includes W,Q
```

**Design choices:**

- Keep arrays frozen by convention or copy them at the public API boundary; `frozen=True` on a dataclass does **not** make NumPy arrays inside it immutable.
- `N` is derived from `len(masses)` rather than stored independently.
- Validate shapes, finite values, positivity/nonnegativity and reasonable GUI bounds.
- The boundary dropdown produces a set of `k_ground` values; the physics engine does not need a special `boundary_type` branch.
- For the first version, all drives share one `Omega`; phase and amplitude vary by mass.
- Keep user-facing degrees separate from stored radians.

### Required interfaces

```python
make_matrices(config) -> (M, C, K)
drive_force(t, config) -> ndarray[N]
force_breakdown(t, x, v, config) -> ForceDiagnostics
rhs(t, y, config) -> ndarray[2*N+2]
rk4_step(rhs_fn, t, y, dt, config) -> ndarray[2*N+2]
observables(t, y, config, cached_matrices) -> Observables
normal_modes(config) -> ModeResult
harmonic_response(config, omega_grid) -> ResponseResult
fit_steady_state(t_samples, x_samples, omega) -> FitResult
run_frequency_sweep(config, settings, cancel_token) -> SweepResult
```

Add exact docstrings for shapes/units, and write interface tests **before** the UI uses these functions. If the team changes an API, update the contract and tests in the same commit.

## 23. Class responsibilities

**`SystemConfig`**: Parameters only; no simulation history or widgets.  
**`MatrixAssembler` / `make_matrices`**: `M,C,K`; validates matrix symmetry and shapes.  
**`Simulator`**: Current `t,y`, selected integrator, reset and step; owns `E0`, but does not own GUI.  
**`AnalysisService`**: Normal modes, energy data, response curves and FFT. It can operate on saved snapshots or arrays.  
**`HistoryBuffer`**: Rolling time/observables arrays; optional full recording for export.  
**`SimulationController` (GUI)**: State machine and Qt timer; converts user actions into physics calls.  
**`OscillatorScene`**: Graphics only; maps physical positions into drawing coordinates.  
**`PlotTab` classes**: Create curves once and update them through `setData`.  
**`FrequencySweepWorker`**: Runs longer calculations off the main GUI thread, reports progress and results via signals.  
**`PresetRepository`**: Named, reproducible configurations and initial conditions.

## 24. Plot performance and history storage

- [ ] Simulation state is integrated at `h` independent of the UI refresh.
- [ ] Cache render snapshots (e.g. up to ~60/s), rather than plotting every RK4 substep.
- [ ] Keep full-resolution data only if the user requests recording or it is needed for an analysis batch.
- [ ] Use ring buffers for live plots to avoid unlimited memory growth.
- [ ] Create `PlotDataItem` objects once; update data with `setData(...)`.
- [ ] Limit the number of simultaneously visible curves for a large chain.
- [ ] Throttle expensive eigenvalue/response recalculations; recompute when **parameters change**, not every animation frame.
- [ ] Keep static response curves cached by config and frequency grid.
- [ ] Schedule numerical sweeps outside the UI thread.

For modest `N`, Python+NumPy is sufficient; profile before introducing Numba, multiprocessing, or C++.

## 25. Data export and reproducibility

- [ ] Save/load **versioned JSON** configurations (`schema_version`, units, arrays, initial conditions, solver settings).
- [ ] Export time-history data as CSV (one row per saved sample; named columns with units).
- [ ] Export analytical and numerical frequency-response tables separately.
- [ ] Export PNG/SVG figures with axes labels and parameter provenance.
- [ ] Display/copy a compact "experiment settings" summary.
- [ ] Include run metadata (integrator, `h`, initial state, start/stop simulated time, relevant options).
- [ ] Avoid relying on files saved in temporary absolute paths.
- [ ] Optional "replay last run" by saving configuration + initial state + run duration and reproducible solver options.

**Separate configuration state from visualization preferences.** If someone loads the same physical preset on a different computer, it should reproduce the numerical experiment even if their window layout/theme differs.

---

# Part VI — validation and experiments

## 26. Automated physics tests

### Matrix assembly

- [ ] `N=1`: `K=[k_ground]`, `C=[b_ground]`, correct zero-length link arrays.
- [ ] `N=2`: exact matrix entries as in the theory document.
- [ ] `N=3`: compare `-Kx` to manually derived spring forces.
- [ ] `K` and `C` symmetric; for valid coefficients, quadratic forms nonnegative.
- [ ] Free–free case: `K @ ones(N) ≈ 0` and lowest mode `ω ≈ 0`.
- [ ] Verify internal link forces sum to zero.

### Time-domain solver

- [ ] Exact single SHO: `x(t)=A cos(ωt)+v0/ω sin(ωt)` for positive `ω`.
- [ ] With `k=0`, `b=0`, `F=0`: free particle `x(t)=x0+v0*t`.
- [ ] Pure symmetric two-mass mode remains symmetric.
- [ ] Pure antisymmetric two-mass mode remains antisymmetric.
- [ ] Reducing timestep improves an exact-solution benchmark.
- [ ] For conservative motion, total energy remains approximately constant and its error converges.
- [ ] For undriven damped motion, `E(t)` is nonincreasing to solver tolerance.
- [ ] For driven/damped motion, `E(t) ≈ E0+W-Q`.
- [ ] `Q(t)` remains nondecreasing for physical damping.
- [ ] `NaN`, `Inf`, invalid masses, and invalid shapes are rejected or stop safely.

### COM and analysis

- [ ] In-phase symmetric mode: COM follows mass displacement.
- [ ] Antisymmetric equal-mass mode: COM displacement is zero (to numerical precision).
- [ ] Free–free, no drive: COM velocity is constant because no external forces act.
- [ ] Analytic normal frequencies match `sqrt(k/m)` and `sqrt((k+2kc)/m)` in symmetric case.
- [ ] The normal-mode mass-orthogonality residual is small.
- [ ] Fit a synthetic sinusoid with known amplitude/phase; recover both accurately.
- [ ] Analytic complex response solves `D @ Xhat ≈ Fhat`.
- [ ] Time-domain steady-state response converges to the analytic result for a well-damped sample.
- [ ] COM frequency response uses complex mass-weighted displacement before absolute value.

### GUI smoke tests

- [ ] Launch and close application cleanly.
- [ ] Run/Pause/Step/Restart state transitions.
- [ ] Invalid inputs show an error instead of crashing.
- [ ] Loading a preset updates both controls and scene.
- [ ] Hiding graphs does not alter physics state.
- [ ] Applying changed parameters restarts and clears energy bookkeeping.
- [ ] Worker cancellation and app shutdown do not hang.

## 27. Quantitative numerical comparisons

For the final paper/presentation, capture a fixed set of reproducible runs:

**Experiment A — Normal-mode splitting:** vary `k_c`, compute `ω_1, ω_2` analytically, verify against numerical oscillation frequencies. Plot both against coupling. Explain why the symmetric mode is independent of `k_c` for the special equal-mass/outer-spring model.

**Experiment B — Beating and exchange:** with damping and drive disabled, displace only mass 1. Plot `x1`, `x2`, the coupling spring energy, total energy, and a short animation sequence. Compare envelope/beat estimates to the two frequencies.

**Experiment C — Two resonance peaks:** apply a harmonic drive to mass 1 with positive damping. Plot theoretical amplitudes and phases of mass 1, mass 2 and COM over a frequency range spanning both natural frequencies. Overlay a small numerical sweep of selected frequencies.

**Experiment D — Damping effects:** repeat the response for several `b` values and plot peak height, width, and transient decay. Note that strong damping can obscure distinct peaks.

**Experiment E — Energy budget:** use one conservative and one driven/damped case. Show `E(t)`, `E0+W-Q`, `Q(t)` and residual. Explain where the system's energy comes from and goes.

**Experiment F — Integrator accuracy:** compare Euler, Euler–Cromer and RK4 over equal durations and timesteps. Show energy drift vs time and an error-vs-`h` plot. Make it clear when the methods are not solving identical augmented bookkeeping equations.

**Minimum recommended figures:** A, C, E, F. Use B as a compelling live demonstration. D is an excellent follow-up if there is time.

## 28. Benchmarks and error metrics

Use clearly specified diagnostics instead of "looks right":

- **Position error:** `max_t ||x_num(t)-x_reference(t)||` where an exact/reference solution exists.
- **Frequency error:** `abs(omega_meas-omega_exact)` and relative error only when the exact frequency is nonzero.
- **Conservative energy drift:** `(E(t)-E0)/max(abs(E0), E_scale)`; guard zero-energy cases.
- **Driven energy residual:** `E(t)-E0-W+Q`, absolute in J and scaled by a nonzero reference energy.
- **Eigenproblem residual:** `||K Phi - M Phi diag(omega²)||`.
- **Mass orthogonality:** `||Phi.T M Phi - I||`.
- **Steady-state amplitude error:** absolute error and relative error only when predicted amplitude is not tiny.
- **Phase error:** wrapped angular difference, excluding near-zero amplitude.
- **Runtime:** simulation steps per second and frame refresh, for a chosen `N` and hardware.

Avoid promising specific tolerances until the team runs its actual benchmarks; add them to the tests after inspecting convergence.

---

# Part VII — workflow, ownership, and milestones

## 29. Setup and basic commands

Use a virtual environment and a minimal reproducible dependency file. Example:

```bash
python3 -m venv .venv
source .venv/bin/activate          # Linux/macOS
# On Windows: .venv\Scripts\activate
python -m pip install -U pip
python -m pip install numpy scipy PySide6 pyqtgraph matplotlib pytest
python -m pytest -q
python -m oscillator_lab.app       # after package installation/entrypoint setup
```

These are *planned commands*, not a claim that a runnable repository has been provided. Use `pip install -e .` after adding `pyproject.toml` with an editable package configuration. Freeze and document tested dependency versions once the working project is stable.

Official references:

- Qt for Python scene: <https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QGraphicsScene.html>
- Qt timer: <https://doc.qt.io/qtforpython-6/PySide6/QtCore/QTimer.html>
- Qt threads: <https://doc.qt.io/qtforpython-6/PySide6/QtCore/QThread.html>
- PyQtGraph plot data: <https://pyqtgraph.readthedocs.io/en/latest/api_reference/graphicsItems/plotdataitem.html>
- SciPy `eigh`: <https://docs.scipy.org/doc/scipy/reference/generated/scipy.linalg.eigh.html>
- Qt for Python deployment: <https://doc.qt.io/qtforpython-6/deployment/deployment-pyside6-deploy.html>

## 30. Phase-by-phase implementation checklist

### Milestone 0 — agree on a small, unambiguous specification

**Output:** Approved model and API document; default two-mass preset.

- [ ] Read the theory PDF and close any sign/coordinate questions.
- [ ] Confirm two-mass fixed–fixed system is the baseline.
- [ ] Confirm grounded damping and one harmonic drive frequency for v1.
- [ ] Agree on SI units and phase convention.
- [ ] Agree on Python + PySide6 + PyQtGraph.
- [ ] Set up repository, `pyproject.toml`, tests folder, formatting rules, and branch conventions.
- [ ] Assign initial owners; mark dependencies before independent work begins.

**Gate:** Everyone can explain the same model equations and can run `pytest` even if it contains only initial skeleton tests.

### Milestone 1 — headless physics engine (no GUI yet)

**Output:** `SystemConfig`, matrix assembly, `rhs`, RK4 solver, CLI/demo plot.

- [ ] Implement config validation and matrix construction.
- [ ] Implement harmonic drive function.
- [ ] Implement `rhs` with `x`, `v`, `W`, `Q`.
- [ ] Implement RK4 and a minimal `Simulator` class.
- [ ] Compute energy, COM, force diagnostics.
- [ ] Plot a conservative two-mass displacement time series as a first sanity check.
- [ ] Write exact SHO and two-mass matrix tests.

**Gate:** Run a two-mass model for 30 simulated seconds and save `x1(t),x2(t),E(t)`, all without Qt.

### Milestone 2 — physical and numerical validation

**Output:** Stable benchmark tests and initial numerical-method comparison.

- [ ] Implement generalized normal modes and mode projection.
- [ ] Check exact symmetric frequencies and pure-mode initial conditions.
- [ ] Add damping and drive energy-balance tests.
- [ ] Implement Euler/Euler–Cromer comparisons.
- [ ] Choose timestep default based on convergence results.
- [ ] Document accepted numerical behavior and limitations.

**Gate:** No unsupported plots or energy-accounting contradictions; all physics-core unit tests pass.

### Milestone 3 — live Qt animation and controls

**Output:** Startable GUI with scene, parameter panel and playback.

- [ ] Make `QMainWindow`, `OscillatorScene`, parameter panel, controller.
- [ ] Render springs and masses with equilibrium reference positions.
- [ ] Wire Run/Pause/Restart/Step using `QTimer`.
- [ ] Add default two-mass preset and initial-condition editor.
- [ ] Add velocity and drive-force arrows and COM marker.
- [ ] Apply/restart to update parameters safely.
- [ ] Verify resizing, pause, closure, and invalid-input errors.

**Gate:** Change a mass/spring parameter, restart, see the expected change in physical motion.

### Milestone 4 — live data and main analysis tabs

**Output:** Position, energy, COM, phase-space and mode views.

- [ ] Add rolling `HistoryBuffer`.
- [ ] Add PyQtGraph time series with mass visibility toggles.
- [ ] Add energy/power/loss chart and residual.
- [ ] Add mass phase portraits and **COM phase portrait**.
- [ ] Add normal-mode display and mode-excitation buttons.
- [ ] Add hover/cursor readouts, legends, units, and export.

**Gate:** Live displays match direct exported observables and survive repeated pause/resume/restart.

### Milestone 5 — frequency response and numerical experiments

**Output:** Theory-vs-numerics comparison and report-grade results.

- [ ] Build instantaneous complex analytical frequency response.
- [ ] Display amplitude and phase for selected masses and COM.
- [ ] Implement time-domain numerical sweep with transient rejection.
- [ ] Implement worker progress, cancellation, and stale-result rejection.
- [ ] Implement sinusoidal fit and sweep consistency tests.
- [ ] Add FFT page with correct sample time and frequency units.
- [ ] Export figure presets for experiments A, C, E and F.

**Gate:** For a well-damped example, measured steady-state amplitudes agree with the complex-response curve to a documented tolerance.

### Milestone 6 — N-mass capability, polish, and submission

**Output:** Reliable demo application, report figures, documentation.

- [ ] Verify N-mass matrix assembly and dynamic animation layout.
- [ ] Add boundary-condition presets and zero-mode handling.
- [ ] Complete save/load and export metadata.
- [ ] Polish input tables and plot readability on smaller screens.
- [ ] Create a 3–5 minute demo path, recover gracefully from mistakes.
- [ ] Compile final report from verified measurements and screenshots.
- [ ] Freeze tested dependencies, update README with install/run instructions.
- [ ] Make clean checkout tests and a final class presentation rehearsal.

**Gate:** Another group member can clone, install, run, and reproduce the key figures without guessing the configuration.

## 31. Suggested three-person division of responsibility

Treat these as **suggested ownerships** for the first planning meeting, not fixed assignments.

| Workstream | Primary responsibility | Deliverables | Required peer review |
|---|---|---|---|
| **A — Physics/model** | Derivations, general `N` matrices, normal-mode/COM analysis | `config.py`, `matrices.py`, `modes.py`, physics explanations | B checks matrix/eigenvalue math |
| **B — Numerical/analysis** | RHS, RK4, energy integration, convergence, complex response, sweeps | `ode.py`, `integrators.py`, `simulator.py`, `response.py`, `sweep.py`, tests | A checks energy and force signs |
| **C — GUI/integration** | Qt scene, parameter controls, playback, plot tabs, exports | `main_window.py`, scene, controls, plot tabs, export | A/B check plotted values and controls |

**Shared duties:** test everything, review at least one another person's pull request, write figure descriptions, agree on parameter defaults, rehearse the live demonstration. Avoid a single person doing *all* the report work at the end.

### Integration contracts to agree before parallel work

1. **Array ordering:** `x[0:N]`, `v[0:N]`, then `W,Q`.
2. **No hidden global parameters:** functions accept validated config and state.
3. **Units:** physics core SI; angles radians; GUI may convert to degrees/Hz.
4. **No GUI dependencies in physics/analysis modules.**
5. **Frozen system per run:** apply edited physical parameters only on restart for v1.
6. **Mass colors:** stable identity across scene, charts and exported figures.
7. **Config format:** JSON schema version and clear `N`-array lengths.
8. **Thread safety:** GUI update on main thread; compute-heavy sweeps on worker.
9. **How errors are exposed:** exceptions in physics layer, warnings/dialogs in GUI.
10. **Tests:** any changed formula needs a comparison or regression test.

## 32. Risks and choices to resolve early

| Risk | Consequence | Mitigation |
|---|---|---|
| Scope grows to many masses before core works | Delayed demo | Build two-mass MVP first |
| Unvalidated equations/matrix signs | Attractive but wrong simulation | Manual force test + normal-mode benchmarks |
| Solver step tied to refresh rate | Variable results, numerical instability | Fixed numerical `h`, independent Qt timer |
| Energy bookkeeping done inconsistently | Misleading energy-loss graphs | Integrate `W` and `Q` with RK4 |
| Low damping prevents settled sweep | Wrong amplitudes/phases | Settling checks and warnings |
| COM amplitude averaged incorrectly | Wrong cancellation physics | Average complex displacement first |
| GUI plotting every integration step | UI freezes | Decimate/history ring and `setData` |
| Worker manipulates GUI directly | Qt thread bugs | Signals/slots only |
| Changing spring constants live | Apparent energy jumps | Apply + Restart in v1 |
| No reproducible figures | Weak report | Presets + exported run metadata |
| No installation instructions | Demo fails on another laptop | Document and test clean environment |

## 33. Feature-completion tracker

Use these completion labels consistently:

- `[ ]` not started
- `[~]` in progress
- `[x]` completed and tested
- `[!]` blocked (add cause and dependency)

| Feature | Priority | Owner | Status | Test / evidence |
|---|---|---|---|---|
| Two-mass matrices and force function | Must | A/B | `[ ]` | Equation and matrix unit tests |
| State-space RK4 | Must | B | `[ ]` | Exact SHO + convergence |
| Energy work/loss integration | Must | B | `[ ]` | Energy-balance residual |
| Normal frequencies and eigenvectors | Must | A | `[ ]` | Symmetric two-mass benchmark |
| Mass/spring animated scene | Must | C | `[ ]` | Live scene demo |
| Parameter and initial-condition controls | Must | C | `[ ]` | Apply/restart UI test |
| Time plots, phase plots, COM | Must | C | `[ ]` | Exported data consistency |
| Energy dashboard | Must | B/C | `[ ]` | Driven/damped test |
| Analytic complex response | Strong | A/B | `[ ]` | Linear-system residual |
| Per-mass + COM response graphs | Strong | C | `[ ]` | Weighted complex COM test |
| Numerical frequency sweep | Strong | B | `[ ]` | Agreement to analytic response |
| FFT for mass and COM | Strong | B/C | `[ ]` | Synthetic signal frequency |
| General N-mass chain | Strong | A | `[ ]` | N=3 matrix + zero mode |
| Comparison integrators | Strong | B | `[ ]` | Energy/error plots |
| JSON presets / CSV / PNG export | Strong | C | `[ ]` | Round-trip configuration |
| Interactive drag initial position | Stretch | C | `[ ]` | Paused-only action |
| Coupling dashpots | Stretch | A/B | `[ ]` | PSD damping and energy checks |
| Two-run comparison | Stretch | B/C | `[ ]` | Identical-config matching |

## 34. Final live presentation outline

1. **Start with one mass:** briefly show the known cosine solution and explain why the program uses a numerical solver anyway.
2. **Turn on coupling:** displace mass 1 only, demonstrate energy exchange and two normal frequencies.
3. **Excite each mode:** in-phase motion, then out-of-phase motion; show the COM canceling in the antisymmetric case.
4. **Enable damping:** show shrinking motion and positive cumulative dissipated energy.
5. **Enable driving:** sweep `Ω` and show two frequency-response features and changing relative phase.
6. **Compare analytical and measured response:** overlay numerical points on smooth complex-response curves.
7. **Prove the computation is reliable:** show the energy residual and a small timestep/integrator comparison.
8. **Finish with extension:** show a third or fourth mass if robust, or summarize the general matrix architecture.

**Backup plan:** Have precomputed response plots and screenshots in the report in case the live GUI or projector misbehaves.

---

# Part VIII — first working session checklist

When the team first starts coding, keep it deliberately small:

1. [ ] Create the repository, virtual environment, packaging skeleton, and tests directory.
2. [ ] Write the two-mass default config and derive the expected `M,C,K` by hand.
3. [ ] Write `make_matrices(config)` and verify its output numerically.
4. [ ] Implement `rhs(t, y, config)` with `x`, `v`, `W`, `Q`.
5. [ ] Implement a custom RK4 step and a repeatable simulation loop.
6. [ ] Plot `x1(t)` and `x2(t)` in a simple non-GUI script.
7. [ ] Check normal frequencies `3` and `sqrt(17)` rad/s for the default conservative preset.
8. [ ] Confirm total energy remains close to constant with damping and drive off.
9. [ ] Commit the results and agree on the API before UI work branches off.
10. [ ] Only then add the Qt animation and a first working parameter control.

**Single most useful first milestone:** A headless two-mass physics engine with correct `x(t)`, mode frequencies, and energy conservation. Once this is tested, almost every GUI feature becomes a visualization of known-correct data rather than a source of uncertainty.
