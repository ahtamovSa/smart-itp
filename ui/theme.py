"""Styles and small HTML helpers for the Smart ITP Monitor interface.

NOTE: every HTML string is built on one line without blank lines or leading
spaces, otherwise Streamlit's markdown parser would turn it into a code block.
"""
from html import escape

CSS = """<style>
.block-container {padding-top: 2.4rem; padding-bottom: 3rem; max-width: 1240px;}
footer {visibility: hidden;}
@media (max-width: 640px) {.block-container {padding-top: 3.6rem;} .hero-title {font-size: 1.6rem;}}
.hero {margin: 0 0 1.2rem 0;}
.hero-row {display: flex; align-items: center; gap: 14px; flex-wrap: wrap;}
.logo {width: 46px; height: 46px; border-radius: 13px; display: flex; align-items: center; justify-content: center; font-size: 24px; background: linear-gradient(135deg, #ffb36b, #f47230); box-shadow: 0 2px 8px rgba(244, 114, 48, 0.35);}
.hero-title {font-size: 2rem; font-weight: 700; letter-spacing: -0.02em; color: #191919; line-height: 1.15;}
.pill {font-size: 12px; font-weight: 600; color: #1757ac; background: #e6f0fc; border-radius: 999px; padding: 4px 11px;}
.hero-sub {color: #666666; font-size: 15px; margin-top: 8px; max-width: 900px; line-height: 1.5;}
.status {display: flex; align-items: center; gap: 14px; padding: 16px 18px; border-radius: 14px; border: 1px solid rgba(11, 11, 11, 0.10); background: #ffffff; margin-bottom: 12px;}
.status.ok {border-left: 6px solid #0aac23; background: #f3fbf4;}
.status.alarm {border-left: 6px solid #dc3c3d; background: #fdf3f3;}
.status.warn {border-left: 6px solid #fbb315; background: #fffaf0;}
.status .ico {width: 34px; height: 34px; border-radius: 50%; display: flex; align-items: center; justify-content: center; color: #ffffff; font-weight: 800; font-size: 18px; flex: none;}
.status.ok .ico {background: #0aac23;}
.status.alarm .ico {background: #dc3c3d;}
.status.warn .ico {background: #fbb315; color: #191919;}
.status .st {font-size: 18px; font-weight: 700; color: #191919; line-height: 1.25;}
.status .ss {font-size: 14px; color: #555555; margin-top: 2px;}
.kpi-grid {display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; margin-bottom: 16px;}
.kpi {background: #ffffff; border: 1px solid rgba(11, 11, 11, 0.10); border-radius: 14px; padding: 14px 16px;}
.kpi .l {font-size: 12px; color: #666666; font-weight: 600; letter-spacing: 0.02em;}
.kpi .v {font-size: 26px; font-weight: 700; color: #191919; line-height: 1.25; margin-top: 2px;}
.kpi .v.small {font-size: 16px; line-height: 1.35; padding-top: 5px;}
.kpi .s {font-size: 12px; color: #888888; margin-top: 2px;}
.arch {display: flex; flex-direction: column; gap: 12px; margin: 4px 0 18px 0;}
.lane {display: flex; align-items: center; gap: 10px; flex-wrap: wrap; padding: 14px 16px; border: 1px solid rgba(11, 11, 11, 0.10); background: #ffffff; border-radius: 14px;}
.lane.ai {border-style: dashed; border-color: #84b9f3; background: #f6faff;}
.lane-tag {width: 100%; font-size: 12px; font-weight: 600; color: #666666; margin-bottom: 2px;}
.node {padding: 9px 14px; border-radius: 10px; background: #eef1f5; font-weight: 600; font-size: 14px; color: #191919;}
.node.ai {background: #dcebfc; color: #1757ac;}
.arr {color: #999999; font-size: 18px;}
.card {background: #ffffff; border: 1px solid rgba(11, 11, 11, 0.10); border-radius: 14px; padding: 16px 18px; height: 100%; margin-bottom: 12px;}
.card .ct {font-size: 15px; font-weight: 700; color: #191919; margin-bottom: 6px;}
.card p {margin: 0; font-size: 14px; line-height: 1.55; color: #333333;}
.card ul {margin: 0; padding-left: 1.1rem;}
.card li {margin: 5px 0; font-size: 14px; line-height: 1.5; color: #333333;}
.foot {margin-top: 2rem; padding-top: 0.8rem; border-top: 1px solid rgba(11, 11, 11, 0.10); color: #888888; font-size: 12px;}
.mod-head {display: flex; align-items: center; gap: 8px; margin-bottom: 10px;}
.mod-ico {font-size: 20px;}
.mod-name {font-weight: 700; font-size: 15px; color: #191919; line-height: 1.3;}
.chip {display: inline-block; font-size: 12px; font-weight: 700; padding: 3px 10px; border-radius: 999px;}
.chip.ok {background: #e3f6e6; color: #006c10;}
.chip.warn {background: #fff1d1; color: #7a5200;}
.chip.alarm {background: #fde4e4; color: #a11d1e;}
.chip.planned {background: #eef1f5; color: #666666;}
.kpi.planned {border-style: dashed; background: #fafafa; opacity: 0.85;}
.section-title {font-size: 1.15rem; font-weight: 700; color: #191919; margin: 1.2rem 0 0.2rem 0;}
.section-sub {font-size: 14px; color: #666666; margin-bottom: 0.7rem;}
</style>"""


