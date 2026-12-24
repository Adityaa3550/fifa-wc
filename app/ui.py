"""Shared look: theme details, flags, bars, tables and the two custom components."""
from __future__ import annotations

import html
import json
from pathlib import Path

import altair as alt
import streamlit as st

HERE = Path(__file__).resolve().parent
FRONT = HERE / "frontend"
FLAGS = json.loads((HERE / "static/flags/index.json").read_text(encoding="utf-8"))
esc = html.escape

CSS = """
<style>
.block-container { max-width: 1320px; padding-top: 4.6rem; padding-bottom: 4rem; }
h1, h2, h3 { font-stretch: 112%; letter-spacing: -0.012em; text-wrap: balance; }
h1 { font-size: clamp(2rem, 4.6vw, 3.3rem) !important; line-height: 1.04 !important; }
.lede { font-size: 1.12rem; line-height: 1.5; max-width: 62ch; opacity: .86; margin: 0 0 .6rem; }
.flag { vertical-align: middle; filter: drop-shadow(0 3px 3px rgba(0,0,0,.28)); }
.tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin: .4rem 0 1rem; }
.tile { background: var(--panel); border: 1px solid var(--line); border-radius: 12px; padding: 14px 16px; }
.tile b { display: block; font-size: 1.75rem; line-height: 1.15; font-weight: 700; }
.tile span { font-size: .88rem; opacity: .78; }
.split { display: flex; gap: 2px; height: 38px; margin: .3rem 0 .4rem; }
.split div { border-radius: 5px; min-width: 3px; }
.split .a { background: var(--accent); } .split .d { background: var(--mid); } .split .b { background: var(--ink); }
.key { display: flex; flex-wrap: wrap; gap: 6px 28px; justify-content: space-between; }
.key div { display: grid; } .key b { font-size: 1.7rem; line-height: 1.1; } .key span { font-size: .92rem; opacity: .82; }
.key i { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 6px; }
.wrap { overflow-x: auto; margin: .2rem 0 1rem; }
table.t { border-collapse: collapse; width: 100%; font-size: .93rem; }
table.t th { text-align: right; font-weight: 600; font-size: .82rem; opacity: .74; padding: 6px 10px; border: 0; border-bottom: 1px solid var(--line); white-space: nowrap; }
table.t td { text-align: right; padding: 6px 10px; border: 0; border-bottom: 1px solid var(--line); font-variant-numeric: tabular-nums; }
table.t th:first-child, table.t td:first-child, table.t .l { text-align: left; }
table.t td:first-child { white-space: nowrap; }
table.t tr.on td { font-weight: 650; }
.heat { background: color-mix(in srgb, var(--accent) calc(var(--v) * 62%), transparent); }
.form { display: flex; gap: 5px; flex-wrap: wrap; }
.form span { width: 28px; height: 28px; border-radius: 7px; display: grid; place-items: center; font-weight: 700; font-size: .82rem; border: 1px solid var(--line); }
.form .W { background: var(--accent); color: var(--on); border-color: transparent; } .form .L { opacity: .6; }
.big { display: flex; align-items: center; gap: 26px; flex-wrap: wrap; margin-bottom: .6rem; }
.big h1 { padding: 0; margin: 0; } .big p { margin: 6px 0 0; opacity: .82; }
.big .flag { width: 190px; }
.note { font-size: .9rem; opacity: .78; max-width: 78ch; }
.grid9 { display: grid; gap: 3px; width: 100%; max-width: 430px; font-size: .78rem; text-align: center; }
.grid9 div { aspect-ratio: 1; display: grid; place-items: center; border-radius: 5px; font-variant-numeric: tabular-nums; }
.grid9 .h { aspect-ratio: auto; opacity: .75; }
@media (max-width: 640px) { .big .flag { width: 120px; } .tile b { font-size: 1.4rem; } .key b { font-size: 1.35rem; } }
</style>
"""


def dark() -> bool:
    return st.context.theme.type != "light"


def colors() -> dict:
    return ({"accent": "#E0AE45", "on": "#17120A", "ink": "#DCE5E0", "mid": "#5F7168", "panel": "#17211C", "line": "#2B3832", "text": "#EAF0EC", "soft": "#A9B6AF", "bg": "#0D1411"}
            if dark() else
            {"accent": "#A87400", "on": "#FFFFFF", "ink": "#24382E", "mid": "#A3B0A9", "panel": "#FFFFFF", "line": "#D3DCD6", "text": "#14201A", "soft": "#52625A", "bg": "#F3F6F4"})


def style() -> None:
    root = ";".join(f"--{k}:{v}" for k, v in colors().items())
    st.html(CSS.replace("<style>", f"<style>:root{{{root}}}", 1))


