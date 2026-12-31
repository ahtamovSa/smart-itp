"""Charts of the Smart ITP Monitor, drawn in one consistent style.

Colour roles (validated palette, see the data-viz notes in the README):
  blue   - supply temperature / automatic mode
  orange - return temperature / manual mode
  aqua   - outdoor temperature
  grey   - setpoint, comfort zone, injected fault
  red    - AI alarm only (a status colour, never used for a data series)
"""
from __future__ import annotations

import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter, MaxNLocator, NullLocator

from simulation import T_IN_SET

INK = "#191919"        # primary text and neutral data lines
INK2 = "#666666"       # secondary text: ticks, legend
GRID = "#e7e7e7"       # hairline grid
AXIS = "#c2c2c2"       # baseline
SURFACE = "#ffffff"
BLUE = "#257de0"
ORANGE = "#f47230"
AQUA = "#00b894"
CRITICAL = "#dc3c3d"   # alarm status colour

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Segoe UI", "Helvetica Neue", "Arial", "DejaVu Sans"],
    "figure.facecolor": SURFACE,
    "axes.facecolor": SURFACE,
    "savefig.facecolor": SURFACE,
})

DASH = (0, (4, 3))


def _style(ax, title: str, integer: bool = False) -> None:
    """Quiet axes: only a baseline and a horizontal hairline grid."""
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.tick_params(axis="y", length=0, colors=INK2, labelsize=9)
    ax.tick_params(axis="x", length=3, color=AXIS, colors=INK2, labelsize=9)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    if integer:
        ax.yaxis.set_major_locator(MaxNLocator(nbins=6, integer=True))
    ax.set_title(title, loc="left", fontsize=10.5, fontweight="bold", color=INK, pad=9)


def _legend(fig, handles) -> None:
    fig.legend(handles=handles, labels=[h.get_label() for h in handles],
               loc="upper left", bbox_to_anchor=(0.0, 1.0), ncol=len(handles),
               frameon=False, fontsize=9, labelcolor=INK2,
               handlelength=1.8, columnspacing=1.6)


def _bands(axes, fault, res) -> None:
    """Grey = injected fault (ground truth), red = AI alarm."""
    for ax in axes:
        lo, hi = ax.get_ylim()
        if fault is not None:
            ax.axvspan(fault.start_h, fault.start_h + fault.duration_h,
                       color=INK, alpha=0.06, lw=0)
        ax.fill_between(res.time_h, lo, hi, where=res.alarm, color=CRITICAL,
                        alpha=0.13, lw=0)
        ax.set_ylim(lo, hi)


def monitor_figure(df, res, fault, tx):
    fig, (a0, a1, a2) = plt.subplots(3, 1, figsize=(11, 8.6), sharex=True,
                                     gridspec_kw={"height_ratios": [1.5, 1, 1]})

    a0.plot(df.time_h, df.t_sup, color=BLUE, lw=1.8, label=tx["supply"])
    a0.plot(df.time_h, df.t_ret, color=ORANGE, lw=1.8, label=tx["return"])
    a0.plot(df.time_h, df.t_out, color=AQUA, lw=1.8, label=tx["outdoor"])
    a0.plot(df.time_h, df.t_set, color=INK2, lw=1.1, ls=DASH, label=tx["setpoint"])
    a1.plot(df.time_h, df.pressure, color=INK, lw=0.7, alpha=0.7)
    a2.plot(res.time_h, res.level.clip(lower=1e-3), color=INK, lw=1.3)
    a2.set_yscale("log")
    a2.yaxis.set_minor_locator(NullLocator())
    a2.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    a2.axhline(1, color=CRITICAL, lw=1.2, ls=DASH)
    a2.text(0.01, 1.12, tx["limit"], transform=a2.get_yaxis_transform(),
            color=INK2, fontsize=8.5, va="bottom")

    _style(a0, tx["panel_temp"], integer=True)
    _style(a1, tx["panel_pressure"])
    _style(a2, tx["panel_level"])
    a2.set_xlabel(tx["time_h"], color=INK2, fontsize=9)
    a2.set_xlim(0, 72)
    a2.set_xticks(range(0, 73, 12))
    _bands((a0, a1, a2), fault, res)

    handles, _ = a0.get_legend_handles_labels()
    if fault is not None:
        handles.append(Patch(facecolor=INK, alpha=0.10, label=tx["band_fault"]))
    if res.alarm.any():
        handles.append(Patch(facecolor=CRITICAL, alpha=0.25, label=tx["band_alarm"]))
    _legend(fig, handles)
    fig.tight_layout(rect=(0, 0, 1, 0.955))
    return fig


def savings_figure(d_man, d_auto, tx):
    fig, (a0, a1) = plt.subplots(2, 1, figsize=(11, 6.4), sharex=True)

    a0.axhspan(T_IN_SET - 1.5, T_IN_SET + 1.5, color=INK, alpha=0.06, lw=0)
    a0.plot(d_man.time_h, d_man.t_in, color=ORANGE, lw=1.9, label=tx["manual"])
    a0.plot(d_auto.time_h, d_auto.t_in, color=BLUE, lw=1.9, label=tx["auto"])
    a1.plot(d_man.time_h, d_man.t_sup, color=ORANGE, lw=1.9, label=tx["manual"])
    a1.plot(d_auto.time_h, d_auto.t_sup, color=BLUE, lw=1.9, label=tx["auto"])

    _style(a0, tx["panel_indoor"], integer=True)
    _style(a1, tx["panel_supply"], integer=True)
    a1.set_xlabel(tx["time_h"], color=INK2, fontsize=9)
    a1.set_xlim(0, 72)
    a1.set_xticks(range(0, 73, 12))

    handles, _ = a0.get_legend_handles_labels()
    handles.append(Patch(facecolor=INK, alpha=0.10, label=tx["comfort_band"]))
    _legend(fig, handles)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    return fig
