"""Check the AI supervisor: false alarms on normal runs and detection of faults."""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from anomaly import alarm_events, train_default_detector
from simulation import FAULT_KINDS, Fault, simulate

det = train_default_detector()
print("thresholds:", {k: round(v, 1) for k, v in det.thresholds.items()}, "\n")

# ---- 1. normal operation: there must be no alarms ----
N_NORMAL = 40
false_alarm_runs = 0
for s in range(2000, 2000 + N_NORMAL):
    rng = np.random.default_rng(s)
    df = simulate(mean_temp=float(rng.uniform(-8, 10)), swing=float(rng.uniform(2, 6)),
                  drift=float(rng.uniform(-0.4, 0.4)), seed=s)
    if det.analyze(df)["alarm"].any():
        false_alarm_runs += 1
print(f"Normal runs with a false alarm: {false_alarm_runs} / {N_NORMAL}\n")

# ---- 2. faults ----
print(f"{'fault':14s} {'severity':>8s} {'detected':>9s} {'median delay, min':>18s} {'correct cause':>14s}")
for kind in FAULT_KINDS:
    for sev in (0.7, 1.0, 1.5):
        delays, ok_cause, det_n, effective = [], 0, 0, 0
        for s in range(3000, 3012):
            rng = np.random.default_rng(s)
            fault = Fault(kind, start_h=float(rng.uniform(15, 40)), duration_h=8.0, severity=sev)
            df = simulate(mean_temp=float(rng.uniform(-6, 8)), swing=4.0, drift=0.2,
                          seed=s, fault=fault)
            if kind == "valve_stuck":
                # a stuck valve is only a problem if it actually disturbs the process
                w = df["fault_active"].to_numpy()
                if (df["t_sup"] - df["t_set"])[w].abs().max() < 3.0:
                    continue
            effective += 1
            ev = alarm_events(det.analyze(df))
            ev = ev[(ev["end_h"] >= fault.start_h) & (ev["start_h"] <= fault.start_h + fault.duration_h + 1)]
            if len(ev):
                det_n += 1
                delays.append((ev["start_h"].iloc[0] - fault.start_h) * 60)
                key = {"leak": "leak", "hammer": "water hammer",
                       "sensor_stuck": "sensor failure", "valve_stuck": "valve"}[kind]
                ok_cause += key in ev["likely_cause"].iloc[0]
        med = f"{np.median(delays):.0f}" if delays else "-"
        print(f"{kind:14s} {sev:8.1f} {det_n:>4d}/{effective:<4d} {med:>18s} {ok_cause:>9d}/{det_n}")

# ---- 3. demo figure ----
if "--plot" in sys.argv:
    fault = Fault("leak", start_h=30, duration_h=8, severity=1.0)
    df = simulate(mean_temp=4, swing=4, drift=0.2, seed=7, fault=fault)
    res = det.analyze(df)
    fig, ax = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
    ax[0].plot(df.time_h, df.t_sup, label="Supply T"); ax[0].plot(df.time_h, df.t_ret, label="Return T")
    ax[0].plot(df.time_h, df.t_set, "--", label="Setpoint"); ax[0].legend(); ax[0].set_ylabel("deg C")
    ax[1].plot(df.time_h, df.pressure, color="tab:purple"); ax[1].set_ylabel("Pressure, bar")
    ax[2].semilogy(res.time_h, res.level.clip(lower=1e-3)); ax[2].axhline(1, color="r", ls="--")
    ax[2].set_ylabel("Anomaly level (1 = alarm limit)"); ax[2].set_xlabel("Time, h")
    for a in ax:
        a.axvspan(fault.start_h, fault.start_h + fault.duration_h, color="grey", alpha=0.15)
        a.fill_between(res.time_h, *a.get_ylim(), where=res.alarm, color="red", alpha=0.25)
    plt.tight_layout(); plt.savefig("demo.png", dpi=130)
    print("saved demo.png")
