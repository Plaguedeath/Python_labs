import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
STEPS = ["machine.py", "run_main.py", "run_variants.py", "run_phases.py", "run_profiles.py",
         "microbench.py", "aggbench.py", "chunkbench.py", "run_dictsize.py", "run_trace.py",
         "run_parallel.py", "run_copies.py", "run_v4single.py"]


def main() -> None:
    for step in STEPS:
        print(step, flush=True)
        subprocess.run([sys.executable, str(HERE / step)], check=True)


if __name__ == "__main__":
    main()
