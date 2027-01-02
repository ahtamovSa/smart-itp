"""Heating module: individual heating substation (ITP).

This is the first module of the Smart Building system and the reference
example of how a module is built:
  * heating_sim.py   - physics of the substation (the "world")
  * HeatingFeatures  - features that describe each subsystem
  * GROUPS           - which features watch which failure mode
  * HeatingModule    - connects everything to the common module interface
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

from core.base import BuildingModule, Cause, ExtraView, Fault, Panel, Series
from core.detector import GroupedDetector
from modules import heating_sim
from modules.heating_extras import render_savings

# cause code -> feature columns that watch for it
GROUPS = {
    "leak": ["p", "p_slope60"],
    "hammer": ["lp_std10"],
    "valve": ["err"],
    "sensor": ["lret_std30", "ret_resid"],
}

WARMUP_MIN = 60


class HeatingFeatures:
    """Turns raw substation signals into features for the detector."""

    def fit(self, runs):
        # learn the expected return temperature from the supply temperature
        tr = pd.concat([d.iloc[WARMUP_MIN:] for d in runs])
        self.ret_model = LinearRegression().fit(tr[["t_sup"]].to_numpy(), tr["t_ret"].to_numpy())

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        f = pd.DataFrame(index=df.index)
        p_med = df["pressure"].rolling(10, min_periods=1).median()
        f["p"] = p_med                                                   # pressure level
        f["p_slope60"] = (p_med - p_med.shift(60)).fillna(0.0)           # pressure trend, 1 h
        f["lp_std10"] = np.log(df["pressure"].rolling(10, min_periods=10).std() + 1e-3)  # spikes
        f["err"] = df["t_sup"] - df["t_set"]                             # setpoint tracking error
        f["lret_std30"] = np.log(df["t_ret"].rolling(30, min_periods=30).std() + 1e-3)   # sensor "life"
        expected_ret = self.ret_model.predict(df[["t_sup"]].to_numpy())
        f["ret_resid"] = (df["t_ret"] - expected_ret).rolling(5, min_periods=1).mean()
        return f.bfill().fillna(0.0)


class HeatingModule(BuildingModule):
    key = "heating"
    icon = "🔥"
    name = {"ru": "Отопление", "en": "Heating"}

    faults = {
        "leak": {"ru": "Утечка в трубе (давление падает)", "en": "Pipe leak (pressure falls steadily)"},
        "hammer": {"ru": "Гидроудар (скачки давления)", "en": "Water hammer (pressure spikes)"},
        "sensor_stuck": {"ru": "Датчик обратки завис", "en": "Return temperature sensor stuck"},
        "valve_stuck": {"ru": "Смесительный клапан завис", "en": "Mixing valve stuck"},
    }
    expected_cause = {"leak": "leak", "hammer": "hammer",
                      "sensor_stuck": "sensor", "valve_stuck": "valve"}

    causes = {
        "leak": Cause("critical", {
            "ru": ("Давление стабильно падает - возможна утечка в трубе", "возможна утечка в трубе"),
            "en": ("Pressure is falling steadily - possible pipe leak", "possible pipe leak")}),
        "hammer": Cause("critical", {
            "ru": ("Скачки давления - возможен гидроудар", "возможен гидроудар"),
            "en": ("Pressure spikes - possible water hammer", "possible water hammer")}),
        "valve": Cause("warning", {
            "ru": ("Температура подачи не следует за уставкой - возможна неисправность клапана / привода",
                   "возможна неисправность клапана / привода"),
            "en": ("Supply temperature does not follow the setpoint - possible valve / actuator fault",
                   "possible valve / actuator fault")}),
        "sensor": Cause("warning", {
            "ru": ("Датчик обратки показывает постоянное значение - возможен отказ датчика",
                   "возможен отказ датчика обратки"),
            "en": ("Return temperature sensor reads a constant value - possible sensor failure",
                   "possible sensor failure")}),
        "unknown": Cause("warning", {
            "ru": ("Необычное сочетание сигналов - осмотрите пункт", "необычное сочетание сигналов"),
            "en": ("Unusual combination of signals - inspect the substation",
                   "unusual combination of signals")}),
    }

    def panels(self):
        return [
            Panel({"ru": "Температуры, °C", "en": "Temperatures, °C"}, integer=True, legend=True,
                  height=1.5, series=[
                Series("t_sup", {"ru": "Температура подачи", "en": "Supply temperature"}, "blue"),
                Series("t_ret", {"ru": "Температура обратки", "en": "Return temperature"}, "orange"),
                Series("t_out", {"ru": "Температура на улице", "en": "Outdoor temperature"}, "aqua"),
                Series("t_set", {"ru": "Уставка (отопительный график)", "en": "Setpoint (heating curve)"},
                       "grey", lw=1.1, dashed=True)]),
            Panel({"ru": "Давление, бар", "en": "Pressure, bar"}, series=[
                Series("pressure", {"ru": "Давление", "en": "Pressure"}, "ink", lw=0.7, alpha=0.7)]),
        ]

    def simulate(self, env, fault: Fault | None, seed: int) -> pd.DataFrame:
        return heating_sim.simulate(seed=seed, mode="auto", fault=fault,
                                    t_out_true=env["t_out_true"].to_numpy())

    def train(self, seed: int = 0):
        """Learn normal operation from simulated runs under varied weather."""
        rng = np.random.default_rng(seed)

        def runs(k, offset):
            return [heating_sim.simulate(hours=72,
                                         mean_temp=float(rng.uniform(-10, 12)),
                                         swing=float(rng.uniform(2, 6)),
                                         drift=float(rng.uniform(-0.5, 0.5)),
                                         seed=offset + j, mode="auto") for j in range(k)]

        self.detector = GroupedDetector(HeatingFeatures(), GROUPS).fit(runs(12, 100), runs(8, 500))
        return self

    def is_effective(self, df, fault):
        # a stuck valve only matters if it really disturbs the supply temperature
        if fault.kind != "valve_stuck":
            return True
        w = df["fault_active"].to_numpy()
        return bool((df["t_sup"] - df["t_set"])[w].abs().max() >= 3.0)

    def extra_views(self):
        return [ExtraView({"ru": "Экономия: ручное и автоматическое",
                           "en": "Savings: manual vs automatic"}, render_savings)]
