"""Check the AI supervisor of every registered module:
false alarms on normal runs and detection of injected faults.

Run:  python evaluate.py          (table in the terminal)
      python evaluate.py --plot   (also saves demo.png)
"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from core.base import Fault
from core.center import run_module
from core.environment import make_environment
from modules import load_modules
from ui.charts import module_figure
from ui.i18n import TEXT

N_NORMAL = 40
SEEDS = range(3000, 3012)
SEVERITIES = (0.7, 1.0, 1.5)


def env_for(seed):
    rng = np.random.default_rng(seed)
    return make_environment(72, float(rng.uniform(-6, 8)), 4.0, 0.2, seed), rng


def evaluate(module):
    print(f"\n=== {module.display_name('en')} ===")
    print("thresholds:", {k: round(v, 1) for k, v in module.detector.thresholds.items()})

    # 1. normal operation: there must be no alarms
    false_runs = 0
    for s in range(2000, 2000 + N_NORMAL):
        rng = np.random.default_rng(s)
        env = make_environment(72, float(rng.uniform(-8, 10)), float(rng.uniform(2, 6)),
                               float(rng.uniform(-0.4, 0.4)), s)
        if len(run_module(module, env, None, s).events):
            false_runs += 1
    print(f"Normal runs with a false alarm: {false_runs} / {N_NORMAL}\n")

    # 2. injected faults
    print(f"{'fault':14s} {'severity':>8s} {'detected':>9s} {'median delay, min':>18s} {'correct cause':>14s}")
    for kind in module.faults:
        for sev in SEVERITIES:
            delays, ok_cause, det_n, effective = [], 0, 0, 0
            for s in SEEDS:
                env, rng = env_for(s)
                fault = Fault(kind, start_h=float(rng.uniform(15, 40)), duration_h=8.0, severity=sev)
                r = run_module(module, env, fault, s)
                if not module.is_effective(r.df, fault):
                    continue
                effective += 1
                ev = r.events[(r.events["end_h"] >= fault.start_h)
                              & (r.events["start_h"] <= fault.start_h + fault.duration_h + 1)]
                if len(ev):
                    det_n += 1
                    delays.append((ev["start_h"].iloc[0] - fault.start_h) * 60)
                    ok_cause += ev["cause"].iloc[0] == module.expected_cause.get(kind)
            med = f"{np.median(delays):.0f}" if delays else "-"
            print(f"{kind:14s} {sev:8.1f} {det_n:>4d}/{effective:<4d} {med:>18s} {ok_cause:>9d}/{det_n}")


if __name__ == "__main__":
    modules = load_modules()
    for m in modules:
        evaluate(m)

    if "--plot" in sys.argv:
        m = modules[0]
        env = make_environment(72, 4, 4.0, 0.2, 7)
        fault = Fault(next(iter(m.faults)), start_h=30, duration_h=8, severity=1.0)
        r = run_module(m, env, fault, 7)
        fig = module_figure(m, r.df, r.res, r.fault, "en", TEXT["en"])
        fig.savefig("demo.png", dpi=130)
        plt.close(fig)
        print("\nsaved demo.png")
