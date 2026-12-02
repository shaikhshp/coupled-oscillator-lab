# Coupled oscillator laboratory

This milestone is a headless Python package. It simulates small longitudinal displacements about equilibrium; there are no collisions or parameter changes within a run. The desktop application is not yet implemented.

From the repository root, in a virtual environment:

```sh
python -m pip install -e '.[dev]'
python -m pytest -q
python -m oscillator_lab.headless examples/baseline.json trajectory.csv --conservative
```

The last command writes 6,001 uniformly spaced samples over 30 simulated seconds and refuses to overwrite an existing file. Omit `--conservative` for the preset's damped, driven motion. Use `--steps` to change duration. Run `python -m pytest -q -s tests/test_solver_reference.py` for measured trajectory errors and convergence orders.

`oscillator_lab.headless.load_run(path)` returns a `Simulator`. Call `step()` for exactly one fixed step, `observables()` for energy, power and COM, and `reset()` to restore the initial state and zero the work and heat. `sim.y` is a snapshot ordered `[x, v, W, Q]`. `analysis.modes.normal_modes(sim.config)` returns angular frequencies, mass-normalized column vectors, the full modal damping matrix, and a `project(x, v)` method. The model, units, and acceptance criteria are in [the analytical notes](docs/physics_notes.tex) and [milestone tracker](docs/implementation_status.md).

## Reproduce the headless experiments

From the repository root, run the following in the project environment. Scripts regenerate the named output files; use another directory to retain an earlier run. No Qt or display is needed.

```sh
.venv/bin/python -m pip install -e '.[dev,experiments]'
.venv/bin/python experiments/conservative.py results/headless/conservative
.venv/bin/python experiments/forced_response.py results/headless/response
.venv/bin/python experiments/energy_budget.py results/headless/energy
.venv/bin/python experiments/convergence.py results/headless/convergence
.venv/bin/python -m pytest -q
```

Start with the [coupling sweep](results/headless/conservative/coupling_sweep.png), [response comparison](results/headless/response/response.png), [energy budget](results/headless/energy/energy_budget.png), and [step refinement](results/headless/convergence/convergence.png). Each directory includes data, settings, and PDF figures. The tests also audit exported data independently of the code that produced them.

In `oscillator_lab.analysis`, `response.harmonic_response` computes the particular solution. `sweep.run_frequency_sweep` instead integrates from rest and fits complete drive cycles. Both return mass channels first and COM last. Inspect status before interpreting amplitudes. A nonsingular undamped particular solution need not be the long-time motion. `steady_state.fit_steady_state` measures one window; its quality flag alone does not establish settling. `spectrum.mass_com_spectrum` returns uniformly sampled displacement spectra (Hz, peak meters), not a frequency-response curve.
