import os
import runpy
import sys

import psutil

script, *args = sys.argv[1:]
sys.argv = [script, *args]
sys.path.insert(0, os.path.dirname(os.path.abspath(script)))
try:
    runpy.run_path(script, run_name="__main__")
finally:
    sys.stdout.flush()
    me = psutil.Process()
    cpu = me.cpu_times()
    if sys.platform == "win32":
        peak = me.memory_info().peak_wset
    else:
        import resource
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        peak *= 1 if sys.platform == "darwin" else 1024
    print(f"RES {cpu.user} {cpu.system} {peak} {os.getpid()}", file=sys.stderr)
