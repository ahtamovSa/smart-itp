"""Simulator of an individual heating substation (ITP) with fault injection.

Model (1-minute time step):
  * Building: one thermal mass losing heat to the outdoors.
  * Radiators: heat output depends on supply temperature and flow.
  * Substation: a mixing valve blends hot network water with return water.
    A PI controller moves the valve so that the supply temperature follows
    the weather-compensated setpoint (the "heating curve").
  * Sensors: measured values get realistic noise.

Two control modes are available:
  * "auto"   - weather compensation, setpoint follows outdoor temperature.
  * "manual" - the setpoint is adjusted by an operator only every
               `manual_period_h` hours (the problem we want to solve).

Faults can be injected to test the AI monitor:
  leak, hammer, sensor_stuck, valve_stuck
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

# ---------------- Building / substation parameters ----------------
T_IN_SET = 21.0     # desired indoor temperature, deg C
UA = 5.0            # building heat loss coefficient, kW/K
C_BLD = 100.0       # building thermal capacity, kWh/K
K_RAD = 3.33        # radiator heat transfer coefficient, kW/K
MCP = 8.2           # water flow * heat capacity, kW/K
T_NET = 110.0       # district heating network supply temperature, deg C
P_NOM = 4.5         # nominal system pressure, bar
TAU_SUP = 3.0       # supply temperature lag, min
DT = 1.0            # time step, min

# PI controller for the valve
KP = 0.008
KI = 0.0015
VALVE_RATE = 0.05   # max valve movement per minute (fraction of full stroke)

FAULT_KINDS = {
    "leak": "Pipe leak (pressure falls steadily)",
    "hammer": "Water hammer (pressure spikes)",
    "sensor_stuck": "Return temperature sensor stuck",
    "valve_stuck": "Mixing valve stuck",
}


@dataclass
class Fault:
    kind: str                 # one of FAULT_KINDS
    start_h: float            # when the fault starts, hours from t=0
    duration_h: float = 8.0
    severity: float = 1.0     # 0.5 = mild, 1 = default, 2 = severe


def heating_curve(t_out):
    """Supply temperature setpoint as a function of outdoor temperature."""
    sp = 95.0 - (np.asarray(t_out, dtype=float) + 20.0) * (54.0 / 30.0)
    return np.clip(sp, 30.0, 95.0)


def make_weather(hours, mean_temp, swing, drift, seed):
    """Outdoor temperature: daily cycle + slow drift + weather fronts."""
    rng = np.random.default_rng(seed)
    n = int(hours * 60)
    t = np.arange(n) / 60.0
    daily = -swing * np.cos(2 * np.pi * (t - 3) / 24)   # coldest at 03:00
    front = np.zeros(n)
    for i in range(1, n):
        front[i] = front[i - 1] * 0.999 + rng.normal(0, 0.03)
    return mean_temp + daily + drift * t / 24 + front


def radiator_heat(t_sup, t_in):
    """Heat delivered to the building (kW) for given supply temperature."""
    q = K_RAD * (t_sup - t_in) / (1 + K_RAD / (2 * MCP))
    return max(q, 0.0)


def simulate(hours=72, mean_temp=4.0, swing=4.0, drift=0.0, seed=0,
             mode="auto", fault: Fault | None = None,
             manual_period_h=48.0, manual_margin=3.0) -> pd.DataFrame:
    rng = np.random.default_rng(seed + 1000)
    t_out_true = make_weather(hours, mean_temp, swing, drift, seed)
    n = len(t_out_true)
    t_h = np.arange(n) / 60.0

    # ---- setpoint ----
    if mode == "auto":
        t_set = heating_curve(t_out_true)
    else:
        # operator re-adjusts rarely, and adds a safety margin
        idx = (np.floor(t_h / manual_period_h) * manual_period_h * 60).astype(int)
        t_set = np.clip(heating_curve(t_out_true[idx]) + manual_margin, 30, 95)

    # ---- fault window ----
    active = np.zeros(n, dtype=bool)
    if fault is not None:
        active = (t_h >= fault.start_h) & (t_h < fault.start_h + fault.duration_h)

    # ---- initial state (steady) ----
    t_in = T_IN_SET
    t_sup = float(t_set[0])
    q = radiator_heat(t_sup, t_in)
    t_ret = t_sup - q / MCP
    u = float(np.clip((t_sup - t_ret) / (T_NET - t_ret), 0, 1))
    integ = u / KI
    u_frozen = None

    t_sup_a = np.zeros(n)
    t_ret_a = np.zeros(n)
    t_in_a = np.zeros(n)
    u_a = np.zeros(n)
    q_a = np.zeros(n)

    for i in range(n):
        valve_stuck = fault is not None and fault.kind == "valve_stuck" and active[i]
        if valve_stuck:
            if u_frozen is None:
                u_frozen = u
            u = u_frozen
        else:
            u_frozen = None
            e = t_set[i] - t_sup
            integ += e * DT
            raw = KP * e + KI * integ
            u_cmd = min(max(raw, 0.0), 1.0)
            if u_cmd != raw:                 # anti-windup
                integ -= e * DT
            u += min(max(u_cmd - u, -VALVE_RATE), VALVE_RATE)

        t_sup_ss = t_ret + u * (T_NET - t_ret)
        t_sup += DT / TAU_SUP * (t_sup_ss - t_sup)
        q = radiator_heat(t_sup, t_in)
        t_ret = t_sup - q / MCP
        t_in += (q - UA * (t_in - t_out_true[i])) * DT / 60.0 / C_BLD

        t_sup_a[i], t_ret_a[i], t_in_a[i], u_a[i], q_a[i] = t_sup, t_ret, t_in, u, q

    # ---- pressure ----
    p = P_NOM + 0.08 * np.sin(2 * np.pi * t_h / 24) + rng.normal(0, 0.02, n)
    if fault is not None and fault.kind == "leak":
        end = fault.start_h + fault.duration_h
        deficit = 0.5 * fault.severity * (np.clip(t_h, fault.start_h, end) - fault.start_h)
        recovery = np.clip(1 - (t_h - end) / 0.5, 0, 1)          # 30 min repair ramp
        deficit = np.where(t_h > end, deficit * recovery, deficit)
        p = np.maximum(p - deficit, 1.0)
    if fault is not None and fault.kind == "hammer":
        ring = 0.0
        prob = min(0.04 * fault.severity, 0.5)
        for i in range(n):
            ring *= -0.6                                           # damped ringing
            if active[i] and rng.random() < prob:
                ring += (1.5 + 1.5 * rng.random()) * fault.severity
            p[i] += ring

    # ---- measured values (with sensor noise) ----
    t_out_m = t_out_true + rng.normal(0, 0.1, n)
    t_sup_m = t_sup_a + rng.normal(0, 0.15, n)
    t_ret_m = t_ret_a + rng.normal(0, 0.2, n)
    if fault is not None and fault.kind == "sensor_stuck" and active.any():
        first = int(np.argmax(active))
        t_ret_m[active] = t_ret_m[first]

    return pd.DataFrame({
        "time_h": t_h,
        "t_out": t_out_m,
        "t_set": t_set,
        "t_sup": t_sup_m,
        "t_ret": t_ret_m,
        "t_in": t_in_a,
        "valve": u_a,
        "pressure": p,
        "q_kw": q_a,
        "fault_active": active,
    })


def summarize(df: pd.DataFrame) -> dict:
    """Energy and comfort summary of one run."""
    return {
        "energy_kwh": float(df["q_kw"].sum() / 60.0),
        "overheat_h": float((df["t_in"] > T_IN_SET + 1.5).sum() / 60.0),
        "underheat_h": float((df["t_in"] < T_IN_SET - 1.5).sum() / 60.0),
        "mean_t_in": float(df["t_in"].mean()),
    }
