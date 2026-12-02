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
