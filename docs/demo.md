# Four-minute live demonstration

Before class: activate the quick-start environment, run `python -m oscillator_lab.app`, and keep [results](results.md) open locally. No network or long sweep is needed during the talk. Resize the scene/plot splitter once for the projector.

| Time | Action | What to point out |
|---|---|---|
| 0:00-0:45 | Select **Pure anti-phase mode**, press F5, show **Time** then **Modes**. | Opposite displacements leave the mass-weighted COM stationary. The link stretches; this is the higher undamped frequency, sqrt(17) rad/s. |
| 0:45-1:25 | Select **Weak beating**, choose 4x playback, press F5; open **Energy**, select **Local and link**. | Energy passes between masses. The shared spring has its own energy. Switch to the [local/modal energy figure](../results/headless/phase/beating_energy.pdf) to contrast the conserved normal-mode energies. |
| 1:25-2:15 | Select **Baseline**, return to 1x, run. Open **Energy**, compare the **Budget** and **Balance** views. Pause with F5 and step with F6. | Work adds energy; damping exports it. The residual is E minus E0 minus W plus Q. One step advances 0.005 s regardless of playback speed. |
| 2:15-3:10 | Open **Response**. Show the two mass curves and COM. Start a small sweep (2.5 to 4.5 rad/s, five points). If time is short, show the [verified nine-point figure](../results/headless/response/response.pdf) while it runs. | Curves are predictions; points come from time integrations from rest. The finite damped dip is not a measured undamped zero. COM is a complex weighted sum. |
| 3:10-3:45 | Show the [energy drift comparison](../results/headless/convergence/energy_drift.pdf). | Same h and initial state; forward Euler gains energy without a drive. Step halving measures order, while the long trace shows the error accumulating. |
| 3:45-4:00 | Select **N=4 fixed-free chain** and run; close the application. | Same equations and controls apply to longer chains. If the projector fails, use the [native screenshots](screenshots/) and exported PDFs. |

**Partner sign-off:** install on the presentation machine, run the suite, load a saved preset, export and reopen a CSV, rehearse the timing, and check projector contrast. Verify course AI-use/attribution requirements before submission. Application code, tests and report preparation were AI-assisted; the analytical starting point is the supplied [physics notes](physics_notes.tex). The results are simulations, not experimental laboratory data.
