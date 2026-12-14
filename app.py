"""Smart ITP Monitor - web app to test the AI supervisor of a heating substation.

Run:  python -m streamlit run app.py
"""
import matplotlib.pyplot as plt
import streamlit as st

from anomaly import alarm_events, train_default_detector
from i18n import FAULT_LABELS, LANGS, TEXT, cause_text
from simulation import T_IN_SET, Fault, simulate, summarize

# language selector must come first: it decides every other text
if "lang" not in st.session_state:
    st.session_state["lang"] = "ru"
lang = st.session_state["lang"]
tx = TEXT[lang]

st.set_page_config(page_title=tx["page_title"], page_icon="🔥", layout="wide")


@st.cache_resource(show_spinner=False)
def get_detector():
    return train_default_detector()


def clock(h: float) -> str:
    """Hours from start -> 'День 2, 14:35'."""
    return f"{tx['day']} {int(h // 24) + 1}, {int(h % 24):02d}:{int((h % 1) * 60):02d}"


with st.spinner(tx["training"]):
    detector = get_detector()

# ------------------------------------------------------------------ sidebar
st.sidebar.radio(tx["language"], list(LANGS), format_func=LANGS.get, key="lang", horizontal=True)

st.sidebar.header(tx["scenario"])
mean_temp = st.sidebar.slider(tx["mean_temp"], -10, 12, 4, help=tx["mean_temp_help"])
drift = st.sidebar.slider(tx["drift"], -1.0, 1.0, 0.3, 0.1)
seed = st.sidebar.number_input(tx["seed"], 0, 999, 7)

st.sidebar.header(tx["inject"])
fault_kind = st.sidebar.selectbox(tx["fault_type"], list(FAULT_LABELS[lang]),
                                  format_func=FAULT_LABELS[lang].get)
start_h = st.sidebar.slider(tx["fault_start"], 6, 60, 30)
duration_h = st.sidebar.slider(tx["fault_duration"], 2, 12, 8)
severity = st.sidebar.slider(tx["severity"], 0.5, 2.0, 1.0, 0.1)

fault = Fault(fault_kind, start_h, duration_h, severity) if fault_kind != "none" else None
df = simulate(hours=72, mean_temp=mean_temp, swing=4.0, drift=drift, seed=int(seed),
              mode="auto", fault=fault)
res = detector.analyze(df)
events = alarm_events(res)

# ------------------------------------------------------------------ header
st.title(tx["title"])
st.caption(tx["caption"])

tab_monitor, tab_savings, tab_about = st.tabs([tx["tab_monitor"], tx["tab_savings"], tx["tab_about"]])

