"""Generic AI supervisor: learns normal behaviour, raises alarms, names the cause.

The supervisor only WATCHES: it never sends commands to any equipment.

How it works (the same for every module)
  1. A module-specific *feature builder* turns raw signals into features that
     describe each subsystem (trends, spikes, tracking errors, ...).
  2. Features are split into *groups*. Each group is tied to one cause code
     ("leak", "hammer", ...).
  3. For every group a model of "normal" is fitted (mean + covariance ->
     Mahalanobis distance) on normal runs.
  4. Alarm thresholds are calibrated on separate normal runs.
  5. An alarm needs `min_hits` unusual minutes out of the last `window`.
  6. The group that deviates most names the likely cause.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.covariance import EmpiricalCovariance


class GroupedDetector:
    def __init__(self, features, groups, window=10, min_hits=6,
                 warmup_min=60, safety_factor=2.0):
        """features: object with transform(df) and, optionally, fit(train_runs).
        groups: {cause code: [feature columns]}."""
        self.features = features
        self.groups = groups
        self.window = window
        self.min_hits = min_hits
        self.warmup_min = warmup_min
        self.safety_factor = safety_factor

    def fit(self, train_runs, calib_runs):
        """Learn normal behaviour on `train_runs`; calibrate the thresholds on
        other normal runs `calib_runs`."""
        if hasattr(self.features, "fit"):
            self.features.fit(train_runs)
        x_train = pd.concat([self.features.transform(d).iloc[self.warmup_min:] for d in train_runs])
        x_cal = pd.concat([self.features.transform(d).iloc[self.warmup_min:] for d in calib_runs])
        self.models, self.thresholds = {}, {}
        for name, cols in self.groups.items():
            cov = EmpiricalCovariance().fit(x_train[cols].to_numpy())
            self.models[name] = cov
            self.thresholds[name] = self.safety_factor * float(
                cov.mahalanobis(x_cal[cols].to_numpy()).max())
        return self

    def analyze(self, df: pd.DataFrame) -> pd.DataFrame:
        """Per-minute anomaly level, alarm flag and cause code."""
        f = self.features.transform(df)
        ratios = {}
        for name, cols in self.groups.items():
            d2 = self.models[name].mahalanobis(f[cols].to_numpy())
            ratios[name] = d2 / self.thresholds[name]            # > 1 means anomalous
        table = pd.DataFrame(ratios)
        level = table.max(axis=1).to_numpy()
        flag = level > 1.0
        flag[:self.warmup_min] = False
        hits = pd.Series(flag).rolling(self.window, min_periods=1).sum().to_numpy()
        alarm = hits >= self.min_hits
        cause = np.where(flag, table.idxmax(axis=1).to_numpy(), "")
        return pd.DataFrame({"time_h": df["time_h"].to_numpy(), "level": level,
                             "flag": flag, "alarm": alarm, "cause": cause})


def alarm_events(res: pd.DataFrame) -> pd.DataFrame:
    """Group consecutive alarm minutes into events with a dominant cause code."""
    rows = []
    alarm = res["alarm"].to_numpy()
    i, n = 0, len(alarm)
    while i < n:
        if alarm[i]:
            j = i
            while j + 1 < n and alarm[j + 1]:
                j += 1
            seg = res.iloc[i:j + 1]
            causes = seg.loc[seg["cause"] != "", "cause"]
            rows.append({"start_h": float(seg["time_h"].iloc[0]),
                         "end_h": float(seg["time_h"].iloc[-1]),
                         "duration_min": j - i + 1,
                         "cause": causes.mode().iloc[0] if len(causes) else "unknown"})
            i = j + 1
        else:
            i += 1
    return pd.DataFrame(rows, columns=["start_h", "end_h", "duration_min", "cause"])
