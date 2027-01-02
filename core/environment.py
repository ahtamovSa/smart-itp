"""The shared environment of the building: outdoor weather and time of day.

All modules receive the same environment, so they react to the same
conditions - this is what lets the building respond to its surroundings.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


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


def make_environment(hours=72, mean_temp=4.0, swing=4.0, drift=0.0, seed=0) -> pd.DataFrame:
    """One row per minute: time, true outdoor temperature, hour of the day."""
    t_out = make_weather(hours, mean_temp, swing, drift, seed)
    t_h = np.arange(len(t_out)) / 60.0
    return pd.DataFrame({"time_h": t_h, "t_out_true": t_out, "hour_of_day": t_h % 24})
