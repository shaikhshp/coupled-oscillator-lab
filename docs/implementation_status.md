# Coupled oscillator lab: implementation status

**Final source release:** M0-M5 verified; M6 software delivery and clean source installation verified on Linux. Partner reproduction and presentation sign-off remain open. See the [results and figure index](results.md) and [four-minute live demo](demo.md).

Physics authority: [analytical notes](physics_notes.tex). Feature requirements: [build plan](build_plan.md). Verification rules: [AGENTS.md](../AGENTS.md). Record specification conflicts and resolutions in `docs/model_decisions.md` during M0.

## How to update

Use `[ ]` not started, `[~]` partial, `[x]` verified, `[!]` blocked, or `[D]` deferred. At each milestone, update the affected rows and append an evidence entry. For partial, blocked, or deferred work, name the missing check, blocker, or reason. Mark a gate verified only when every acceptance check passes and its evidence is linked. Keep failed attempts in the log. A prediction, a planned command, or a working-looking control is not evidence of a passing test.

Suggested owners: A = mechanics, B = numerics and analysis, C = GUI and integration. Owners below are roles, not confirmed assignments. A dash in the evidence column means no result recorded.

## Milestone checklist

| ID / scope | Owner | Requires | Status | Acceptance check | Evidence |
|---|---|---|---|---|---|
| M0 Contracts and packaging | A/B/C | Planning | `[x]` | Editable install, validated immutable inputs, baseline JSON round trip and identical reset. | `tests/test_baseline.py`, `tests/test_model.py`, `tests/test_guards.py`; install log below |
| M1 Headless two-mass engine | A/B | M0 | `[x]` | Hand-derived matrices and force signs; 30 s conservative trajectory with energy. | `trajectory.csv` (generated locally; command below) |
| M2 Modes, energy, and accuracy | A/B | M1 | `[x]` | Exact trajectories, degenerate subspaces, free modes, COM, damped loss, driven balance and step refinement. | `tests/test_solver_reference.py`, `tests/test_model.py`; numerical results below |
| M3 Two-mass desktop (Tier A) | C with A/B | M2 | `[x]` | Native scene, playback, draft validation, plots and mode excitation; display controls leave solver unchanged. | `tests/test_gui_{scene,editor,playback,plots,main}.py`, [actual time view](screenshots/two-mass-time.png) |
| M4 Two-mass measurements and exports | B/C | M3 | `[x]` | FFT, sweep generation invalidation, cancellation, shutdown, configuration round trips, CSV, recording and PNG exports. | `tests/test_gui_response.py`, `tests/test_gui_main.py`, [native response view](screenshots/two-mass-response.png) |
| M5 Chain extension (Tier B) | A/B/C | M4 | `[x]` | Hand-checked matrix/COM/zero-mode suite retained. All tabs exercised across 2 -> 8 -> 1 -> 3 -> 2; fixed-free chain displayed on Wayland. | `tests/test_model.py`, `tests/test_gui_main.py`, [four-mass capture](screenshots/four-mass-time.png) |
| M6 Submission verification | A/B/C | M4/M5 | `[~]` | Pinned clean source install, final tests, numerical records, report figures, results and timed script verified. No claim of a second member's install or rehearsal. | Final checklist below. |
| Stretch features (Tier C) | A/B/C | Verified A/B | `[D]` | Link dashpots available in the editor. Drag input, split-run comparison, animated mode previews, arbitrary forcing, and video deferred. | `tests/test_gui_editor.py` |

## Frozen validation references

Baseline in SI: masses `[1,1]`, ground springs `[9,9]`, link spring `[4]`, ground damping `[0.2,0.2]`, no link damping, drive amplitudes `[1,0]` at 3 rad/s with zero phase, initial displacement `[0.1,0]`, zero velocities, RK4 step `0.005 s`.

- **Conservative variant:** disable drive and damping. Predict frequencies `3` and `sqrt(17)` rad/s, initial energy `0.065 J`, and modal energies `0.0225 J` and `0.0425 J`.
- **Undamped forced variant:** drive mass 1 only. Predict its particular-response zero at `sqrt(13)` rad/s. This is not a settled transient measurement.
- **Numerical targets, not results:** well-resolved baseline relative displacement/velocity errors below `1e-3`, scaled energy residual below `1e-4`, and RK4 convergence near order four before roundoff. Record duration, sample grid, and positive error scales. For well-damped phasors use `1e-6 m + 1e-3 * abs(X_theory)`. Record actual errors; do not loosen tolerances silently.

## Experiment deliverables

Each completed experiment needs a runner invocation, JSON preset, unit-labeled raw CSV, PNG/PDF figure, and manifest with solver, timestep, sampling/fit windows, and numerical status. Link evidence by experiment ID.

