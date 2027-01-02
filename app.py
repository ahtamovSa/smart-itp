"""Smart Building - web app for the modular building supervision system.

Run:  python -m streamlit run app.py
"""
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from core.base import Fault
from core.center import building_status, collect_events, module_status, run_module
from core.environment import make_environment
from modules import PLANNED, load_modules
from ui.charts import module_figure, timeline_figure
from ui.i18n import LANGS, TEXT
from ui.theme import CSS, arch_html, card, kpi, kpi_row, module_card, section, status_banner

# the language is chosen first: it decides every other text
if "lang" not in st.session_state:
    st.session_state["lang"] = "ru"
lang = st.session_state["lang"]
tx = TEXT[lang]

st.set_page_config(page_title=tx["page_title"], page_icon="🏢", layout="wide")
st.markdown(CSS, unsafe_allow_html=True)


@st.cache_resource(show_spinner=False)
def get_modules():
    return load_modules()


def clock(h: float) -> str:
    """Hours from start -> 'День 2, 14:35'."""
    return f"{tx['day']} {int(h // 24) + 1}, {int(h % 24):02d}:{int((h % 1) * 60):02d}"


def events_table(events, modules, module_key=None):
    """Alarm events as a table for st.dataframe. Without `module_key` the events
    of several modules are listed and a module column is added."""
    with_module = module_key is None
    table = {tx["col_start"]: events["start_h"].map(clock),
             tx["col_end"]: events["end_h"].map(clock),
             tx["col_duration"]: events["duration_min"]}
    if with_module:
        table[tx["col_module"]] = events["module"].map(lambda k: modules[k].display_name(lang))
    table[tx["col_severity"]] = events["severity"].map(
        lambda s: tx["sev_critical"] if s == "critical" else tx["sev_warning"])
    keys = events["module"] if with_module else [module_key] * len(events)
    table[tx["col_cause"]] = [modules[k].cause_text(c, lang) for k, c in zip(keys, events["cause"])]
    return table


with st.spinner(tx["training"]):
    modules = {m.key: m for m in get_modules()}

# ------------------------------------------------------------------ sidebar
st.sidebar.radio(tx["language"], list(LANGS), format_func=LANGS.get, key="lang", horizontal=True)

st.sidebar.header(tx["scenario"])
mean_temp = st.sidebar.slider(tx["mean_temp"], -10, 12, 4, help=tx["mean_temp_help"])
drift = st.sidebar.slider(tx["drift"], -1.0, 1.0, 0.3, 0.1)
seed = int(st.sidebar.number_input(tx["seed"], 0, 999, 7))

st.sidebar.header(tx["inject"])
fault_module = st.sidebar.selectbox(
    tx["sidebar_module"], list(modules),
    format_func=lambda k: f"{modules[k].icon} {modules[k].display_name(lang)}")
fault_labels = {"none": tx["fault_none"],
                **{k: modules[fault_module].fault_label(k, lang) for k in modules[fault_module].faults}}
fault_kind = st.sidebar.selectbox(tx["fault_type"], list(fault_labels), format_func=fault_labels.get,
                                  key=f"fault_{fault_module}")
start_h = st.sidebar.slider(tx["fault_start"], 6, 60, 30)
duration_h = st.sidebar.slider(tx["fault_duration"], 2, 12, 8)
severity = st.sidebar.slider(tx["severity"], 0.5, 2.0, 1.0, 0.1)
st.sidebar.caption(tx["sidebar_note"])

fault = Fault(fault_kind, start_h, duration_h, severity) if fault_kind != "none" else None

# ------------------------------------------------------------------ simulation
HOURS = 72
env = make_environment(HOURS, mean_temp, 4.0, drift, seed)          # shared by all modules
results = {key: run_module(m, env, fault if key == fault_module else None, seed)
           for key, m in modules.items()}
ctx = {"env": env, "seed": seed, "results": results}

# ------------------------------------------------------------------ header
st.markdown(
    '<div class="hero"><div class="hero-row"><div class="logo">🏢</div>'
    f'<div class="hero-title">{tx["hero_title"]}</div>'
    f'<span class="pill">{tx["pill"]}</span></div>'
    f'<div class="hero-sub">{tx["caption"]}</div></div>',
    unsafe_allow_html=True)

tab_labels = [tx["tab_building"]] + [f"{m.icon} {m.display_name(lang)}" for m in modules.values()] \
             + [tx["tab_about"]]
tabs = st.tabs(tab_labels)

CHIP = {"ok": ("ok", tx["chip_ok"]), "warn": ("warn", tx["chip_warn"]), "alarm": ("alarm", tx["chip_alarm"])}