# ------------------------------------------------------------------ tab 1
with tab_monitor:
    first_alarm = events["start_h"].iloc[0] if len(events) else None
    c1, c2, c3, c4 = st.columns(4)
    if first_alarm is None:
        c1.metric(tx["status"], tx["normal"])
        c2.metric(tx["first_alarm"], "-")
        c3.metric(tx["delay"], "-")
        c4.metric(tx["cause"], "-")
        if fault is not None:
            st.warning(tx["not_detected"])
    else:
        c1.metric(tx["status"], tx["alarm"])
        c2.metric(tx["first_alarm"], clock(first_alarm))
        if fault is not None:
            c3.metric(tx["delay"], f"{(first_alarm - fault.start_h) * 60:.0f} {tx['minutes']}")
        else:
            c3.metric(tx["delay"], tx["false_alarm"])
        c4.metric(tx["cause"], cause_text(events["likely_cause"].iloc[0], lang, short=True))

    fig, ax = plt.subplots(3, 1, figsize=(11, 8), sharex=True)
    ax[0].plot(df.time_h, df.t_sup, label=tx["supply"])
    ax[0].plot(df.time_h, df.t_ret, label=tx["return"])
    ax[0].plot(df.time_h, df.t_set, "--", color="black", lw=1, label=tx["setpoint"])
    ax[0].plot(df.time_h, df.t_out, color="tab:green", lw=1, label=tx["outdoor"])
    lo0, hi0 = ax[0].get_ylim()
    ax[0].set_ylim(lo0, hi0 + 0.3 * (hi0 - lo0))      # free space for the legend
    ax[0].set_ylabel(tx["temperature"]); ax[0].legend(loc="upper right", ncol=2, fontsize=8)
    ax[1].plot(df.time_h, df.pressure, color="tab:purple")
    ax[1].set_ylabel(tx["pressure"])
    ax[2].semilogy(res.time_h, res.level.clip(lower=1e-3), color="tab:orange")
    ax[2].axhline(1, color="red", ls="--", lw=1)
    ax[2].set_ylabel(tx["level"]); ax[2].set_xlabel(tx["time_h"])
    for a in ax:
        lo, hi = a.get_ylim()
        if fault is not None:
            a.axvspan(fault.start_h, fault.start_h + fault.duration_h, color="grey", alpha=0.15)
        a.fill_between(res.time_h, lo, hi, where=res.alarm, color="red", alpha=0.20)
        a.set_ylim(lo, hi)
    ax[0].set_title(tx["plot_title"], fontsize=10)
    fig.tight_layout()
    st.pyplot(fig)
    plt.close(fig)

    st.subheader(tx["alarm_log"])
    if len(events):
        log = events.copy()
        table = {
            tx["col_start"]: log["start_h"].map(clock),
            tx["col_end"]: log["end_h"].map(clock),
            tx["col_duration"]: log["duration_min"],
            tx["col_cause"]: log["likely_cause"].map(lambda c: cause_text(c, lang)),
        }
        st.dataframe(table, hide_index=True)
    else:
        st.write(tx["no_alarms"])

# ------------------------------------------------------------------ tab 2
with tab_savings:
    st.write(tx["savings_intro"])
    m1, m2 = st.columns(2)
    period = m1.slider(tx["period"], 12, 72, 48, 12)
    margin = m2.slider(tx["margin"], 0.0, 6.0, 3.0, 0.5)
    d_auto = simulate(hours=72, mean_temp=mean_temp, swing=4.0, drift=drift, seed=int(seed), mode="auto")
    d_man = simulate(hours=72, mean_temp=mean_temp, swing=4.0, drift=drift, seed=int(seed), mode="manual",
                     manual_period_h=float(period), manual_margin=float(margin))
    s_a, s_m = summarize(d_auto), summarize(d_man)
    saving = (s_m["energy_kwh"] - s_a["energy_kwh"]) / s_m["energy_kwh"] * 100
    k1, k2, k3, k4 = st.columns(4)
    k1.metric(tx["heat_manual"], f"{s_m['energy_kwh']:.0f} {tx['kwh']}")
    k2.metric(tx["heat_auto"], f"{s_a['energy_kwh']:.0f} {tx['kwh']}")
    k3.metric(tx["difference"], f"{saving:+.1f} %")
    k4.metric(tx["overheat"], f"{s_m['overheat_h']:.0f}")
    fig2, ax2 = plt.subplots(2, 1, figsize=(11, 6), sharex=True)
    ax2[0].plot(d_man.time_h, d_man.t_in, label=tx["manual"], color="tab:red")
    ax2[0].plot(d_auto.time_h, d_auto.t_in, label=tx["auto"], color="tab:blue")
    ax2[0].axhline(T_IN_SET, color="black", ls="--", lw=1)
    ax2[0].set_ylabel(tx["indoor"]); ax2[0].legend()
    ax2[1].plot(d_man.time_h, d_man.t_sup, label=tx["manual"], color="tab:red")
    ax2[1].plot(d_auto.time_h, d_auto.t_sup, label=tx["auto"], color="tab:blue")
    ax2[1].set_ylabel(tx["supply_t"]); ax2[1].set_xlabel(tx["time_h"]); ax2[1].legend()
    fig2.tight_layout()
    st.pyplot(fig2)
    plt.close(fig2)
    st.caption(tx["savings_note"])

# ------------------------------------------------------------------ tab 3
with tab_about:
    st.markdown(tx["about"])
