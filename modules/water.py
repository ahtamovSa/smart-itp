"""Water supply module: booster pump station.

  * water_sim.py   - physics (daily demand, pump, pressure)
  * WaterFeatures  - features that compare the signals with what is normal
                     for this time of day
  * GROUPS         - which features watch which failure mode
  * WaterModule    - connects everything to the common module interface
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

from core.base import BuildingModule, Cause, ExtraView, Fault, Panel, Series
from core.detector import GroupedDetector
from modules import water_sim
from modules.water_extras import render_balance

GROUPS = {
    "leak": ["flow_z"],
    "burst": ["p_z"],
    "pump": ["pump_resid"],
    "hunting": ["lp_std10"],
}

WARMUP_MIN = 60
N_BINS = 48            # 30-minute bins of the day
FLOW_CLIP = 12.0


def _bins(hour):
    return (np.asarray(hour) * 2).astype(int) % N_BINS


def _smooth(df):
    flow = df["flow"].rolling(15, min_periods=1).mean()
    press = df["pressure"].rolling(5, min_periods=1).median()
    return flow, press


class WaterFeatures:
    """Compares flow and pressure with the normal value for the time of day."""

    def fit(self, runs):
        rows = []
        for d in runs:
            flow, press = _smooth(d)
            rows.append(pd.DataFrame({"bin": _bins(d["hour"]), "flow": flow, "press": press}).iloc[WARMUP_MIN:])
        t = pd.concat(rows)
        g = t.groupby("bin")
        self.f_mean, self.f_std = g["flow"].mean(), g["flow"].std().clip(lower=0.05)
        self.p_mean, self.p_std = g["press"].mean(), g["press"].std().clip(lower=0.02)
        tr = pd.concat([d.iloc[WARMUP_MIN:] for d in runs])
        self.kw_model = LinearRegression().fit(tr[["flow"]].to_numpy(), tr["pump_kw"].to_numpy())

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        b = _bins(df["hour"])
        flow, press = _smooth(df)
        f = pd.DataFrame(index=df.index)
        f["flow_z"] = ((flow.to_numpy() - self.f_mean.reindex(b).to_numpy())
                       / self.f_std.reindex(b).to_numpy()).clip(-FLOW_CLIP, FLOW_CLIP)
        f["p_z"] = (press.to_numpy() - self.p_mean.reindex(b).to_numpy()) / self.p_std.reindex(b).to_numpy()
        expected = self.kw_model.predict(df[["flow"]].to_numpy())
        f["pump_resid"] = (df["pump_kw"] - expected).rolling(30, min_periods=1).mean()
        # spread of minute-to-minute changes: ignores slow demand trends, sees oscillation
        f["lp_std10"] = np.log(df["pressure"].diff().rolling(10, min_periods=10).std() + 1e-3)
        return f.bfill().fillna(0.0)


class WaterModule(BuildingModule):
    key = "water"
    icon = "💧"
    name = {"ru": "Подача воды", "en": "Water supply"}

    faults = {
        "leak": {"ru": "Утечка в сети (лишний расход)", "en": "Network leak (extra flow)"},
        "burst": {"ru": "Прорыв трубы (давление падает)", "en": "Pipe burst (pressure drops)"},
        "pump_wear": {"ru": "Износ насоса (растёт потребление)", "en": "Pump wear (power draw grows)"},
        "hunting": {"ru": "Неустойчивое регулирование давления", "en": "Unstable pressure control"},
    }
    expected_cause = {"leak": "leak", "burst": "burst", "pump_wear": "pump", "hunting": "hunting"}

    causes = {
        "leak": Cause("warning", {
            "ru": ("Расход выше ожидаемого для этого времени суток - возможна утечка в сети",
                   "возможна утечка в сети"),
            "en": ("Flow is above what is expected for this time of day - possible network leak",
                   "possible network leak")}),
        "burst": Cause("critical", {
            "ru": ("Давление резко упало - возможен прорыв трубы", "возможен прорыв трубы"),
            "en": ("Pressure dropped sharply - possible pipe burst", "possible pipe burst")}),
        "pump": Cause("warning", {
            "ru": ("Насос потребляет больше энергии на тот же расход - возможен износ насоса",
                   "возможен износ насоса"),
            "en": ("The pump uses more energy for the same flow - possible pump wear",
                   "possible pump wear")}),
        "hunting": Cause("warning", {
            "ru": ("Давление колеблется - возможна неустойчивая работа регулятора насоса",
                   "неустойчивая работа регулятора"),
            "en": ("Pressure oscillates - possible unstable pump controller",
                   "unstable pump controller")}),
        "unknown": Cause("warning", {
            "ru": ("Необычное сочетание сигналов - осмотрите насосную станцию",
                   "необычное сочетание сигналов"),
            "en": ("Unusual combination of signals - inspect the pump station",
                   "unusual combination of signals")}),
    }

    def panels(self):
        return [
            Panel({"ru": "Расход воды, м³/ч", "en": "Water flow, m³/h"}, series=[
                Series("flow", {"ru": "Расход", "en": "Flow"}, "blue", lw=1.0)]),
            Panel({"ru": "Давление, бар", "en": "Pressure, bar"}, series=[
                Series("pressure", {"ru": "Давление", "en": "Pressure"}, "ink", lw=0.7, alpha=0.7)]),
            Panel({"ru": "Мощность насоса, кВт", "en": "Pump power, kW"}, series=[
                Series("pump_kw", {"ru": "Мощность насоса", "en": "Pump power"}, "orange", lw=1.0)]),
        ]

    def simulate(self, env, fault: Fault | None, seed: int) -> pd.DataFrame:
        return water_sim.simulate(env, fault, seed)

    def train(self, seed: int = 0):
        from core.environment import make_environment
        rng = np.random.default_rng(seed + 1)

        def runs(k, offset):
            out = []
            for j in range(k):
                env = make_environment(72, float(rng.uniform(-10, 12)), 4.0, 0.0, offset + j)
                out.append(water_sim.simulate(env, None, offset + j))
            return out

        self.detector = GroupedDetector(WaterFeatures(), GROUPS).fit(runs(12, 100), runs(8, 500))
        return self

    def extra_views(self):
        return [ExtraView({"ru": "Баланс воды", "en": "Water balance"}, render_balance)]