def flag_url(team: str, flat: bool = False) -> str:
    return f"/app/static/flags/{FLAGS.get(team, 'chinese-taipei')}{'-flat' if flat else ''}.webp"


def flag(team: str, width: int = 30) -> str:
    return f'<img class="flag" src="{flag_url(team)}" width="{width}" alt="" loading="lazy">'


def team(name: str) -> str:
    return f"{flag(name)}&nbsp; {esc(name)}"


def pct(v: float) -> str:
    return "0%" if v == 0 else "<1%" if v < 0.01 else ">99%" if 0.99 < v < 1 else f"{v:.0%}"


def tiles(items: list[tuple[str, str]]) -> None:
    st.html('<div class="tiles">' + "".join(f'<div class="tile"><b>{v}</b><span>{esc(k)}</span></div>' for k, v in items) + "</div>")


def table(head: list[str], rows: list[list[str]], bold: int | None = None, left: tuple[int, ...] = (0,)) -> None:
    cls = lambda i: ' class="l"' if i in left else ""
    body = "".join(f'<tr{" class=on" if r == bold else ""}>' + "".join(c if c.startswith("<td") else f"<td{cls(i)}>{c}</td>" for i, c in enumerate(row)) + "</tr>" for r, row in enumerate(rows))
    st.html(f'<div class="wrap" tabindex="0"><table class="t"><thead><tr>{"".join(f"<th{cls(i)}>{esc(h)}</th>" for i, h in enumerate(head))}</tr></thead><tbody>{body}</tbody></table></div>')


def heat(v: float) -> str:
    return f'<td class="heat" style="--v:{v:.3f}">{pct(v)}</td>'


def split(a: str, b: str, p) -> None:
    """One bar for win, draw and loss, with every part named and numbered."""
    whole = [round(100 * v) for v in p]
    names = [f"{a} win", "Draw", f"{b} win"]
    bars = "".join(f'<div class="{c}" style="flex:{max(v, .002):.4f}" title="{esc(n)} {w}%"></div>' for c, v, n, w in zip("adb", p, names, whole))
    key = "".join(f'<div><b>{w}%</b><span><i style="background:var(--{c})"></i>{esc(n)}</span></div>' for c, n, w in zip(("accent", "mid", "ink"), names, whole))
    st.html(f'<div class="split" role="img" aria-label="{esc(", ".join(f"{n} {w}%" for n, w in zip(names, whole)))}">{bars}</div><div class="key">{key}</div>')


def score(m) -> str:
    text = f"{int(m['home_score'])}–{int(m['away_score'])}"
    if m["home_pens"] == m["home_pens"] and m["home_pens"] is not None:
        return f"{text} ({int(m['home_pens'])}–{int(m['away_pens'])} pens)"
    return text + (" aet" if m["extra_time"] else "")


def chart(c: alt.Chart, height: int = 300) -> None:
    k = colors()
    axis = {"gridColor": k["line"], "domain": False, "ticks": False, "labelColor": k["soft"], "titleColor": k["soft"], "titleFontWeight": 500,
            "labelFont": "Archivo", "titleFont": "Archivo", "labelFontSize": 12, "titleFontSize": 12, "labelPadding": 8, "gridWidth": 1}
    c = c.properties(height=height, background="transparent").configure_view(strokeWidth=0).configure_axis(**axis).configure_legend(
        labelColor=k["text"], labelFont="Archivo", labelFontSize=13, orient="top", title=None, symbolStrokeWidth=3)
    st.altair_chart(c, width="stretch", theme=None)


_stage = st.components.v2.component("stage", html='<div class="stage"><div class="labels"></div></div>',
                                    css=(FRONT / "stage.css").read_text(encoding="utf-8"), js=(FRONT / "stage.js").read_text(encoding="utf-8"))
_bracket = st.components.v2.component("bracket", html='<div class="bracket" tabindex="0"></div>',
                                      css=(FRONT / "bracket.css").read_text(encoding="utf-8"), js=(FRONT / "bracket.js").read_text(encoding="utf-8"))


def stage(items: list[tuple[str, float, str]], mode: str = "podium", key: str = "stage") -> None:
    """3D flags. items are (team, value, label)."""
    _stage(key=key, data={"mode": mode, "dark": dark(), "accent": colors()["accent"],
                          "items": [{"name": t, "value": float(v), "label": s, "flag": flag_url(t, True)} for t, v, s in items]})


def bracket(matches: list[dict], key: str, on_pick) -> dict:
    return _bracket(key=key, data={"matches": matches, "flags": {t: flag_url(t) for m in matches for t in m["teams"]}}, on_pick_change=on_pick)
