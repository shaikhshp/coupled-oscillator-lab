"""Generate all five experiment bundles with the invoking Python interpreter."""
import argparse
from pathlib import Path
import subprocess
import sys


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='new or empty directory (published results are not overwritten)')
    out = parser.parse_args().output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        parser.error(f'output directory is not empty: {out}')
    root = Path(__file__).resolve().parents[1]
    for script, folder in [('conservative', 'conservative'), ('energy_budget', 'energy'),
                           ('forced_response', 'response'), ('convergence', 'convergence'),
                           ('phase_portraits', 'phase')]:
        print(f'Generating {folder} ...', flush=True)
        subprocess.run([sys.executable, str(root/'experiments'/f'{script}.py'), str(out/folder)], check=True)
    print(f'Finished: {out}')
