"""Smart ITP Monitor - web app to test the AI supervisor of a heating substation.

Run:  streamlit run app.py
"""
import matplotlib.pyplot as plt
import numpy as np
import streamlit as st

from anomaly import alarm_events, train_default_detector
from simulation import FAULT_KINDS, T_IN_SET, Fault, simulate, summarize

st.set_page_config(page_title="Smart ITP Monitor", page_icon="🔥", layout="wide")


@st.cache_resource(show_spinner="Training the AI supervisor on normal operation data...")
def get_detector():
    return train_default_detector()


def clock(h: float) -> str:
    """Hours from start -> 'Day 2, 14:35'."""
    return f"Day {int(h // 24) + 1}, {int(h % 24):02d}:{int((h % 1) * 60):02d}"


detector = get_detector()

# ------------------------------------------------------------------ sidebar
st.sidebar.header("Scenario")
mean_temp = st.sidebar.slider("Average outdoor temperature, °C", -10, 12, 4,
                              help="Spring / autumn: the season where manual control overheats buildings.")
drift = st.sidebar.slider("Weather trend, °C per day", -1.0, 1.0, 0.3, 0.1)
seed = st.sidebar.number_input("Weather seed", 0, 999, 7)

st.sidebar.header("Inject a fault")
fault_options = {"None - normal operation": None, **{v: k for k, v in FAULT_KINDS.items()}}
fault_label = st.sidebar.selectbox("Fault type", list(fault_options))
fault_kind = fault_options[fault_label]
start_h = st.sidebar.slider("Fault starts at hour", 6, 60, 30)
duration_h = st.sidebar.slider("Fault duration, hours", 2, 12, 8)
severity = st.sidebar.slider("Severity", 0.5, 2.0, 1.0, 0.1)

fault = Fault(fault_kind, start_h, duration_h, severity) if fault_kind else None
df = simulate(hours=72, mean_temp=mean_temp, swing=4.0, drift=drift, seed=int(seed),
              mode="auto", fault=fault)
res = detector.analyze(df)
events = alarm_events(res)

# ------------------------------------------------------------------ header
st.title("🔥 Smart ITP Monitor")
st.caption("AI supervisor for an individual heating substation. The AI only watches and explains - "
           "the PLC and PID controllers keep running the equipment.")

tab_monitor, tab_savings, tab_about = st.tabs(["AI monitor", "Savings: manual vs automatic", "How it works"])

# ------------------------------------------------------------------ tab 1
with tab_monitor:
    first_alarm = events["start_h"].iloc[0] if len(events) else None
    c1, c2, c3, c4 = st.columns(4)
    if first_alarm is None:
        c1.metric("Status", "✅ Normal")
        c2.metric("First alarm", "-")
        c3.metric("Detection delay", "-")
        c4.metric("Likely cause", "-")
        if fault is not None:
            st.warning("A fault was injected, but it did not disturb the process enough to be detected. "
                       "Try a larger severity or a different start hour.")
    else:
        c1.metric("Status", "🚨 ALARM")
        c2.metric("First alarm", clock(first_alarm))
        if fault is not None:
            c3.metric("Detection delay", f"{(first_alarm - fault.start_h) * 60:.0f} min")
        else:
            c3.metric("Detection delay", "false alarm")
        c4.metric("Likely cause", events["likely_cause"].iloc[0].split(" - ")[-1])

    fig, ax = plt.subplots(3, 1, figsize=(11, 8), sharex=True)
    ax[0].plot(df.time_h, df.t_sup, label="Supply temperature")
    ax[0].plot(df.time_h, df.t_ret, label="Return temperature")
    ax[0].plot(df.time_h, df.t_set, "--", color="black", lw=1, label="Setpoint (heating curve)")
    ax[0].plot(df.time_h, df.t_out, color="tab:green", lw=1, label="Outdoor temperature")
    ax[0].set_ylabel("Temperature, °C"); ax[0].legend(loc="upper right", ncol=2, fontsize=8)
    ax[1].plot(df.time_h, df.pressure, color="tab:purple")
    ax[1].set_ylabel("Pressure, bar")
    ax[2].semilogy(res.time_h, res.level.clip(lower=1e-3), color="tab:orange")
    ax[2].axhline(1, color="red", ls="--", lw=1)
    ax[2].set_ylabel("Anomaly level\n(1 = alarm limit)"); ax[2].set_xlabel("Time, hours")
    for a in ax:
        lo, hi = a.get_ylim()
        if fault is not None:
            a.axvspan(fault.start_h, fault.start_h + fault.duration_h, color="grey", alpha=0.15)
        a.fill_between(res.time_h, lo, hi, where=res.alarm, color="red", alpha=0.20)
        a.set_ylim(lo, hi)
    ax[0].set_title("Grey = injected fault (ground truth)   Red = AI alarm", fontsize=10)
    fig.tight_layout()
    st.pyplot(fig)
    plt.close(fig)

    st.subheader("Alarm log")
    if len(events):
        log = events.copy()
        log["start"] = log["start_h"].map(clock)
        log["end"] = log["end_h"].map(clock)
        st.dataframe(log[["start", "end", "duration_min", "likely_cause"]],
                     hide_index=True)
    else:
        st.write("No alarms.")

