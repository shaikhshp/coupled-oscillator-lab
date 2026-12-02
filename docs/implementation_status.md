# Coupled oscillator lab: implementation status

**Current gate:** M0-M2 verified for the headless solver. M3 (desktop) has not started. Do not expose variable N in the UI until M4 passes.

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
| M4 Two-mass measurements and exports | B/C | M3 | `[ ]` | Fit known complex sinusoid and well-damped simulated mass/COM responses; suppress undefined phase and flag singular or unsettled points. Test FFT units/scaling, worker cancellation, stale results, and shutdown. Reproduce an exported measurement from its settings. | - |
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
| A | `[ ]` | Mode splitting versus coupling: predicted and measured frequencies. | - |
| B | `[ ]` | Beating demo and coupling sweep: measured envelope periods versus exact predictions, local and link energy separate. | - |
| C | `[ ]` | Both masses and COM: analytical amplitude/phase curves and measured points across both modes. | - |
| D | `[ ]` | Damping effects: decay, resolved peak heights and widths. First experiment to defer if necessary. | - |
| E | `[ ]` | Conservative and forced energy budgets: compare E to E0 + W - Q and plot the residual. | - |
| F | `[ ]` | Equal-duration Euler, Euler-Cromer, and RK4 runs: drift and error versus step size. | - |

## Evidence log

Enter exact commands actually run (or manual checks actually performed), environment, observed result including failures, and artifact path. Offscreen Qt and real desktop verification remain pending.

| Date | ID | Command or check | Actual result / artifact | Remaining action |
|---|---|---|---|---|
| 2026-12-01 | Planning | Read AGENTS.md, physics_notes.tex, and build_plan.md in full; initialize tracker. | Documentation only. No application code, test run, simulation, or desktop verification in this pass. | Start M0 when implementation is authorized. |
| 2026-12-01 | M0 | `.venv/bin/python -m pip install -e '.[dev]'`; `.venv/bin/python -m pip check` | Editable 0.1.0 installed; no broken requirements. Linux, Python 3.13.9, NumPy 2.5.5, SciPy 1.18.1, pytest 9.2.0. | Independent clean-machine install is an M6 check. |
| 2026-12-01 | M1 | `.venv/bin/python -m oscillator_lab.headless examples/baseline.json trajectory.csv --conservative` | 6,001 uniform samples including t=0 through 30 s, h=0.005 s. CSV columns include time, both positions and velocities, W, Q, E, and balance. | Regenerate with an unused output filename. |
| 2026-12-01 | M2 | `.venv/bin/python -m pytest -q -s` | 43 passed in 3.61 s. Printed independent trajectory errors and step-halving orders (below). | Added a direct N=1 SHO trajectory test before final run. |
| 2026-12-01 | M0-M2 | `.venv/bin/python -m pytest -q` | 44 passed, 1 warning in 3.55 s. Warning is intentional: forward Euler amplifies an undamped oscillator. No failing test or tolerance relaxation. | M3 not started. |

### Numerical evidence (maximum absolute errors over sampled times)

- Baseline conservative: exact symmetric/antisymmetric superposition versus RK4 gave `1.0363e-8 m` position error, `4.1287e-8 m/s` velocity error and `2.9322e-10 J` energy drift (about `4.51e-9` of initial energy). Position and velocity scales for comparison: `0.1 m` and `0.05*(3+sqrt(17)) m/s`.
- Asymmetric forced/damped test including a link dashpot: production RK4 versus a separately written scalar force/power RHS integrated with SciPy DOP853, 8 s, h=0.005 s. Maximum differences: `5.3475e-10 m`, `1.4486e-9 m/s`, `7.2187e-10 J` work, `3.2645e-10 J` heat. Maximum absolute energy-budget residual `4.4828e-10 J`.
- Free chain with unequal masses and internal damping: maximum COM position/velocity errors from uniform drift `1.5543e-15 m` / `4.4409e-16 m/s`.
- On the same 2 s SHO comparison grid, halving h from 0.02 to 0.01 to 0.005 s gave displacement orders RK4 `4.008, 4.004`, Euler `1.062, 1.031`, Euler-Cromer `1.020, 1.010`. These are fixture-specific numerical results, not an accuracy guarantee for arbitrary inputs.
