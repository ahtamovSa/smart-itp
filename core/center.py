"""Alarm center: collects the alarms of all modules in one place.

It also answers "emergency situations": the center does not control anything,
it shows the operator which modules have deviations and how serious they are.
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from core.base import BuildingModule, Fault
from core.detector import alarm_events

SEVERITY_ORDER = {"critical": 2, "warning": 1}


@dataclass
class ModuleResult:
    module: BuildingModule
    df: pd.DataFrame            # simulated signals
    res: pd.DataFrame           # detector output
    events: pd.DataFrame        # alarm events (with a `severity` column)
    fault: Fault | None         # injected fault, if any


def run_module(module: BuildingModule, env: pd.DataFrame, fault: Fault | None, seed: int) -> ModuleResult:
    """Simulate one module in the shared environment and analyse it."""
    df = module.simulate(env, fault, seed)
    res = module.analyze(df)
    events = alarm_events(res)
    events["severity"] = events["cause"].map(module.cause_severity)
    return ModuleResult(module, df, res, events, fault)


def module_status(result: ModuleResult) -> str:
    """'ok', 'warn' (only warnings) or 'alarm' (at least one critical alarm)."""
    if len(result.events) == 0:
        return "ok"
    worst = max(SEVERITY_ORDER[s] for s in result.events["severity"])
    return "alarm" if worst == SEVERITY_ORDER["critical"] else "warn"


def building_status(results: dict) -> str:
    states = [module_status(r) for r in results.values()]
    if "alarm" in states:
        return "alarm"
    return "warn" if "warn" in states else "ok"


def collect_events(results: dict) -> pd.DataFrame:
    """All alarm events of all modules, in time order."""
    rows = []
    for key, r in results.items():
        if len(r.events):
            e = r.events.copy()
            e.insert(0, "module", key)
            rows.append(e)
    if not rows:
        return pd.DataFrame(columns=["module", "start_h", "end_h", "duration_min", "cause", "severity"])
    return pd.concat(rows, ignore_index=True).sort_values("start_h", ignore_index=True)