# ------------------------------------------------------------------ tab 2
with tab_savings:
    st.write("Same weather, no faults. **Manual**: an operator re-adjusts the supply temperature only "
             "every few hours and keeps a safety margin. **Automatic**: weather compensation with a PI controller.")
    m1, m2 = st.columns(2)
    period = m1.slider("Operator re-adjusts every, hours", 12, 72, 48, 12)
    margin = m2.slider("Operator safety margin, °C", 0.0, 6.0, 3.0, 0.5)
    d_auto = simulate(hours=72, mean_temp=mean_temp, swing=4.0, drift=drift, seed=int(seed), mode="auto")
    d_man = simulate(hours=72, mean_temp=mean_temp, swing=4.0, drift=drift, seed=int(seed), mode="manual",
                     manual_period_h=float(period), manual_margin=float(margin))
    s_a, s_m = summarize(d_auto), summarize(d_man)
    saving = (s_m["energy_kwh"] - s_a["energy_kwh"]) / s_m["energy_kwh"] * 100
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Heat, manual", f"{s_m['energy_kwh']:.0f} kWh")
    k2.metric("Heat, automatic", f"{s_a['energy_kwh']:.0f} kWh")
    k3.metric("Difference", f"{saving:+.1f} %")
    k4.metric("Overheated hours (manual)", f"{s_m['overheat_h']:.0f} h")
    fig2, ax2 = plt.subplots(2, 1, figsize=(11, 6), sharex=True)
    ax2[0].plot(d_man.time_h, d_man.t_in, label="Manual", color="tab:red")
    ax2[0].plot(d_auto.time_h, d_auto.t_in, label="Automatic", color="tab:blue")
    ax2[0].axhline(T_IN_SET, color="black", ls="--", lw=1)
    ax2[0].set_ylabel("Indoor temperature, °C"); ax2[0].legend()
    ax2[1].plot(d_man.time_h, d_man.t_sup, label="Manual", color="tab:red")
    ax2[1].plot(d_auto.time_h, d_auto.t_sup, label="Automatic", color="tab:blue")
    ax2[1].set_ylabel("Supply temperature, °C"); ax2[1].set_xlabel("Time, hours"); ax2[1].legend()
    fig2.tight_layout()
    st.pyplot(fig2)
    plt.close(fig2)
    st.caption("Simulation result under the assumptions above (building model, operator behaviour). "
               "A negative difference means the manual mode used less heat because the building was too cold.")

# ------------------------------------------------------------------ tab 3
with tab_about:
    st.markdown(
        """
### Problem
In older heating substations (ITP) the supply temperature is often adjusted by hand, 1-2 days
after the weather changes. In spring and autumn this means **overheating** and wasted heat;
pressure problems (leaks, water hammer) are noticed only when a pipe has already failed.

### Architecture
```
Sensors  ->  PLC with PI / PID control  ->  valve and pumps      (reliable, certified automation)
   |
   +----->  AI supervisor  ->  alarm + likely cause -> operator   (watches only, no commands)
```

### What the AI supervisor does
* **Learns normal operation** from data - one statistical model per subsystem
  (pressure level and trend, pressure spikes, setpoint tracking, return-temperature sensor).
* **Raises an alarm** when a subsystem leaves its normal behaviour for several minutes in a row.
* **Explains the likely cause** - every model is tied to one failure mode.
* A learned model of the expected return temperature spots a **frozen sensor**
  that a simple threshold would never notice.

### Safety principle
The AI has no control over equipment. If the AI fails, the PLC keeps working exactly as before.
Next steps: AI as an *advisor* (suggests a new setpoint from the weather forecast), and only after
long real-world testing - limited control inside hard limits set by the PLC.

### Limitations
All data here is simulated. Real deployment needs real sensor data from a substation for training and calibration.
"""
    )
