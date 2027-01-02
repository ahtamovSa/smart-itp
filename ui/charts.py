"""Charts of the Smart Building app, drawn in one consistent style.

Charts are data-driven: a module only describes its panels and series
(core.base.Panel / Series), and module_figure() draws them. A new module
therefore gets a finished chart without any drawing code.

Colour roles (validated palette):
  blue / orange / aqua - data series
  grey                 - setpoints, comfort zones, injected faults
  red                  - critical alarm (a status colour, never a data series)
  amber                - warning
"""
from __future__ import annotations

import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter, MaxNLocator, NullLocator

INK = "#191919"        # primary text and neutral data lines
INK2 = "#666666"       # secondary text: ticks, legend
GRID = "#e7e7e7"       # hairline grid
AXIS = "#c2c2c2"       # baseline
SURFACE = "#ffffff"
BLUE = "#257de0"
ORANGE = "#f47230"
AQUA = "#00b894"
CRITICAL = "#dc3c3d"   # critical alarm
WARNING = "#fbb315"    # warning

COLORS = {"blue": BLUE, "orange": ORANGE, "aqua": AQUA, "grey": INK2, "ink": INK}
DASH = (0, (4, 3))

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Segoe UI", "Helvetica Neue", "Arial", "DejaVu Sans"],
    "figure.facecolor": SURFACE,
    "axes.facecolor": SURFACE,
    "savefig.facecolor": SURFACE,
})


def style_axis(ax, title: str, integer: bool = False) -> None:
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
    if title:
        ax.set_title(title, loc="left", fontsize=10.5, fontweight="bold", color=INK, pad=9)


def legend_row(fig, handles) -> None:
    if not handles:
        return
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


def module_figure(module, df, res, fault, lang, tx):
    """Chart of one module: its own panels + the anomaly-level panel."""
    panels = module.panels()
    ratios = [p.height for p in panels] + [1.0]
    fig, axes = plt.subplots(len(ratios), 1, figsize=(11, 2.46 * sum(ratios)), sharex=True,
                             gridspec_kw={"height_ratios": ratios})
    handles = []
    for ax, panel in zip(axes, panels):
        for s in panel.series:
            ax.plot(df.time_h, df[s.col], color=COLORS.get(s.color, INK), lw=s.lw,
                    alpha=s.alpha, ls=DASH if s.dashed else "-",
                    label=s.label.get(lang, s.label["en"]))
        style_axis(ax, panel.title.get(lang, panel.title["en"]), integer=panel.integer)
        if panel.legend:
            handles += ax.get_legend_handles_labels()[0]

    # the anomaly panel is the same for every module
    lvl = axes[-1]
    lvl.plot(res.time_h, res.level.clip(lower=1e-3), color=INK, lw=1.3)
    lvl.set_yscale("log")
    lvl.yaxis.set_minor_locator(NullLocator())
    lvl.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    lvl.axhline(1, color=CRITICAL, lw=1.2, ls=DASH)
    lvl.text(0.01, 1.12, tx["limit"], transform=lvl.get_yaxis_transform(),
             color=INK2, fontsize=8.5, va="bottom")
    style_axis(lvl, tx["panel_level"])
    hours = int(round(float(df.time_h.max()) + 1 / 60))
    lvl.set_xlabel(tx["time_h"], color=INK2, fontsize=9)
    lvl.set_xlim(0, hours)
    lvl.set_xticks(range(0, hours + 1, 12))
    _bands(axes, fault, res)

    if fault is not None:
        handles.append(Patch(facecolor=INK, alpha=0.10, label=tx["band_fault"]))
    if res.alarm.any():
        handles.append(Patch(facecolor=CRITICAL, alpha=0.25, label=tx["band_alarm"]))
    legend_row(fig, handles)
    fig.tight_layout(rect=(0, 0, 1, 0.955))
    return fig


def timeline_figure(results, lang, tx, hours=72):
    """Alarm center timeline: one row per module, alarms as coloured bars."""
    keys = list(results)
    fig, ax = plt.subplots(figsize=(11, 1.1 + 0.62 * len(keys)))
    handles, has_fault = [], False
    for i, key in enumerate(keys):
        r, y = results[key], len(keys) - 1 - i
        if r.fault is not None:
            has_fault = True
            ax.barh(y, r.fault.duration_h, left=r.fault.start_h, height=0.82,
                    color=INK, alpha=0.08, lw=0)
        for _, e in r.events.iterrows():
            ax.barh(y, max(e.end_h - e.start_h, 0.15), left=e.start_h, height=0.42, lw=0,
                    color=CRITICAL if e.severity == "critical" else WARNING)
    ax.set_yticks(range(len(keys)))
    ax.set_yticklabels([results[k].module.display_name(lang) for k in reversed(keys)])
    ax.set_ylim(-0.6, len(keys) - 0.4)
    ax.set_xlim(0, hours)
    ax.set_xticks(range(0, hours + 1, 12))
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.tick_params(axis="y", length=0, colors=INK, labelsize=10)
    ax.tick_params(axis="x", length=3, color=AXIS, colors=INK2, labelsize=9)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_xlabel(tx["time_h"], color=INK2, fontsize=9)
    handles = [Patch(facecolor=CRITICAL, label=tx["legend_critical"]),
               Patch(facecolor=WARNING, label=tx["legend_warning"])]
    if has_fault:
        handles.append(Patch(facecolor=INK, alpha=0.10, label=tx["band_fault"]))
    legend_row(fig, handles)
    fig.tight_layout(rect=(0, 0, 1, 0.90))
    return fig
