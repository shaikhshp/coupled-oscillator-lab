# Coupled oscillator results

The five experiment bundles compare computed trajectories with predictions for two linear, 1 kg oscillators. The grounded baseline has a 9 N/m spring on each mass and a 4 N/m link. Measurements below are extracted from simulated trajectories, not laboratory observations. Differences from theory quantify numerical and measurement-method error for these presets; they are not statistical uncertainties. Regenerate every figure with `python scripts/reproduce.py /tmp/oscillator-report` from the repository root using the environment in the [quick start](../README.md).

## Normal modes and center of mass

With no drive or damping, the link is unstretched in the symmetric mode and contributes twice its stiffness to the antisymmetric restoring force. The predicted angular frequencies are therefore 3 and sqrt(17) rad/s. With only mass 1 displaced by 0.1 m and both masses released from rest, interpolated rising zero crossings of the sum and difference of displacements gave **2.99999974 and 4.12310644 rad/s**, respectively (theory: 3 and 4.12310563). RK4 advanced by 0.005 s; the measurement record was sampled every 0.02 s. Interpolation resolves fractions of a sample but does not remove integration phase error.

Separate 8 s releases isolated the modes. Starting at (0.1, 0.1) m, the center of mass (COM) followed the symmetric displacement with maximum error 9.95e-10 m. Starting at (0.1, -0.1) m, the masses oscillated with maximum displacement error 4.96e-9 m while the COM remained exactly zero in the export. Removing both ground springs gives a different result: the symmetric frequency becomes zero, so the COM translates rather than oscillates. From (0.1, 0) m with velocities (0.05, -0.01) m/s, the measured COM followed `0.05 + 0.02 t` m (time in seconds) to within 6.11e-16 m.

Evidence: [run settings and errors](../results/headless/conservative/manifest.json); [symmetric](../results/headless/conservative/symmetric.csv), [antisymmetric](../results/headless/conservative/antisymmetric.csv), and [free-free](../results/headless/conservative/free_free.csv) trajectories; modes and COM [PNG](../results/headless/conservative/modes_com.png) / [PDF](../results/headless/conservative/modes_com.pdf).

## Beating and coupling

For the one-sided release, both modes start with equal displacement amplitude. Their angular-frequency difference sets the first envelope exchange time, pi divided by that difference; a full beat takes twice as long. The measurement uses the first pi and 2 pi crossings of the unwrapped relative modal phase, not individual displacement peaks.

| Link (N/m) | Exchange: theory / measured (s) | Full beat: theory / measured (s) |
|---:|---:|---:|
| 0 | No exchange | No finite beat period |
| 0.5 | 19.35936623 / 19.35936628 | 38.71873245 / 38.71873253 |
| 4 | 2.79723704 / 2.79723694 | 5.59447408 / 5.59447421 |
| 8 | 1.57079633 / 1.57079634 | 3.14159265 / 3.14159268 |

Stronger coupling shortens the beat by increasing the antisymmetric frequency while leaving the symmetric frequency unchanged. At zero coupling the frequencies coincide and the mode basis is not unique. Envelope exchange does not imply complete energy transfer: the local energies exclude the shared spring, and the slow-envelope energy approximation also neglects envelope derivatives.

Evidence: [six-coupling comparison CSV](../results/headless/conservative/coupling_sweep.csv) and [PNG](../results/headless/conservative/coupling_sweep.png) / [PDF](../results/headless/conservative/coupling_sweep.pdf); baseline [trajectory](../results/headless/conservative/kc_4.csv), [PNG](../results/headless/conservative/baseline.png) / [PDF](../results/headless/conservative/baseline.pdf); weak-link [trajectory](../results/headless/conservative/kc_0.5.csv), [PNG](../results/headless/conservative/slow_envelope.png) / [PDF](../results/headless/conservative/slow_envelope.pdf).

## Forced and damped energy balance

Both runs began with 0.065 J in the one-sided release and recorded all 6,001 RK4 states from 0 to 30 s, including the transient. With input work W and positive dissipated energy Q, theory predicts `E = E0 + W - Q`. The forced run drove mass 1 at 3 rad/s with amplitude 1 N, with 0.2 N s/m ground damping per mass and no link damping.

| Run | Final W (J) | Final Q (J) | Final E (J) | Max absolute balance residual (J) | Residual / scale |
|---|---:|---:|---:|---:|---:|
| Conservative | 0 | 0 | 0.06499999971 | 2.93e-10 | 4.51e-9 |
| Forced and damped | 25.67000324 | 20.05681311 | 5.67819015 | 1.79e-8 | 6.98e-10 |

The drive supplied more work than damping removed. The larger absolute residual in this run is smaller *relative to the energy processed*: the denominator is the largest of initial energy, maximum absolute work, and maximum loss (25.6700 J versus 0.065 J for the control). Balance alone is not a trajectory test: the forced run also reports maximum position and velocity errors of 8.38e-9 m and 2.54e-8 m/s against its reference.

Evidence: [metrics and scales](../results/headless/energy/manifest.json); control [preset](../results/headless/energy/conservative.json) / [CSV](../results/headless/energy/conservative.csv); forced [preset](../results/headless/energy/forced.json) / [CSV](../results/headless/energy/forced.csv); [PNG](../results/headless/energy/energy_budget.png) / [PDF](../results/headless/energy/energy_budget.pdf).

