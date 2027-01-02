"""Extra tab of the water module: daily volume and night flow.

A classic way to find leaks: at night nobody uses water, so the minimum
night flow should be low. If it grows from day to day, water is leaking.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

TX = {
    "ru": {"title": "Суточный расход и ночной минимум",
           "note": "Ночью (01:00-05:00) жильцы почти не пользуются водой, поэтому рост ночного расхода - "
                   "классический признак утечки. Серым показан расход без неисправности.",
           "volume": "Суточный объём, м³", "night": "Ночной минимум расхода, м³/ч",
           "day": "День", "actual": "Фактически", "baseline": "Без неисправности",
           "extra": "Лишний расход за 3 суток, м³", "none": "Неисправность не добавлена - расход в норме."},
    "en": {"title": "Daily volume and night flow",
           "note": "At night (01:00-05:00) residents hardly use water, so a rising night flow is the "
                   "classic sign of a leak. Grey shows the flow without the fault.",
           "volume": "Daily volume, m³", "night": "Minimum night flow, m³/h",
           "day": "Day", "actual": "Actual", "baseline": "Without fault",
           "extra": "Extra water over 3 days, m³", "none": "No fault injected - flow is normal."},
}


def _daily(df):
    t = df["time_h"].to_numpy()
    day = (t // 24).astype(int)
    flow = df["flow"]
    smooth = flow.rolling(30, min_periods=1).mean()
    hour = t % 24
    night = (hour >= 1) & (hour < 5)
    vol = flow.groupby(day).sum() / 60.0
    nmin = smooth[night].groupby(day[night]).min()
    return pd.DataFrame({"volume": vol, "night": nmin})


def render_balance(st, ctx, tx, lang):
    t = TX[lang]
    res = ctx["results"]["water"]
    from modules.water import WaterModule
    base_df = WaterModule().simulate(ctx["env"], None, ctx["seed"])
    a, b = _daily(res.df), _daily(base_df)
    table = pd.DataFrame({
        t["day"]: [f"{int(d) + 1}" for d in a.index],
        t["volume"]: a["volume"].round(1).to_numpy(),
        t["baseline"] + ", " + t["volume"].split(", ")[1]: b["volume"].round(1).to_numpy(),
        t["night"]: a["night"].round(2).to_numpy(),
        t["baseline"] + ", " + t["night"].split(", ")[1]: b["night"].round(2).to_numpy(),
    })
    st.markdown(f"**{t['title']}**")
    st.caption(t["note"])
    c1, c2 = st.columns(2)
    idx = [f"{t['day']} {int(d) + 1}" for d in a.index]
    c1.caption(t["volume"])
    c1.bar_chart(pd.DataFrame({t["actual"]: a["volume"].to_numpy(),
                               t["baseline"]: b["volume"].to_numpy()}, index=idx),
                 color=["#257de0", "#9aa3ad"], height=240, stack=False)
    c2.caption(t["night"])
    c2.bar_chart(pd.DataFrame({t["actual"]: a["night"].to_numpy(),
                               t["baseline"]: b["night"].to_numpy()}, index=idx),
                 color=["#f47230", "#9aa3ad"], height=240, stack=False)
    extra = float(a["volume"].sum() - b["volume"].sum())
    if res.fault is None:
        st.info(t["none"])
    else:
        st.metric(t["extra"], f"{extra:.1f}")
    st.dataframe(table, hide_index=True, width="stretch")
