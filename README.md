# Coupled oscillator laboratory

An interactive PySide6/PyQtGraph desktop laboratory for 1-8 coupled oscillators, backed by a separately testable headless solver. It simulates small longitudinal displacements about equilibrium; there are no collisions or parameter changes within a run.

## Quick start

From the repository root on Linux, use CPython 3.13 (tested: 3.13.9, x86_64). This installs from source without changing system Python. The constraints pin the tested runtime, plotting, and test libraries; they are not a cross-platform lock or a hash-pinned build toolchain.

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -c constraints-linux-py313.txt '.[dev,experiments]'
python -m pip check
python -m oscillator_lab.app
```

For development, use `python -m pip install -e '.[dev,experiments]'` (add the same `-c` constraint on the reference platform). Other platforms can resolve the ranges in `pyproject.toml`, but have not been independently verified. A native graphical session is needed for the desktop, not for figure generation. [Quantitative results and figures](docs/results.md) · [Four-minute demo](docs/demo.md) · [Verification and sign-off](docs/implementation_status.md).

The desktop opens stopped at the two-mass baseline. Choose **Run**, then **Pause** to inspect data or advance one solver step. Use **Apply + Restart** after changing coefficients or initial conditions. Overlays, playback speed and plot selections do not change the physics. **Record** streams all subsequent solver samples; **Export** writes the retained 6,000-sample window, response CSV, current analysis view or screenshot plus the applied setup. For a quick demonstration, load the pure anti-phase preset and watch the COM; then load the baseline and start a numerical sweep in **Response**. [Native application screenshots](docs/screenshots/) show both experiments' desktop workspaces, including a four-mass example.

Keyboard: **F5** Run/Pause, **F6** Step while paused, **Ctrl+R** restart the applied setup, **Ctrl+Return** apply the draft, **Ctrl+S/O** save/load, **F1** Help. Tab moves focus; the mass-count, boundary, drive frequency, timestep and method fields have **Alt+M/B/D/T/H** access keys respectively. On a narrow screen the analysis pane and parameter tables can scroll.

Run `QT_QPA_PLATFORM=offscreen python -m pytest -q` for the full suite. On a desktop, `python scripts/capture_desktop.py` exercises the visible application and refreshes the screenshots. `python -m oscillator_lab.headless examples/baseline.json trajectory.csv --conservative` writes 6,001 samples over 30 simulated seconds and refuses to overwrite an existing file. Omit `--conservative` for damped, driven motion. Run `python -m pytest -q -s tests/test_solver_reference.py` for individual trajectory errors.

`oscillator_lab.headless.load_run(path)` returns a `Simulator`. Call `step()` for exactly one fixed step, `observables()` for energy, power and COM, and `reset()` to restore the initial state and zero the work and heat. `sim.y` is a snapshot ordered `[x, v, W, Q]`. `analysis.modes.normal_modes(sim.config)` returns angular frequencies, mass-normalized column vectors, the full modal damping matrix, and a `project(x, v)` method. The model, units, and acceptance criteria are in [the analytical notes](docs/physics_notes.tex) and [milestone tracker](docs/implementation_status.md).

## Reproduce the headless experiments

From the repository root with the environment above active, generate all figures and their numerical records in a new or empty directory. No graphical display is required. The published [experiment bundles](results/headless/) are available offline and are not overwritten.

```sh
python scripts/reproduce.py /tmp/oscillator-report
```

Each subdirectory contains CSV data, JSON settings, PNG figures and print-ready PDFs. To run one experiment, for example: `python experiments/phase_portraits.py /tmp/phase-only`. Use the [results summary](docs/results.md) as the figure index; the [audit](docs/audit.md) explains numerical conventions and limitations.

Start with the [coupling sweep](results/headless/conservative/coupling_sweep.png), [response comparison](results/headless/response/response.png), [energy budget](results/headless/energy/energy_budget.png), and [step refinement](results/headless/convergence/convergence.png). Each directory includes data, settings, and PDF figures. The tests also audit exported data independently of the code that produced them.

In `oscillator_lab.analysis`, `response.harmonic_response` computes the particular solution. `sweep.run_frequency_sweep` instead integrates from rest and fits complete drive cycles. Both return mass channels first and COM last. Inspect status before interpreting amplitudes. A nonsingular undamped particular solution need not be the long-time motion. `steady_state.fit_steady_state` measures one window; its quality flag alone does not establish settling. `spectrum.mass_com_spectrum` returns uniformly sampled displacement spectra (Hz, peak meters), not a frequency-response curve.