def kpi(label, value, sub="", small=False):
    cls = "v small" if small else "v"
    s = f'<div class="s">{escape(sub)}</div>' if sub else ""
    return (f'<div class="kpi"><div class="l">{escape(label)}</div>'
            f'<div class="{cls}">{escape(str(value))}</div>{s}</div>')


def kpi_row(cards):
    return '<div class="kpi-grid">' + "".join(cards) + "</div>"


def status_banner(kind, title, sub):
    icon = "✓" if kind == "ok" else "!"
    return (f'<div class="status {kind}"><div class="ico">{icon}</div><div>'
            f'<div class="st">{escape(title)}</div><div class="ss">{escape(sub)}</div></div></div>')


def card(title, items, bullets=True):
    if bullets:
        body = "<ul>" + "".join(f"<li>{escape(i)}</li>" for i in items) + "</ul>"
    else:
        body = "".join(f"<p>{escape(i)}</p>" for i in items)
    return f'<div class="card"><div class="ct">{escape(title)}</div>{body}</div>'


def arch_html(tx):
    def node(text, ai=False):
        return f'<div class="node{" ai" if ai else ""}">{escape(text)}</div>'
    arr = '<div class="arr">→</div>'
    lane1 = ('<div class="lane">'
             f'<div class="lane-tag">{escape(tx["arch_lane1"])}</div>'
             + node(tx["arch_sensors"]) + arr + node(tx["arch_plc"]) + arr + node(tx["arch_actuators"])
             + "</div>")
    lane2 = ('<div class="lane ai">'
             f'<div class="lane-tag">{escape(tx["arch_lane2"])}</div>'
             + node(tx["arch_data"]) + arr + node(tx["arch_ai"], ai=True) + arr
             + node(tx["arch_alarm"]) + arr + node(tx["arch_operator"])
             + "</div>")
    return '<div class="arch">' + lane1 + lane2 + "</div>"


def module_card(icon, name, chip_kind, chip_text, sub=""):
    cls = "kpi planned" if chip_kind == "planned" else "kpi"
    s = f'<div class="s">{escape(sub)}</div>' if sub else ""
    return (f'<div class="{cls}"><div class="mod-head"><span class="mod-ico">{icon}</span>'
            f'<span class="mod-name">{escape(name)}</span></div>'
            f'<div class="chip {chip_kind}">{escape(chip_text)}</div>{s}</div>')


def section(title, sub=""):
    s = f'<div class="section-sub">{escape(sub)}</div>' if sub else ""
    return f'<div class="section-title">{escape(title)}</div>{s}'
