"""Automatic checks. Run from the project folder:  python -m unittest -v

The DummyModule proves that the core works with ANY module, not only heating.
"""
import unittest

import numpy as np
import pandas as pd

from core.base import BuildingModule, Cause, Fault, Panel, Series
from core.center import building_status, collect_events, module_status, run_module
from core.detector import GroupedDetector, alarm_events
from core.environment import make_environment
from modules import PLANNED, REGISTRY, load_modules


# ---------------------------------------------------------------- a toy module
class DummyFeatures:
    def transform(self, df):
        f = pd.DataFrame(index=df.index)
        f["level"] = df["signal"]
        return f


class DummyModule(BuildingModule):
    """Electricity-like toy: a noisy signal around 10 that jumps when faulty."""
    key = "dummy"
    icon = "⚡"
    name = {"ru": "Тест", "en": "Dummy"}
    faults = {"jump": {"ru": "Скачок", "en": "Jump"}}
    expected_cause = {"jump": "jump"}
    causes = {"jump": Cause("critical", {"ru": ("Скачок", "скачок"), "en": ("Signal jump", "jump")})}

    def panels(self):
        return [Panel({"en": "Signal"}, [Series("signal", {"en": "Signal"})])]

    def simulate(self, env, fault, seed):
        rng = np.random.default_rng(seed)
        n = len(env)
        signal = 10 + rng.normal(0, 0.3, n)
        active = np.zeros(n, dtype=bool)
        if fault is not None:
            active = ((env.time_h >= fault.start_h)
                      & (env.time_h < fault.start_h + fault.duration_h)).to_numpy()
            signal[active] += 3 * fault.severity
        return pd.DataFrame({"time_h": env.time_h, "signal": signal, "fault_active": active})

    def train(self, seed=0):
        env = make_environment(24)
        runs = [self.simulate(env, None, s) for s in range(10)]
        self.detector = GroupedDetector(DummyFeatures(), {"jump": ["level"]}, warmup_min=10).fit(runs[:6], runs[6:])
        return self


class CoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dummy = DummyModule().train()
        cls.env = make_environment(24, 4, 4.0, 0.0, 1)

    def test_environment_is_shared_and_repeatable(self):
        a, b = make_environment(24, 4, 4.0, 0.3, 5), make_environment(24, 4, 4.0, 0.3, 5)
        self.assertTrue(a.equals(b))
        self.assertEqual(len(a), 24 * 60)

    def test_any_module_no_false_alarm_in_normal_run(self):
        r = run_module(self.dummy, self.env, None, 50)
        self.assertEqual(len(r.events), 0)
        self.assertEqual(module_status(r), "ok")

    def test_any_module_detects_fault_and_names_cause(self):
        r = run_module(self.dummy, self.env, Fault("jump", 8, 6, 1.0), 51)
        self.assertGreater(len(r.events), 0)
        self.assertEqual(r.events["cause"].iloc[0], "jump")
        self.assertEqual(module_status(r), "alarm")
        self.assertEqual(self.dummy.cause_text("jump", "ru"), "Скачок")

    def test_alarm_center_collects_several_modules(self):
        results = {"dummy": run_module(self.dummy, self.env, Fault("jump", 8, 6, 1.0), 52)}
        results["dummy2"] = run_module(self.dummy, self.env, None, 53)
        self.assertEqual(building_status(results), "alarm")
        events = collect_events(results)
        self.assertTrue((events["module"] == "dummy").all())

    def test_alarm_events_groups_consecutive_minutes(self):
        res = pd.DataFrame({"time_h": np.arange(10) / 60, "alarm": [0, 1, 1, 1, 0, 0, 1, 1, 0, 0],
                            "cause": ["", "a", "a", "b", "", "", "a", "a", "", ""]}).astype({"alarm": bool})
        ev = alarm_events(res)
        self.assertEqual(ev["duration_min"].tolist(), [3, 2])
        self.assertEqual(ev["cause"].tolist(), ["a", "a"])


class HeatingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = [m for m in load_modules() if m.key == "heating"][0]
        cls.env = make_environment(72, 4, 4.0, 0.3, 7)

    def test_registry_and_planned_modules(self):
        self.assertIn("heating", [c.key for c in REGISTRY])
        self.assertGreaterEqual(len(PLANNED), 4)

    def test_no_false_alarm_in_normal_run(self):
        self.assertEqual(len(run_module(self.module, self.env, None, 7).events), 0)

    def test_every_fault_is_detected_with_the_right_cause(self):
        for kind, cause in self.module.expected_cause.items():
            r = run_module(self.module, self.env, Fault(kind, 30, 8, 1.0), 7)
            self.assertGreater(len(r.events), 0, kind)
            self.assertEqual(r.events["cause"].iloc[0], cause, kind)

    def test_texts_exist_in_both_languages(self):
        for code in self.module.causes:
            for lang in ("ru", "en"):
                self.assertTrue(self.module.cause_text(code, lang))
        for kind in self.module.faults:
            for lang in ("ru", "en"):
                self.assertTrue(self.module.fault_label(kind, lang))


class WaterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = [m for m in load_modules() if m.key == "water"][0]
        cls.env = make_environment(72, 4, 4.0, 0.3, 7)

    def test_registered_and_not_planned(self):
        self.assertIn("water", [c.key for c in REGISTRY])
        self.assertNotIn("water", [p[0] for p in PLANNED])

    def test_no_false_alarm_in_normal_run(self):
        self.assertEqual(len(run_module(self.module, self.env, None, 7).events), 0)

    def test_every_fault_is_detected_with_the_right_cause(self):
        for kind, cause in self.module.expected_cause.items():
            r = run_module(self.module, self.env, Fault(kind, 30, 8, 1.0), 7)
            self.assertGreater(len(r.events), 0, kind)
            self.assertEqual(r.events["cause"].iloc[0], cause, kind)

    def test_demand_follows_the_daily_profile(self):
        df = self.module.simulate(self.env, None, 7)
        night = df[(df.hour >= 2) & (df.hour < 4)].flow.mean()
        morning = df[(df.hour >= 7) & (df.hour < 8)].flow.mean()
        self.assertGreater(morning, 5 * night)

    def test_texts_exist_in_both_languages(self):
        for code in self.module.causes:
            for lang in ("ru", "en"):
                self.assertTrue(self.module.cause_text(code, lang))
        for kind in self.module.faults:
            for lang in ("ru", "en"):
                self.assertTrue(self.module.fault_label(kind, lang))


if __name__ == "__main__":
    unittest.main()
