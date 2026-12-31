"""Smart ITP Monitor - web app to test the AI supervisor of a heating substation.

Run:  python -m streamlit run app.py
"""
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from anomaly import alarm_events, train_default_detector
from charts import monitor_figure, savings_figure
from i18n import FAULT_LABELS, LANGS, TEXT, cause_text
from simulation import Fault, simulate, summarize
from theme import CSS, arch_html, card, kpi, kpi_row, status_banner

# the language is chosen first: it decides every other text
if "lang" not in st.session_state:
    st.session_state["lang"] = "ru"
lang = st.session_state["lang"]
tx = TEXT[lang]

st.set_page_config(page_title=tx["page_title"], page_icon="🔥", layout="wide")
st.markdown(CSS, unsafe_allow_html=True)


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
st.sidebar.caption(tx["sidebar_note"])

fault = Fault(fault_kind, start_h, duration_h, severity) if fault_kind != "none" else None
df = simulate(hours=72, mean_temp=mean_temp, swing=4.0, drift=drift, seed=int(seed),
              mode="auto", fault=fault)
res = detector.analyze(df)
events = alarm_events(res)

# ------------------------------------------------------------------ header
st.markdown(
    '<div class="hero"><div class="hero-row"><div class="logo">🔥</div>'
    f'<div class="hero-title">{tx["hero_title"]}</div>'
    f'<span class="pill">{tx["pill"]}</span></div>'
    f'<div class="hero-sub">{tx["caption"]}</div></div>',
    unsafe_allow_html=True)

tab_monitor, tab_savings, tab_about = st.tabs([tx["tab_monitor"], tx["tab_savings"], tx["tab_about"]])

# ------------------------------------------------------------------ tab 1: monitor
with tab_monitor:
    if len(events) == 0:
        banner = status_banner("ok", tx["status_ok_title"], tx["status_ok_sub"])
        cards = [kpi(tx["first_alarm"], "-"), kpi(tx["delay"], "-"),
                 kpi(tx["cause"], "-"), kpi(tx["kpi_events"], "0")]
    else:
        first_alarm = float(events["start_h"].iloc[0])
        top_cause = events["likely_cause"].iloc[0]
        banner = status_banner("alarm", tx["status_alarm_title"], cause_text(top_cause, lang))
        if fault is not None:
            delay = f"{(first_alarm - fault.start_h) * 60:.0f} {tx['minutes']}"
            delay_sub = tx["kpi_delay_sub"]
        else:
            delay, delay_sub = tx["false_alarm"], ""
        cards = [kpi(tx["first_alarm"], clock(first_alarm), tx["kpi_first_sub"]),
                 kpi(tx["delay"], delay, delay_sub),
                 kpi(tx["cause"], cause_text(top_cause, lang, short=True), small=True),
                 kpi(tx["kpi_events"], len(events))]
    st.markdown(banner + kpi_row(cards), unsafe_allow_html=True)

    if fault is not None and len(events) == 0:
        st.warning(tx["not_detected"])

    with st.container(border=True):
        fig = monitor_figure(df, res, fault, tx)
        st.pyplot(fig)
        plt.close(fig)

    st.subheader(tx["alarm_log"])
    if len(events):
        table = {
            tx["col_start"]: events["start_h"].map(clock),
            tx["col_end"]: events["end_h"].map(clock),
            tx["col_duration"]: events["duration_min"],
            tx["col_cause"]: events["likely_cause"].map(lambda c: cause_text(c, lang)),
        }
        st.dataframe(table, hide_index=True)
    else:
        st.write(tx["no_alarms"])

    with st.expander(tx["table_view"]):
        view = pd.DataFrame({
            tx["t_time"]: df["time_h"].round(2),
            tx["supply"]: df["t_sup"].round(1),
            tx["return"]: df["t_ret"].round(1),
            tx["outdoor"]: df["t_out"].round(1),
            tx["pressure"]: df["pressure"].round(2),
            tx["col_level"]: res["level"].round(2),
            tx["col_alarm"]: res["alarm"].map({True: "●", False: ""}),
        }).iloc[::10]
        st.dataframe(view, hide_index=True)

# ------------------------------------------------------------------ tab 2: savings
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
    st.markdown(kpi_row([
        kpi(tx["heat_manual"], f"{s_m['energy_kwh']:.0f} {tx['kwh']}"),
        kpi(tx["heat_auto"], f"{s_a['energy_kwh']:.0f} {tx['kwh']}"),
        kpi(tx["difference"], f"{saving:+.1f} %"),
        kpi(tx["overheat"], f"{s_m['overheat_h']:.0f}"),
    ]), unsafe_allow_html=True)
    with st.container(border=True):
        fig2 = savings_figure(d_man, d_auto, tx)
        st.pyplot(fig2)
        plt.close(fig2)
    st.caption(tx["savings_note"])

# ------------------------------------------------------------------ tab 3: about
with tab_about:
    st.markdown(arch_html(tx), unsafe_allow_html=True)
    left, right = st.columns(2)
    with left:
        st.markdown(card(tx["card_problem"], tx["card_problem_items"]), unsafe_allow_html=True)
        st.markdown(card(tx["card_safety"], tx["card_safety_items"]), unsafe_allow_html=True)
    with right:
        st.markdown(card(tx["card_ai"], tx["card_ai_items"]), unsafe_allow_html=True)
        st.markdown(card(tx["card_limits"], tx["card_limits_items"]), unsafe_allow_html=True)

st.markdown(f'<div class="foot">{tx["footer"]}</div>', unsafe_allow_html=True)
