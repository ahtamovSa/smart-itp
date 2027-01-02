"""Building blocks shared by every module of the Smart Building system.

A *module* is one subsystem of the building (heating, water, electricity...).
Every module has the same interface, so the rest of the system - the alarm
center, the charts, the web app, the evaluation script - works with any module
without knowing what is inside.

To add a new module: subclass BuildingModule, fill in the class attributes and
implement simulate() and train(). See modules/heating.py for an example.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import pandas as pd

LANGS = ("ru", "en")


@dataclass
class Fault:
    """A fault injected into a module for testing."""
    kind: str                 # key of BuildingModule.faults
    start_h: float            # when the fault starts, hours from t=0
    duration_h: float = 8.0
    severity: float = 1.0     # 0.5 = mild, 1 = default, 2 = severe


@dataclass
class Cause:
    """A possible cause of an alarm, as it is explained to the operator."""
    severity: str                         # "critical" or "warning"
    text: dict                            # {lang: (full text, short text)}


@dataclass
class Series:
    """One line on a chart."""
    col: str                              # column of the module's DataFrame
    label: dict                           # {lang: legend text}
    color: str = "ink"                    # blue / orange / aqua / grey / ink
    lw: float = 1.8
    dashed: bool = False
    alpha: float = 1.0


@dataclass
class Panel:
    """One chart panel of a module: a title and one or more series."""
    title: dict                           # {lang: panel title}
    series: list = field(default_factory=list)
    integer: bool = False                 # integer ticks on the y axis
    legend: bool = False                  # show these series in the legend
    height: float = 1.0


@dataclass
class ExtraView:
    """Optional extra tab of a module (e.g. the savings comparison of heating)."""
    label: dict                           # {lang: tab title}
    render: Callable                      # render(st, ctx, tx, lang)


class BuildingModule:
    """Base class of a Building module. Subclasses override what they need."""

    key: str = ""                         # short id, e.g. "heating"
    icon: str = ""                        # emoji for tabs and cards
    name: dict = {}                       # {lang: module name}
    faults: dict = {}                     # {fault kind: {lang: label}}
    causes: dict = {}                     # {cause code: Cause}
    expected_cause: dict = {}             # {fault kind: cause code} (for evaluation)

    # ---- must be implemented -------------------------------------------
    def panels(self) -> list:
        """Chart description (list of Panel). The alarm panel is added automatically."""
        raise NotImplementedError

    def simulate(self, env: pd.DataFrame, fault: Fault | None, seed: int) -> pd.DataFrame:
        """Return a DataFrame with `time_h`, the module's signals and `fault_active`."""
        raise NotImplementedError

    def train(self, seed: int = 0) -> "BuildingModule":
        """Learn normal behaviour (sets self.detector) and return self."""
        raise NotImplementedError

    # ---- ready to use ---------------------------------------------------
    def analyze(self, df: pd.DataFrame) -> pd.DataFrame:
        """Anomaly level, alarm flag and cause code for every time step."""
        return self.detector.analyze(df)

    def is_effective(self, df: pd.DataFrame, fault: Fault) -> bool:
        """Whether an injected fault really disturbs the process (used by evaluation)."""
        return True

    def extra_views(self) -> list:
        return []

    def cause_text(self, code: str, lang: str, short: bool = False) -> str:
        cause = self.causes.get(code) or self.causes.get("unknown")
        if cause is None:
            return code or "-"
        full, brief = cause.text.get(lang, cause.text["en"])
        return brief if short else full

    def cause_severity(self, code: str) -> str:
        cause = self.causes.get(code) or self.causes.get("unknown")
        return cause.severity if cause else "warning"

    def fault_label(self, kind: str, lang: str) -> str:
        return self.faults[kind].get(lang, self.faults[kind]["en"])

    def display_name(self, lang: str) -> str:
        return self.name.get(lang, self.name["en"])