# ------------------------------------------------------------------ tab: building overview
with tabs[0]:
    status = building_status(results)
    affected = ", ".join(r.module.display_name(lang) for r in results.values()
                         if module_status(r) != "ok")
    if status == "ok":
        st.markdown(status_banner("ok", tx["building_ok_title"], tx["building_ok_sub"]), unsafe_allow_html=True)
    else:
        title = tx["building_alarm_title"] if status == "alarm" else tx["building_warn_title"]
        st.markdown(status_banner(status, title, tx["building_affected"].format(modules=affected)),
                    unsafe_allow_html=True)

    st.markdown(section(tx["modules_title"], tx["modules_sub"]), unsafe_allow_html=True)
    cards = []
    for r in results.values():
        kind, text = CHIP[module_status(r)]
        n = len(r.events)
        cards.append(module_card(r.module.icon, r.module.display_name(lang), kind, text,
                                 tx["mod_alarms"].format(n=n) if n else tx["mod_no_alarms"]))
    for _key, icon, names in PLANNED:
        cards.append(module_card(icon, names[lang], "planned", tx["chip_planned"]))
    st.markdown(kpi_row(cards), unsafe_allow_html=True)

    st.markdown(section(tx["center_title"], tx["center_sub"]), unsafe_allow_html=True)
    with st.container(border=True):
        fig = timeline_figure(results, lang, tx, HOURS)
        st.pyplot(fig)
        plt.close(fig)
    all_events = collect_events(results)
    if len(all_events):
        st.dataframe(events_table(all_events, modules), hide_index=True)
    else:
        st.caption(tx["center_empty"])

# ------------------------------------------------------------------ tabs: one per module
for tab, (key, m) in zip(tabs[1:-1], modules.items()):
    r = results[key]
    with tab:
        extras = m.extra_views()
        sub = st.tabs([tx["tab_monitor"]] + [e.label[lang] for e in extras]) if extras else [st.container()]

        with sub[0]:
            ev = r.events
            if len(ev) == 0:
                banner = status_banner("ok", tx["status_ok_title"], tx["status_ok_sub"])
                cards = [kpi(tx["first_alarm"], "-"), kpi(tx["delay"], "-"),
                         kpi(tx["cause"], "-"), kpi(tx["kpi_events"], "0")]
            else:
                first = float(ev["start_h"].iloc[0])
                top = ev["cause"].iloc[0]
                banner = status_banner(module_status(r), tx["status_alarm_title"], m.cause_text(top, lang))
                if r.fault is not None:
                    delay, delay_sub = f"{(first - r.fault.start_h) * 60:.0f} {tx['minutes']}", tx["kpi_delay_sub"]
                else:
                    delay, delay_sub = tx["false_alarm"], ""
                cards = [kpi(tx["first_alarm"], clock(first), tx["kpi_first_sub"]),
                         kpi(tx["delay"], delay, delay_sub),
                         kpi(tx["cause"], m.cause_text(top, lang, short=True), small=True),
                         kpi(tx["kpi_events"], len(ev))]
            st.markdown(banner + kpi_row(cards), unsafe_allow_html=True)
            if r.fault is not None and len(ev) == 0:
                st.warning(tx["not_detected"])

            with st.container(border=True):
                fig = module_figure(m, r.df, r.res, r.fault, lang, tx)
                st.pyplot(fig)
                plt.close(fig)

            st.subheader(tx["alarm_log"])
            if len(ev):
                st.dataframe(events_table(ev, modules, module_key=key), hide_index=True)
            else:
                st.write(tx["no_alarms"])

            with st.expander(tx["table_view"]):
                cols = {tx["t_time"]: r.df["time_h"].round(2)}
                for panel in m.panels():
                    for s in panel.series:
                        cols[s.label.get(lang, s.label["en"])] = r.df[s.col].round(2)
                cols[tx["col_level"]] = r.res["level"].round(2)
                cols[tx["col_alarm"]] = r.res["alarm"].map({True: "●", False: ""})
                st.dataframe(pd.DataFrame(cols).iloc[::10], hide_index=True)

        for view, holder in zip(extras, sub[1:]):
            with holder:
                view.render(st, ctx, tx, lang)

# ------------------------------------------------------------------ tab: about
with tabs[-1]:
    st.markdown(arch_html(tx), unsafe_allow_html=True)
    left, right = st.columns(2)
    with left:
        st.markdown(card(tx["card_problem"], tx["card_problem_items"]), unsafe_allow_html=True)
        st.markdown(card(tx["card_safety"], tx["card_safety_items"]), unsafe_allow_html=True)
    with right:
        st.markdown(card(tx["card_ai"], tx["card_ai_items"]), unsafe_allow_html=True)
        st.markdown(card(tx["card_platform"], tx["card_platform_items"]), unsafe_allow_html=True)
        st.markdown(card(tx["card_limits"], tx["card_limits_items"]), unsafe_allow_html=True)
