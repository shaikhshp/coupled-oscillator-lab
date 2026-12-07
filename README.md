# Coupled Oscillator Lab: Normal Modes, Beating and Driven Response

**Project creators:** Sulaiman Shaikh, Lucas Ruth, and Ghazal Syed Karimi  
**Course:** PHYS 3210: Mechanics I, Fall 2026  
Created as a class project at Kennesaw State University.

**Physics question:** When two masses are joined by a spring, how does coupling change their natural frequencies and redistribute energy? How do damping and a periodic force change the amplitudes and phases of each mass and their center of mass (COM)? Start with the two-mass experiments below; the same simulator accepts chains of 1 to 8 masses.

## Quick start

Download or clone this repository, open a terminal in its root directory, and run the commands below. The tested system is Linux x86_64 with CPython 3.13.9 and a graphical desktop. The installer supplies NumPy and SciPy for numerical calculations, PySide6 and PyQtGraph for the desktop, Matplotlib for report figures, and pytest for verification. The constraints pin the tested libraries; they are not a cross-platform lock.

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -c constraints-linux-py313.txt '.[dev,experiments]'
python -m pip check
python -m oscillator_lab.app
```

For development, use `python -m pip install -e '.[dev,experiments]'` (add the same `-c` constraint on the reference platform). Other platforms can resolve the ranges in `pyproject.toml`, but have not been independently verified. A native graphical session is needed for the desktop, not for figure generation. [Quantitative results and figures](docs/results.md) · [Four-minute demo](docs/demo.md) · [Verification and sign-off](docs/implementation_status.md).

## Operating instructions

1. Choose a preset from the toolbar. The default **Baseline** opens stopped. Click **Run**, then **Pause**. **Step** advances exactly one solver timestep while paused. Playback speed changes wall-clock pacing, not the numerical step.
2. In the setup editor, enter the mass and spring values, drive, and initial positions and velocities. Click **Apply + Restart** to validate them and return to time zero. An invalid draft leaves the current run intact. **Restart** uses the already applied settings.
3. Select **Time**, **Energy**, **Phase**, **Modes**, or **FFT** to inspect the current run. Select masses or COM in the relevant tab. Scene arrows and displacement magnification are visual controls; switching off damping or coupling in the editor is a physical change.
4. In **Response**, choose a drive-frequency range and click **Run sweep**. Lines are particular solutions predicted by the equations. Points are separate RK4 integrations from rest; a point appears only if its sinusoidal fit converges. Use **Diagnostics** to compare integrators.
5. **Save setup** writes the applied experiment to JSON; **Load setup** restores its initial state, not its playback position. **Export** writes retained trajectory or response data as CSV, or a view as PNG. For a long run, start **Record** before playback: it streams from the current sample onward, whereas the screen retains only 6,000 samples.

### Controls and units

| Quantity | Unit and convention |
|---|---|
| Mass; ground/link stiffness; viscous damping | kg; N/m; N s/m. A link responds to the difference between its endpoints. |
| Position, velocity, acceleration | m from static equilibrium, m/s, m/s². Positive motion is to the right. |
| Drive amplitude, angular frequency, phase | N, rad/s, degrees in the editor. At zero phase the force starts at its cosine maximum. Saved physical parameters and response phase use radians. |
| Solver timestep and elapsed time | Seconds. The default RK4 step is 0.005 s. FFT frequency can be displayed in Hz or rad/s; 1 Hz corresponds to 2π rad/s. |
| Mechanical energy, input work, dissipated energy; power | J; W. The energy check is `E - E0 - W_in + Q_loss`, with positive `Q_loss` for heat dissipated. |

### Suggested experiments

| Preset | Settings to notice | What to look for |
|---|---|---|
| **Pure anti-phase mode** | Two 1 kg masses, outer springs 9 N/m, link 4 N/m; start at +0.1 and -0.1 m from rest, no damping or drive. | Both masses move but COM stays at equilibrium. Compare **Pure in-phase mode**: its link does not stretch and its frequency is lower. |
| **Weak beating** | Link 0.5 N/m; displace only mass 1 by 0.1 m and release. | Watch **Energy → Local and link**. A full envelope recurrence takes about 38.7 simulated seconds; use 4x playback. |
| **Baseline** | Damping 0.2 N s/m on each mass; drive mass 1 with 1 N at 3 rad/s. | Compare drive work and damping loss. In **Response**, try 2.5 to 4.5 rad/s and five points to compare theory with fitted mass and COM motion. |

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

## Authorship and tool credits

The group derived the physics and analytical predictions in the [project notes](docs/physics_notes.tex) and developed the overall application design and numerical pseudocode before implementation. OpenAI GPT-6.2 Astra, used through OpenCode, helped translate those materials into a detailed implementation plan, Python solver, Qt interface, automated tests, experiment scripts, figures, and documentation. The assistant also helped audit and correct the implementation. OpenCode was the development interface; NumPy, SciPy, Qt, Matplotlib and pytest are software tools, not additional AI systems. The [audit](docs/audit.md) records concrete defects and checks against the supplied theory.

## Known limitations

The model assumes linear springs, viscous damping and small longitudinal displacements. It does not simulate collisions. A stable timestep is not necessarily accurate; check step refinement. An undamped particular solution is not necessarily an attracting steady state, and phase has no meaning at zero amplitude. FFT resolution depends on the duration of the retained record. The results are simulations, not physical laboratory measurements. Installation on other operating systems and screen-reader usability have not been independently verified.
