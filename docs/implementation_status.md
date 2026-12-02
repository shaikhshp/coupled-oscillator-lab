# Coupled oscillator lab: implementation status

**Current gate:** M0-M2 verified. The headless analysis and experiment portion of M4 is verified independently of M3. M3 (desktop) has not started; M4 is not a completed desktop gate.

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
| M3 Two-mass desktop (Tier A) | C with A/B | M2 | `[ ]` | Launch default scene; verify run/pause, one-step, restart, invalid edits, and Apply + Restart. Check signed arrows, COM marker, time/phase/energy/mode views against samples. Display toggles leave trajectory unchanged. Analytical response agrees with independent two-mass formula. | - |
| M4 Two-mass measurements and exports | B/C | M2 for headless; M3 for desktop | `[~]` | Verified response, fit, numerical sweep, cooperative cancellation, FFT, convergence, raw data and figure exports. Qt worker progress, stale-result rejection, shutdown, and desktop export actions not implemented. | [Sweep measurements](../results/headless/response/measured.csv); `tests/test_response_export.py`, `tests/test_sweep.py`, `tests/test_spectral_convergence.py` |
| M5 Chain extension (Tier B) | A/B/C | M4 | `[ ]` | Verify N=3 forces by hand; verify free-free COM with no external force, zero modes, degeneracy, and non-diagonal modal damping. Exercise fixed-fixed, fixed-free, and free-free boundaries and 2 -> 8 -> 1 -> 3 -> 2 resizing without stale items or two-mass regressions. | - |
| M6 Submission verification | A/B/C | M4 for two-mass release; M5 for chain claims | `[ ]` | Second member installs, runs tests, and regenerates figures. Record offscreen and actual desktop checks separately; if no display, leave desktop sign-off pending. Deliver tested dependency constraints, README, report, provenance, limitations, and rehearsed 3-5 minute demo. | - |
| Stretch features (Tier C) | A/B/C | Verified A/B | `[D]` | Drag input, editable link dashpots, split-run comparison, animated mode previews, arbitrary forcing, and video deferred to protect tested release. Add a separate acceptance check for any promoted feature. | - |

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
| F | `[x]` | Equal-duration Euler, Euler-Cromer, and RK4 runs: peak drift and error versus step size. | [Convergence table](../results/headless/convergence/convergence.csv) |

## Evidence log

Enter exact commands actually run (or manual checks actually performed), environment, observed result including failures, and artifact path. Offscreen Qt and real desktop verification remain pending.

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

- Baseline conservative: exact symmetric/antisymmetric superposition versus RK4 gave `1.0363e-8 m` position error, `4.1287e-8 m/s` velocity error and `2.9322e-10 J` energy drift (about `4.51e-9` of initial energy). Position and velocity scales for comparison: `0.1 m` and `0.05*(3+sqrt(17)) m/s`.
- Asymmetric forced/damped test including a link dashpot: production RK4 versus a separately written scalar force/power RHS integrated with SciPy DOP853, 8 s, h=0.005 s. Maximum differences: `5.3475e-10 m`, `1.4486e-9 m/s`, `7.2187e-10 J` work, `3.2645e-10 J` heat. Maximum absolute energy-budget residual `4.4828e-10 J`.
- Free chain with unequal masses and internal damping: maximum COM position/velocity errors from uniform drift `1.5543e-15 m` / `4.4409e-16 m/s`.
- On the same 2 s SHO comparison grid, halving h from 0.02 to 0.01 to 0.005 s gave displacement orders RK4 `4.008, 4.004`, Euler `1.062, 1.031`, Euler-Cromer `1.020, 1.010`. These are fixture-specific numerical results, not an accuracy guarantee for arbitrary inputs.