| ID | Status | Required comparison or artifact | Evidence |
|---|---|---|---|
| A | `[x]` | Mode splitting versus coupling: zero-crossing frequencies compared to exact branches. | [Sweep table](../results/headless/conservative/coupling_sweep.csv) |
| B | `[x]` | Measured envelope recurrence; local and link energy separate. Live demo remains M3. | [Beating and modes manifest](../results/headless/conservative/manifest.json) |
| C | `[x]` | Both masses and COM: analytical amplitude/phase curves, raw accepted windows and measured phasors. | [Comparison metrics](../results/headless/response/manifest.json) |
| D | `[ ]` | Damping effects: decay, resolved peak heights and widths. First experiment to defer if necessary. | - |
| E | `[x]` | Conservative and forced budgets, modal energies, and full trajectories versus exact solutions. | [Energy manifest](../results/headless/energy/manifest.json) |
| F | `[x]` | Verified common-grid refinement and signed energy drift versus time for all three integrators. | [Convergence table](../results/headless/convergence/convergence.csv), [20 s energy drift](../results/headless/convergence/energy_drift.pdf) |

## Evidence log

### Final release checklist (2026-12-01)

- `[x]` Install from source: exported only staged release files with `git checkout-index --all --prefix=/tmp/opencode/release-source/`, created `/tmp/opencode/release-venv` with `.venv/bin/python -m venv`, and ran `python -m pip install -c constraints-linux-py313.txt '.[dev,experiments]'` from that snapshot using the new interpreter. Linux x86_64, CPython 3.13.9; `python -m pip check` found no broken requirements. No standalone binary packaged.
- `[x]` Final suite: `QT_QPA_PLATFORM=offscreen /tmp/opencode/release-venv/bin/python -I -m pytest -q` from the snapshot: **184 passed, 6 expected numerical warnings in 18.65 s**. Covers exports, reloadable presets, solver/integrator references, keyboard and compact layout. Coarse-step and forward Euler warnings were retained.
- `[x]` Native desktop: `/tmp/opencode/release-venv/bin/python -I scripts/capture_desktop.py` on Wayland/eDP-1 (Qt 6.12.1). Real exposed window, playback, restart and four-mass switch; all five sweep points converged, maximum complex error 0.000164 m.
- `[x]` Reproduced report bundles from that installation with `python -I scripts/reproduce.py /tmp/opencode/release-report`. All five runners succeeded. `diff -qr -x '*.pdf' -x '*.png' results/headless /tmp/opencode/release-report` reported **no differences** in CSV/JSON evidence. Figures are not claimed byte-identical across renderers. Normal shapes, beating local/link/modal energies, phase portraits, energy budgets, response and convergence/drift are indexed in [results](results.md).
- `[x]` Accessible shortcuts, tab focus and named controls tested at 1366x768 and 800x600. Original study D (multi-damping peak-width series) and Tier C enhancements are not release claims. See [audit](audit.md) for other model, numerical and GUI limitations; experiment F and dependency pinning have since been completed.
- `[ ]` A partner must verify on the actual presentation hardware, inspect projector contrast and rehearse the [timed demo](demo.md). No screen-reader certification or non-Linux install verification. Group members must check course attribution policy and be able to explain the results.

**2026-12-01 independent hardening audit:** See [findings, action inventory, remaining spec gaps and commands](audit.md). Baseline 149 tests; after fixes, 174 passed (six expected numerical warnings) both locally and from the non-editable wheel installed in a fresh virtual environment. Native Wayland smoke passed including five measured sweep points. No prior tests or features removed. M6 human reproduction/rehearsal remains open.

Enter exact commands actually run (or manual checks actually performed), environment, observed result including failures, and artifact path.

