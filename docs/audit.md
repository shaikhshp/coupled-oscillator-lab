# Numerical and desktop audit, 2026-12-01

Compared the implemented oscillator with `physics_notes.tex`, the feature and validation requirements in `build_plan.md`, and the published experiment records. Severity here is about scientific misinterpretation, loss of the current experiment, or an unusable application. No critical failure was reproduced. The following were repaired, not waived.

| Reproduction / risk | Correction and evidence |
|---|---|
| Unit ground springs/dampers in parallel with `1e18` link coefficients. At equal displacements of 2 m and speeds of 3 m/s, dense products lost the external force and heat. | Evaluate ground and relative-link terms before summing. Both masses now feel -5 N, and the heat rate is 18 W. Display, RHS and integrated heat agree. `test_audit_mechanics.py` |
| Free masses `[1,2,3]`, links `[1e-15,1]`: inserting an exact rigid vector into a poorly resolved eigenspace left mass-orthogonality error 0.00693. | Factor the stiffness for free/soft components, retain the exact rigid shape, and project damping from grounded and relative velocities. Check the soft frequency, metric, damping and modal energy independently. |
| Static sweep returned `1e13 m` for an ill-conditioned forced spring while the analytical panel masked it. A constant offset in both fit windows could also be mistaken for convergence. | DC shares the screened static solve; positive-frequency fits still come from independent RK4 trajectories. Both accepted windows must have negligible offset for the purely harmonic attracting solution. |
| A sampled 2 Hz cosine fitted as 8 Hz at 10 samples/s had an almost perfect residual. Extreme frequency input could abort an entire response grid. | Reject specified fit frequencies at/above Nyquist. Mark unrepresentable dynamic stiffness/response rows unsafe. Normalize COM weights before summing for spectra. `test_audit_measurements.py` |
| Restart could show the preceding experiment's FFT. A recording flush failure interrupted restart/close. Closing during a sweep blocked GUI event processing. | Clear/recompute the spectrum on reset, report recording errors without aborting teardown, invalidate queued results and process non-input events until the worker finishes. Check cancellation immediately before publishing an accepted fit. `test_audit_widgets.py` |
| Oversized desktop presets constructed the dense solver before checking N. Sweep CSVs could be interpreted with the adjacent live-run solver/initial conditions. | Reject more than eight masses before constructing the desktop solver. Keep the live setup and additionally export `.sweep.json` with RK4, rest initial conditions, grid, requested h, duration budget and completion state. Restore the pending-edit indicator after a rejected load. `test_gui_main.py` |
| A clean checkout omitted the analytical authority and acceptance plan. | Include the original TeX, PDF, build plan and agent instructions without changing the reference physics. |

## Independent checks

- SI x/v from equilibrium; stretched link forces equal and opposite. Local energies exclude shared springs. `P_loss` is positive; `W` can have either sign. Exact integration of the powers for `v(t)=1-exp(-t)` confirms fourth-order RK4 convergence in both W and Q. Euler and Euler-Cromer intentionally use old-state powers.
- Generalized mass normalization, projections, repeated eigenspaces and full modal damping checked against independent fixtures. Stability and accuracy are distinct: unstable RK4/Euler-Cromer steps rejected; coarse stable steps warn below 50 steps per fastest natural period or 10 per fastest drag time. Forward Euler warns rather than promising stable conservative motion.
- Analytical response uses a complex solve, `Re(X exp(+i Omega t))`, and a complex mass-weighted COM **before** taking magnitude. Time-domain fits use `a-ib`, uniform samples and endpoint-exclusive complete cycles. Nine independently regenerated damped points gave 27/27 channels within mixed tolerance; max complex error `1.81e-4 m`, wrapped phase error `1.68e-4 rad`. The ideal undamped zero is not an attracting solution.
- One-sided FFT: check coherent gain, units, DC, both odd and even lengths and even-length Nyquist. A sampled signal alone cannot reveal an unknown out-of-band source. Finite record length limits frequency resolution. The two-window settling test is a criterion, not proof of asymptotic convergence.
- Regenerated the four headless experiments into temporary output directories rather than replacing the published data. Baseline measured beat period `5.594474205 s` versus `5.594474076 s` exact; maximum scaled energy residuals `4.51e-9` conservative and `6.98e-10` driven. Finest-pair displacement orders: Euler 1.018, Euler-Cromer 1.004, RK4 4.004. Regression tests on the original CSVs and independent Cartesian reference remain in place; no test tolerances were relaxed.

