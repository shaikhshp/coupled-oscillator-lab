"""Run an SI preset and stream every solver step (including t=0) to CSV."""

import argparse
import csv
import json
from dataclasses import fields, replace
from pathlib import Path

import numpy as np

from .physics.config import InitialConditions, SystemConfig
from .physics.simulator import Simulator


def load_run(path, conservative=False, *, max_masses=None):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object containing an SI preset")
    if data.get("schema_version") != 1 or data.get("units") != "SI":
        raise ValueError("Expected a version 1 SI preset")
    if max_masses is not None and len(data['system']['masses']) > max_masses:
        raise ValueError(f'Desktop supports 1 to {max_masses} masses')
    config = SystemConfig(**data["system"])
    if conservative:
        config = replace(config, b_ground=np.zeros(config.n), c_link=np.zeros(config.n-1),
                         drive_amplitude=np.zeros(config.n))
    return Simulator(config, InitialConditions(**data["initial"]), **data["numerics"])


def save_preset(path, sim):
    """Save the applied initial experiment, not the current time or trajectory."""
    def values(obj):
        return {f.name: np.asarray(getattr(obj, f.name)).tolist() for f in fields(obj)}

    data = dict(schema_version=1, units="SI", system=values(sim.config),
                initial=values(sim.initial), numerics=dict(h=sim.h, method=sim.method))
    Path(path).write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("preset", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--steps", type=int, default=6000)
    parser.add_argument("--conservative", action="store_true", help="disable drive and damping")
    args = parser.parse_args(argv)
    if args.steps < 0:
        parser.error("steps must be nonnegative")
    sim = load_run(args.preset, args.conservative)
    n = sim.config.n
    with args.output.open("x", newline="", encoding="utf-8") as file:
        rows = csv.writer(file)
        rows.writerow(["t_s", *(f"x{i+1}_m" for i in range(n)),
                       *(f"v{i+1}_m_s" for i in range(n)), "W_J", "Q_J", "E_J", "balance_J"])
        for step in range(args.steps + 1):
            if step:
                sim.step()
            obs = sim.observables()
            rows.writerow([sim.t, *sim.y, obs.E, obs.balance])
    print(f"Saved {args.steps + 1} samples through {sim.t:g} s to {args.output}")


if __name__ == "__main__":
    main()
