"""Water supply: a booster pump station feeding the building.

Residents draw water following a daily profile (morning, noon and evening
peaks, very little at night). The pump keeps pressure near a setpoint; the
pressure sags a little when demand is high. Pump power follows the hydraulic
power needed, divided by the pump efficiency.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from core.base import Fault

P_SET = 4.0        # bar, pressure setpoint
DROOP = 0.02       # bar per (m3/h)^2, pressure sag under load
DP_PUMP = 2.0e5    # Pa, pressure added by the pump
ETA = 0.55         # pump efficiency (new pump)
P_IDLE = 0.15      # kW, pump electronics / idling

FAULT_KINDS = ("leak", "burst", "pump_wear", "hunting")


def demand_profile(hour):
    """Expected water demand of the building, m3/h, by hour of the day."""
    h = np.asarray(hour, dtype=float)
    g = lambda c, w: np.exp(-(((h - c + 12) % 24 - 12) / w) ** 2)
    return 0.35 + 4.2 * g(7.5, 1.3) + 1.8 * g(13.0, 2.2) + 3.6 * g(19.5, 1.7)


def _ramp(t_h, start_h, ramp_h, end_h):
    """0 before start, rises to 1 over ramp_h, back to 0 after end."""
    up = np.clip((t_h - start_h) / max(ramp_h, 1e-6), 0.0, 1.0)
    return np.where(t_h <= end_h, up, 0.0)


def simulate(env: pd.DataFrame, fault: Fault | None = None, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed + 2000)
    t_h = env["time_h"].to_numpy()
    hour = env["hour_of_day"].to_numpy()
    n = len(t_h)

    # demand: profile * daily scale * slow multiplicative noise
    day = (t_h // 24).astype(int)
    scales = 1.0 + rng.normal(0, 0.08, size=day.max() + 1)
    noise = np.zeros(n)
    for i in range(1, n):
        noise[i] = 0.92 * noise[i - 1] + rng.normal(0, 0.05)
    demand = demand_profile(hour) * scales[day] * np.exp(noise)

    extra = np.zeros(n)          # extra flow from leak / burst, m3/h
    eta_factor = np.ones(n)
    idle_extra = np.zeros(n)
    p_osc = np.zeros(n)
    active = np.zeros(n, dtype=bool)

    if fault is not None:
        s, e, sev = fault.start_h, fault.start_h + fault.duration_h, fault.severity
        active = (t_h >= s) & (t_h <= e)
        if fault.kind == "leak":
            extra = 0.8 * sev * _ramp(t_h, s, 20 / 60, e)
        elif fault.kind == "burst":
            extra = 7.0 * sev * _ramp(t_h, s, 3 / 60, e)
        elif fault.kind == "pump_wear":
            r = _ramp(t_h, s, 1.0, e)
            eta_factor = 1.0 - 0.30 * sev * r
            idle_extra = 0.05 * sev * r
        elif fault.kind == "hunting":
            p_osc = 0.3 * sev * np.sin(2 * np.pi * (t_h - s) * 60 / 5.0) * active
        else:
            raise ValueError(f"unknown fault kind: {fault.kind}")

    total = demand + extra
    pressure = P_SET - DROOP * total ** 2 + p_osc + rng.normal(0, 0.02, n)
    hyd_kw = total / 3600.0 * DP_PUMP / (ETA * eta_factor) / 1000.0
    pump_kw = P_IDLE + idle_extra + hyd_kw + rng.normal(0, 0.01, n)
    flow = total + rng.normal(0, 0.04, n)

    return pd.DataFrame({"time_h": t_h, "hour": hour, "flow": flow,
                         "pressure": pressure, "pump_kw": pump_kw, "fault_active": active})