## GUI action audit

| Surface | Connected actions / checks |
|---|---|
| Main toolbar | Preset selection, run/pause, paused step, restart, speed, configuration load/save, history/response CSV, view/screenshot PNG, record/stop and Help have handlers. Help is informational. Saved settings describe the applied run, not a pending edit. |
| Editor | Count 1-8; custom and end-boundary masks; mass, spring, damping, drive amplitude/frequency/phase, x0/v0, integrator, h; physical switches; validate then Apply + Restart. Invalid input preserves the active run. |
| Scene | Persistent items; resize/auto-fit, zoom/pan, exaggeration and separate COM/velocity/drive/spring/damping/net/acceleration visibility. No display action changes physics. |
| Time, Energy, Phase | Window and observable/channel choices, pan/zoom, hover; time and portraits for masses and COM; energy, power, balance, local/link and kinetic partitions. |
| Modes, FFT, Diagnostics | Mode row, shape, q and energy, selectable excitation amplitude; FFT windows, DC removal, Hann and unit selection; live diagnostics and an actual fixed SHO convergence run. |
| Response | Range/grid and visibility changes; theory and fitted points; start, point progress, cancel, reconfigure, relaunch, export, close while busy. Worker sees immutable settings and signals the GUI thread; late results/errors are rejected. |

No primary button was found to be a stub. A missing feature is not considered verified merely because a related tab exists.

## Verification

Linux, Python 3.13.9, NumPy 2.5.5, SciPy 1.18.1, Qt 6.12.1, PyQtGraph 0.14.0. Pre-audit suite: 149 passed. Final development suite: `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`: **174 passed, 6 warnings in 15.69 s** (coarse timesteps and forward Euler).

Created a fresh environment outside the repository with `.venv/bin/python -m venv /tmp/opencode/oscillator-audit`, installed `'.[dev,experiments]'` non-editably, then exported the final staged source using `git checkout-index --all --prefix=/tmp/opencode/audit-source/`. From that snapshot, using the fresh environment's interpreter:

```sh
P=/tmp/opencode/oscillator-audit/bin/python
"$P" -m pip install --no-deps --force-reinstall .
"$P" -m pip check
QT_QPA_PLATFORM=offscreen "$P" -I -m pytest -q
"$P" -I scripts/capture_desktop.py
```

The final wheel installed to site-packages, `pip check` found no broken requirements, and **174 tests passed, 6 warnings in 16.98 s**. The installed headless entry point wrote 6,001 samples through 30 s from outside the source tree. The native Wayland/eDP-1 application was exposed, exercised through its real toolbar, captured four times in the temporary snapshot, and closed cleanly. Five numerical grid points converged; max complex error `0.000164 m`. This was not an FPS benchmark or a second person's presentation-machine sign-off.

## Remaining limitations

- Desktop response has fixed settling rules, per-point progress, no unwrap switch or relative-error/phase-error plots. Cancellation is cooperative: a stuck native operation has no guaranteed stop deadline. Very extreme parameter contrasts may still require masking or smaller h.
- FFT currently displays displacement spectra; no velocity selector or mode-marker overlay. Phase portraits lack a current-point/direction marker. Energy displays an absolute residual, not a normalized-residual curve. Hover gives cursor coordinates rather than nearest exact sample. Full history in the plot means the retained window, not the disk recording.
- Rendering does not resolve graphic overlap or simulate collisions. Arrow magnitudes use fixed scales; no independent adjustable arrow scale, equilibrium-marker toggle or spring-inspection overlay. Fixed-end presets mask entered stiffnesses; a zero coefficient remains zero. Some tables require scrolling.
- Recording, CSV export, the small analytic grid and the diagnostics benchmark use synchronous operations. Slow storage or heavy work can miss frames. Light/dark accessibility across platforms and sustained hardware performance have not been signed off.
- Experiment D's multi-damping width/decay study and experiment F's per-integrator energy-drift time series remain missing. F's exported convergence figure shows peak drift versus h, not time evolution. The response runner retains the **last** accepted window, not both settling windows. Regeneration is not part of every CI run.
- Dependencies have tested ranges, not a cross-platform lock. The final course report, policy/provenance review, partner clean install, and group rehearsal remain separate delivery tasks.