| Date | ID | Command or check | Actual result / artifact | Remaining action |
|---|---|---|---|---|
| 2026-12-01 | Planning | Read AGENTS.md, physics_notes.tex, and build_plan.md in full; initialize tracker. | Documentation only. No application code, test run, simulation, or desktop verification in this pass. | Start M0 when implementation is authorized. |
| 2026-12-01 | M0 | `.venv/bin/python -m pip install -e '.[dev]'`; `.venv/bin/python -m pip check` | Editable 0.1.0 installed; no broken requirements. Linux, Python 3.13.9, NumPy 2.5.5, SciPy 1.18.1, pytest 9.2.0. | Independent clean-machine install is an M6 check. |
| 2026-12-01 | M1 | `.venv/bin/python -m oscillator_lab.headless examples/baseline.json trajectory.csv --conservative` | 6,001 uniform samples including t=0 through 30 s, h=0.005 s. CSV columns include time, both positions and velocities, W, Q, E, and balance. | Regenerate with an unused output filename. |
| 2026-12-01 | M2 | `.venv/bin/python -m pytest -q -s` | 43 passed in 3.61 s. Printed independent trajectory errors and step-halving orders (below). | Added a direct N=1 SHO trajectory test before final run. |
| 2026-12-01 | M0-M2 | `.venv/bin/python -m pytest -q` | 44 passed, 1 warning in 3.55 s. Warning is intentional: forward Euler amplifies an undamped oscillator. No failing test or tolerance relaxation. | M3 not started. |
| 2026-12-01 | Analysis installation | `.venv/bin/python -m pip install -e '.[dev,experiments]'`; `.venv/bin/python -m pip check` | Editable install passed; Matplotlib 3.11.2, Python and numerical libraries as above. No broken requirements. | Independent clean-machine verification remains open. |
| 2026-12-01 | A/B | `.venv/bin/python experiments/conservative.py results/headless/conservative` | Six couplings, two pure modes, and free translation. Baseline measured frequencies 2.99999974 and 4.12310644 rad/s; beat recurrence 5.59447421 s vs predicted 5.59447408 s. No exchange assigned at zero coupling. | Headless only. |
| 2026-12-01 | C | `.venv/bin/python experiments/forced_response.py results/headless/response` | 904 theory frequencies vs independent determinant (max difference 7.11e-16 m). All 9 runs converged; 27/27 complex comparisons passed. Maximum amplitude error 1.783e-4 m; maximum wrapped phase error 1.676e-4 rad; worst complex error used 32.13% of its mixed tolerance. | Ideal undamped antiresonance is a prediction, not a settled measurement. |
| 2026-12-01 | E | `.venv/bin/python experiments/energy_budget.py results/headless/energy` | Two 30 s runs. Maximum forced x error vs closed-form transient 8.383e-9 m; maximum forced balance residual 1.793e-8 J. Summed modal energies matched total E within 3.553e-15 J. | See manifest for scales and final work/loss. |
| 2026-12-01 | F | `.venv/bin/python experiments/convergence.py results/headless/convergence` | Four steps, 3 methods, 51 common times over 2 s. Finest-pair displacement orders 4.004 (RK4), 1.018 (Euler), 1.004 (Euler-Cromer). | Euler instability warning expected. |
| 2026-12-01 | Headless regression | `.venv/bin/python -m pytest -q` | 92 passed, 1 expected Euler warning in 4.87 s. Includes recomputing exported phasors via Fourier projection and independently checking energy CSVs with a Cartesian DOP853 reference. | No GUI or Qt tests claimed. |

### Numerical evidence (maximum absolute errors over sampled times)

**Desktop verification, 2026-12-01.** `.venv/bin/python -m pip install -e '.[dev]'` installed the editable desktop package (PySide6 6.12.1, PyQtGraph 0.14.0). During integration, malformed JSON with an array root escaped the load handler; fixed root validation and retained the regression test. Intermediate component runs flagged time-window boundary/camera-fit assertions; both pass in the combined suite. Native inspection found inconsistent response colors and a line across a wrapped-phase branch cut; both corrected before final capture.

- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`: 149 passed, 1 expected forward-Euler warning, 12.04 s.
- `.venv/bin/python -m pytest -q tests/test_gui_main.py`: 11 passed in 5.48 s on the native desktop.
- `.venv/bin/python scripts/capture_desktop.py`: real exposed Wayland window on eDP-1, four 1126 x 1296 PNGs under `docs/screenshots/`. Time/energy/response at 9.050 simulated seconds; four-mass chain at 8.065 s. Five measured response points converged (2.5-4.5 rad/s), maximum complex error 0.000164 m. Step, pause, restart and close exercised. This is a desktop smoke test, not a general frame-rate guarantee. At narrow editor widths use the table's horizontal scrollbar for additional masses.

**Earlier headless measurements:**

- Baseline conservative: exact symmetric/antisymmetric superposition versus RK4 gave `1.0363e-8 m` position error, `4.1287e-8 m/s` velocity error and `2.9322e-10 J` energy drift (about `4.51e-9` of initial energy). Position and velocity scales for comparison: `0.1 m` and `0.05*(3+sqrt(17)) m/s`.
- Asymmetric forced/damped test including a link dashpot: production RK4 versus a separately written scalar force/power RHS integrated with SciPy DOP853, 8 s, h=0.005 s. Maximum differences: `5.3475e-10 m`, `1.4486e-9 m/s`, `7.2187e-10 J` work, `3.2645e-10 J` heat. Maximum absolute energy-budget residual `4.4828e-10 J`.
- Free chain with unequal masses and internal damping: maximum COM position/velocity errors from uniform drift `1.5543e-15 m` / `4.4409e-16 m/s`.
- On the same 2 s SHO comparison grid, halving h from 0.02 to 0.01 to 0.005 s gave displacement orders RK4 `4.008, 4.004`, Euler `1.062, 1.031`, Euler-Cromer `1.020, 1.010`. These are fixture-specific numerical results, not an accuracy guarantee for arbitrary inputs.
