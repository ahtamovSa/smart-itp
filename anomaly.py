"""AI supervisor for the heating substation.

The supervisor only WATCHES: it never sends commands to the PLC, valves or
pumps. It learns what normal operation looks like from data and raises an
alarm when the signals leave that normal behaviour.

How it works
  1. Engineered features describe each subsystem (pressure level and trend,
     pressure spikes, setpoint tracking, behaviour of the return sensor).
  2. A learned model of "normal" is fitted for each group of features
     (mean + covariance -> Mahalanobis distance). A regression model also
     learns the expected return temperature from the supply temperature.
  3. Alarm thresholds are calibrated on separate normal runs.
  4. Every group is tied to one failure mode, so an alarm comes with an
     explanation of the most likely cause.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.covariance import EmpiricalCovariance
from sklearn.linear_model import LinearRegression

from simulation import simulate

# feature group -> (features, explanation shown to the operator)
GROUPS = {
    "leak": (["p", "p_slope60"],
             "Pressure is falling steadily - possible pipe leak"),
    "hammer": (["lp_std10"],
               "Pressure spikes - possible water hammer"),
    "valve": (["err"],
              "Supply temperature does not follow the setpoint - possible valve / actuator fault"),
    "sensor": (["lret_std30", "ret_resid"],
               "Return temperature sensor reads a constant value - possible sensor failure"),
}

WARMUP_MIN = 60        # ignore the first hour (rolling windows are not filled)
SAFETY_FACTOR = 2.0    # threshold = SAFETY_FACTOR * max distance seen in normal data


def base_features(df: pd.DataFrame) -> pd.DataFrame:
    f = pd.DataFrame(index=df.index)
    p_med = df["pressure"].rolling(10, min_periods=1).median()
    f["p"] = p_med
    f["p_slope60"] = (p_med - p_med.shift(60)).fillna(0.0)
    f["lp_std10"] = np.log(df["pressure"].rolling(10, min_periods=10).std() + 1e-3)
    f["err"] = df["t_sup"] - df["t_set"]
    f["lret_std30"] = np.log(df["t_ret"].rolling(30, min_periods=30).std() + 1e-3)
    return f


class ITPAnomalyDetector:
    def __init__(self, window=10, min_hits=6):
        self.window = window        # alarm needs `min_hits` flagged minutes
        self.min_hits = min_hits    # out of the last `window` minutes

    # ---------- features ----------
    def features(self, df: pd.DataFrame) -> pd.DataFrame:
        f = base_features(df)
        expected_ret = self.ret_model.predict(df[["t_sup"]].to_numpy())
        f["ret_resid"] = (df["t_ret"] - expected_ret).rolling(5, min_periods=1).mean()
        return f.bfill().fillna(0.0)

    # ---------- training ----------
    def fit(self, train_runs, calib_runs):
        """Learn normal behaviour on `train_runs`; calibrate the thresholds on
        other normal runs `calib_runs`."""
        tr = pd.concat([d.iloc[WARMUP_MIN:] for d in train_runs])
        self.ret_model = LinearRegression().fit(tr[["t_sup"]].to_numpy(), tr["t_ret"].to_numpy())

        x_train = pd.concat([self.features(d).iloc[WARMUP_MIN:] for d in train_runs])
        x_cal = pd.concat([self.features(d).iloc[WARMUP_MIN:] for d in calib_runs])
        self.models, self.thresholds = {}, {}
        for name, (cols, _) in GROUPS.items():
            cov = EmpiricalCovariance().fit(x_train[cols].to_numpy())
            self.models[name] = cov
            self.thresholds[name] = SAFETY_FACTOR * float(cov.mahalanobis(x_cal[cols].to_numpy()).max())
        return self

    # ---------- monitoring ----------
    def analyze(self, df: pd.DataFrame) -> pd.DataFrame:
        """Per-minute anomaly level, alarm flag and likely cause."""
        f = self.features(df)
        ratios = {}
        for name, (cols, _) in GROUPS.items():
            d2 = self.models[name].mahalanobis(f[cols].to_numpy())
            ratios[name] = d2 / self.thresholds[name]            # > 1 means anomalous
        table = pd.DataFrame(ratios)
        level = table.max(axis=1).to_numpy()
        flag = level > 1.0
        flag[:WARMUP_MIN] = False
        hits = pd.Series(flag).rolling(self.window, min_periods=1).sum().to_numpy()
        alarm = hits >= self.min_hits

        worst = table.idxmax(axis=1).to_numpy()
        cause = np.where(flag, [GROUPS[g][1] for g in worst], "")
        return pd.DataFrame({"time_h": df["time_h"].to_numpy(), "level": level,
                             "flag": flag, "alarm": alarm, "cause": cause})


def alarm_events(res: pd.DataFrame) -> pd.DataFrame:
    """Group consecutive alarm minutes into events with a dominant cause."""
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
            cause = causes.mode().iloc[0] if len(causes) else "Unusual combination of signals"
            rows.append({"start_h": float(seg["time_h"].iloc[0]),
                         "end_h": float(seg["time_h"].iloc[-1]),
                         "duration_min": j - i + 1,
                         "likely_cause": cause})
            i = j + 1
        else:
            i += 1
    return pd.DataFrame(rows, columns=["start_h", "end_h", "duration_min", "likely_cause"])


def train_default_detector(seed=0) -> ITPAnomalyDetector:
    """Train on simulated normal operation under varied weather."""
    rng = np.random.default_rng(seed)

    def runs(k, offset):
        return [simulate(hours=72,
                         mean_temp=float(rng.uniform(-10, 12)),
                         swing=float(rng.uniform(2, 6)),
                         drift=float(rng.uniform(-0.5, 0.5)),
                         seed=offset + j, mode="auto") for j in range(k)]

    return ITPAnomalyDetector().fit(runs(12, 100), runs(8, 500))
