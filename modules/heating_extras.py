"""Extra view of the heating module: manual vs automatic control (energy savings)."""
from __future__ import annotations

import matplotlib.pyplot as plt

from matplotlib.patches import Patch

from modules import heating_sim
from ui.charts import BLUE, INK, INK2, ORANGE, legend_row, style_axis
from ui.theme import kpi, kpi_row

T_IN_SET = heating_sim.T_IN_SET


def savings_figure(d_man, d_auto, tx):
    fig, (a0, a1) = plt.subplots(2, 1, figsize=(11, 6.4), sharex=True)

    a0.axhspan(T_IN_SET - 1.5, T_IN_SET + 1.5, color=INK, alpha=0.06, lw=0)
    a0.plot(d_man.time_h, d_man.t_in, color=ORANGE, lw=1.9, label=tx["manual"])
    a0.plot(d_auto.time_h, d_auto.t_in, color=BLUE, lw=1.9, label=tx["auto"])
    a1.plot(d_man.time_h, d_man.t_sup, color=ORANGE, lw=1.9, label=tx["manual"])
    a1.plot(d_auto.time_h, d_auto.t_sup, color=BLUE, lw=1.9, label=tx["auto"])

    style_axis(a0, tx["panel_indoor"], integer=True)
    style_axis(a1, tx["panel_supply"], integer=True)
    a1.set_xlabel(tx["time_h"], color=INK2, fontsize=9)
    a1.set_xlim(0, 72)
    a1.set_xticks(range(0, 73, 12))

    handles, _ = a0.get_legend_handles_labels()
    handles.append(Patch(facecolor=INK, alpha=0.10, label=tx["comfort_band"]))
    legend_row(fig, handles)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    return fig


def render_savings(st, ctx, tx, lang):
    """ctx: {"env": shared environment, "seed": int}."""
    env, seed = ctx["env"], ctx["seed"]
    t_out = env["t_out_true"].to_numpy()

    st.write(tx["savings_intro"])
    m1, m2 = st.columns(2)
    period = m1.slider(tx["period"], 12, 72, 48, 12)
    margin = m2.slider(tx["margin"], 0.0, 6.0, 3.0, 0.5)
    d_auto = heating_sim.simulate(seed=seed, mode="auto", t_out_true=t_out)
    d_man = heating_sim.simulate(seed=seed, mode="manual", t_out_true=t_out,
                                 manual_period_h=float(period), manual_margin=float(margin))
    s_a, s_m = heating_sim.summarize(d_auto), heating_sim.summarize(d_man)
    saving = (s_m["energy_kwh"] - s_a["energy_kwh"]) / s_m["energy_kwh"] * 100
    st.markdown(kpi_row([
        kpi(tx["heat_manual"], f"{s_m['energy_kwh']:.0f} {tx['kwh']}"),
        kpi(tx["heat_auto"], f"{s_a['energy_kwh']:.0f} {tx['kwh']}"),
        kpi(tx["difference"], f"{saving:+.1f} %"),
        kpi(tx["overheat"], f"{s_m['overheat_h']:.0f}"),
    ]), unsafe_allow_html=True)
    with st.container(border=True):
        fig = savings_figure(d_man, d_auto, tx)
        st.pyplot(fig)
        plt.close(fig)
    st.caption(tx["savings_note"])