## Frequency response and antiresonance

The damped frequency-domain solution was evaluated at 904 frequencies. Only **nine frequencies**, spanning 2 to 5 rad/s, were independently measured by time integration. All nine converged. Fits used five complete drive periods after transient removal, with a requested step of 0.005 s adjusted to sample complete periods and a 300 s run limit. Across both masses and the COM, the maximum complex displacement error was 1.81e-4 m, or at worst 0.321 of the allowed mixed tolerance (`1e-6 m + 0.001 |X_theory|`). The largest relative amplitude error was 0.0296%, the largest wrapped phase error 1.68e-4 rad, and the largest fit residual RMS 3.67e-5 m. These finite-window errors are distinct from the 7.11e-16 m maximum difference between the two analytical calculations.

At sqrt(13) rad/s the **undamped** solution predicts exact cancellation at mass 1: zero amplitude and undefined phase. This is an analytical limit, not a measured zero. With damping, the response at the same frequency is finite:

| Channel | Damped theory amplitude (m) | Fitted amplitude (m) |
|---|---:|---:|
| Mass 1 (driven) | 0.04365074 | 0.04365027 |
| Mass 2 | 0.24213075 | 0.24213570 |
| COM | 0.12301696 | 0.12301694 |

For equal masses the COM phasor is half the **complex sum**, not the mean of the amplitudes. Its fitted phase here was -2.96325 rad versus -2.96323 rad predicted. This comparison tests cancellation at the specified frequency; nine fits do not locate the exact minimum of the damped response.

Evidence: [preset](../results/headless/response/preset.json), [acceptance metrics](../results/headless/response/manifest.json), [analytical sweep](../results/headless/response/theory.csv), [measured phasors](../results/headless/response/measured.csv), [fit windows](../results/headless/response/fit_windows.csv); [PNG](../results/headless/response/response.png) / [PDF](../results/headless/response/response.pdf).

## Step-size convergence

The refinement experiment compares the conservative baseline against exact modal superposition at 51 common times from 0 to 2 s. The step was halved from 0.04 to 0.005 s. Errors are maxima over both masses and all common times; the observed order is the base-two logarithm of the error ratio for the final halving.

| Method | Max position error at 0.005 s (m) | Observed position order | Max balance error / 0.065 J |
|---|---:|---:|---:|
| Forward Euler | 3.84e-3 | 1.018 | 0.154 |
| Euler-Cromer | 8.66e-4 | 1.004 | 0.00905 |
| RK4 | 6.57e-10 | 4.004 | 3.01e-10 |

Position errors support first-order convergence for the Euler methods and fourth-order convergence for RK4. Forward Euler amplified the unforced motion; refinement reduced but did not eliminate the energy gain. These orders describe a short, smooth conservative trajectory, not long-time stability or the accuracy of a steady-state fit.

Evidence: [preset](../results/headless/convergence/preset.json), [sampling and norm](../results/headless/convergence/metadata.json), [errors and orders](../results/headless/convergence/convergence.csv); [PNG](../results/headless/convergence/convergence.png) / [PDF](../results/headless/convergence/convergence.pdf).

A separate 20 s run held h fixed at 0.005 s. Signed final drift `(E-E0)/E0` was **+3.429** for forward Euler, **-0.00818** for Euler-Cromer, and **-3.01e-9** for RK4. Euler-Cromer oscillated rather than gaining energy cycle after cycle; its peak absolute drift was 0.00942. [Time series](../results/headless/convergence/energy_drift.csv) and drift figure [PNG](../results/headless/convergence/energy_drift.png) / [PDF](../results/headless/convergence/energy_drift.pdf).

## Mode shapes, energy exchange and phase portraits

The baseline mass-normalized shapes are proportional to `(1,1)` and `(1,-1)`; their overall signs are arbitrary. The [shape figure](../results/headless/phase/baseline_modes.pdf) shows the eigenvectors against the exact modes. During a 12 s conservative one-sided release the *local* kinetic-plus-ground energies exchange, but the modal energies remain within **1.09e-10 J** of their initial values, 0.0225 and 0.0425 J. The link energy is counted once, not assigned to either mass. [Energy partition figure](../results/headless/phase/beating_energy.pdf) and [raw samples](../results/headless/phase/beating.csv).

Each portrait plots sampled velocity against displacement for the two masses and their COM. Arrows indicate increasing time, not forces. With two natural frequencies, the [beating portrait](../results/headless/phase/phase_beating.pdf) need not close after a carrier period. With damping but no drive, the [undriven trajectories](../results/headless/phase/phase_damped.pdf) contract: after 30 s the computed mechanical energy was **0.000162 J**, with **0.06484 J** dissipated. The [driven portrait](../results/headless/phase/phase_driven.pdf) includes the initial transient and tends toward a periodic loop sustained by work from the drive; it is not exclusively a fitted steady-state orbit. [Damped CSV](../results/headless/phase/damped.csv), [driven CSV](../results/headless/phase/driven.csv), [presets, sampling, figure index and metrics](../results/headless/phase/manifest.json). PNGs with matching basenames accompany every PDF.
