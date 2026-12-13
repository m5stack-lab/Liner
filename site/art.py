"""Inline SVG art for the Liner site.

Every scene is drawn for the site and tells the story Liner's README tells, with its own words and
numbers: a track changes in Volumio 4, Liner notices on its 2-second poll, the dashboard on the
phone shows the new track first, and the M5Stack PaperColor's six-ink e-paper flashes through its
refresh and settles on the new cover, title, artist and format line.

Real objects a reader has to recognise are painted in fixed colours (site/liner.css, scoped under
.art): the PaperColor is white plastic, its panel is paper, the six Spectra inks are the inks
Liner's own README art uses, and the covers are the product's own example covers, inlined from
docs/banner.svg. The QR codes on the panel are the ones Liner's README demo draws
(docs/liner-demo.svg). Only the accent marks, links and labels follow the page's theme.

Motion rule, from the ry-ops family: every scene moves once, when it scrolls into view, then holds
still. One shared timeline per scene: every SMIL animation waits with begin="indefinite", site.js
starts them all at once, and the choreography lives in each animation's keyTimes. Each element's
base attributes are its final frame, so reduced motion, "Pause motion", no JavaScript, print,
Safari quirks and the still render all show the finished picture. No CSS transform ever touches an
element that carries an SVG transform attribute (the mr-robot bug).
"""

from __future__ import annotations

import re
from html import escape
from pathlib import Path

import source as S

HERE = Path(__file__).parent

# --- ry-ops mark and small icons (shared with every ry-ops site) ----------------------------------

RYOPS_PATH = re.search(r' d="([^"]+)"', (HERE / "ry-ops.svg").read_text()).group(1)
RYOPS_BOX = "0 0 163.493 180.469"


def ryops(cls: str = "mark", title: str = "") -> str:
    label = f'role="img" aria-label="{escape(title)}"' if title else 'aria-hidden="true"'
    return f'<svg class="{cls}" viewBox="{RYOPS_BOX}" {label} focusable="false"><path fill="currentColor" d="{RYOPS_PATH}"/></svg>'


SUN = (
    '<svg class="sun ico" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4.5"/>'
    '<path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M4.9 19.1l1.8-1.8M17.3 6.7l1.8-1.8"/></svg>'
)
MOON = '<svg class="moon ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/></svg>'
STAR = (
    '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
    '<path d="M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8L3.5 9.7l5.9-.9z"/></svg>'
)
DOWN = (
    '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
    '<path d="M12 4v11M7 10.5l5 5 5-5M5 20h14"/></svg>'
)

INK = S.INKS
PAPER = "#f4f2ec"  # the panel's white, as Liner's README art paints the screen around the cover


def svg(w: float, h: float, cls: str, tid: str, title: str, desc: str, body: str) -> str:
    return (
        f'<svg class="art {cls}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="{tid}-t {tid}-d" '
        f'xmlns="http://www.w3.org/2000/svg"><title id="{tid}-t">{escape(title)}</title>'
        f'<desc id="{tid}-d">{escape(desc)}</desc>{body}</svg>'
    )


# --- Shared defs (paper grain, e-paper dither) ------------------------------------------------------

DEFS = (
    '<svg class="defs" width="0" height="0" aria-hidden="true" focusable="false"><defs>'
    '<filter id="grain" x="0" y="0" width="100%" height="100%">'
    '<feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="3" seed="7" result="n"/>'
    '<feColorMatrix in="n" type="saturate" values="0" result="g"/>'
    '<feComponentTransfer in="g" result="a"><feFuncA type="table" tableValues="0 0.2"/></feComponentTransfer>'
    '<feComposite in="a" in2="SourceGraphic" operator="in" result="speck"/>'
    '<feBlend in="SourceGraphic" in2="speck" mode="multiply"/></filter>'
    # The panel dithers every picture to its six inks; a fine 3-unit dot screen stands in for it.
    '<pattern id="dither" width="3" height="3" patternUnits="userSpaceOnUse">'
    '<rect width="1.2" height="1.2" fill="#000" opacity=".16"/><rect x="1.5" y="1.5" width="1.2" height="1.2" fill="#fff" opacity=".14"/></pattern>'
    "</defs></svg>"
)


# --- One shared timeline -------------------------------------------------------------------------

def _k(t: float) -> str:
    return f"{min(max(t, 0), 1):.4f}".rstrip("0").rstrip(".") or "0"


def at(attr: str, frames: list[tuple[float, str]], dur: str, *, ease: bool = False, tag: str = "animate", extra: str = "") -> str:
    """A step on a scene's single timeline: frames are (time 0..1, value); the first frame is
    pinned at 0 and the last held to 1. Between frames it cuts (hold-and-jump) unless ease."""
    if frames[0][0] > 0:
        frames = [(0.0, frames[0][1])] + frames
    if frames[-1][0] < 1:
        frames = frames + [(1.0, frames[-1][1])]
    kt = ";".join(_k(t) for t, _ in frames)
    vals = ";".join(v for _, v in frames)
    n = len(frames) - 1
    mode = (f'calcMode="spline" keySplines="{";".join(["0.3 0 0.2 1"] * n)}"' if ease else 'calcMode="linear"')
    return (f'<{tag} begin="indefinite" attributeName="{attr}" values="{vals}" keyTimes="{kt}" '
            f'dur="{dur}" {mode} fill="freeze" {extra}/>')


def show(t: float, dur: str, *, fade: float = 0.012) -> str:
    """Hidden until t, then shown: the base (final) frame is opacity 1."""
    return at("opacity", [(0, "0"), (t, "0"), (t + fade, "1")], dur)


def hide(t: float, dur: str, *, fade: float = 0.012) -> str:
    """Shown until t, then gone: the base (final) frame is opacity 0."""
    return at("opacity", [(0, "1"), (t, "1"), (t + fade, "0")], dur)


def blink(t0: float, t1: float, dur: str) -> str:
    """Shown only between t0 and t1: the base (final) frame is opacity 0."""
    return at("opacity", [(0, "0"), (t0, "0"), (t0 + 0.004, "1"), (t1, "1"), (t1 + 0.004, "0")], dur)


# --- The product's own art ------------------------------------------------------------------------

def cover(pid: str, c: dict, x: float, y: float, size: float) -> str:
    """One of Liner's example covers (docs/banner.svg), moved into a size-unit square at x,y. The
    banner draws each cover as a 196-unit square at 96,96, clipped to that square."""
    k = size / 196
    return (
        f'<g transform="translate({x:g} {y:g}) scale({k:.5f}) translate(-96 -96)">'
        f'<clipPath id="{pid}"><rect x="96" y="96" width="196" height="196"/></clipPath>'
        f'<g clip-path="url(#{pid})">{c["art"]}</g></g>'
    )


def qr(i: int, x: float, y: float, size: float) -> str:
    """A QR code as Liner's README demo draws it on the panel (29 modules, white quiet zone)."""
    return (f'<g transform="translate({x:g} {y:g}) scale({size / 29:.5f})"><rect class="qrbg" width="29" height="29"/>'
            f'<path class="qrm" d="{S.qr_paths()[i]}"/></g>')


# --- The panel's screens (in the panel's own 400 x 600 units) --------------------------------------

PW, PH = S.panel()
ART = S.art_size()


def face_np(pid: str, c: dict, *, extra: str = "", text_extra: tuple[str, str, str, str] = ("", "", "", "")) -> str:
    """Now playing, laid out as renderNowPlaying() lays it out: the cover across the top, then the
    title, artist, album and the bold format line. Text y positions follow Liner's README art."""
    t1, t2, t3, t4 = text_extra
    return (
        f'<g class="np"{extra}><rect class="ep" width="{PW}" height="{PH}"/>'
        + cover(pid, c, 0, 0, ART)
        + f'<rect class="dith" width="{ART}" height="{ART}"/>'
        f'<text class="ept b" x="16" y="458" font-size="31">{escape(c["title"])}{t1}</text>'
        f'<text class="ept" x="16" y="496" font-size="22">{escape(c["artist"])}{t2}</text>'
        f'<text class="ept dim" x="16" y="527" font-size="18">{escape(c["album"])}{t3}</text>'
        f'<text class="ept b" x="16" y="567" font-size="20">{escape(c["meta"])}{t4}</text>'
        "</g>"
    )


def face_setup() -> str:
    w = S.screens()["setup"]
    return (
        f'<g class="setup"><rect class="ep" width="{PW}" height="{PH}"/>'
        f'<text class="ept b c" x="200" y="44" font-size="30">{escape(w[0])}</text>'
        f'<text class="ept c" x="200" y="88" font-size="21">{escape(w[1])}</text>'
        + qr(0, 100, 100, 200)
        + f'<text class="ept c" x="200" y="336" font-size="21">{escape(w[2])}</text>'
        + qr(1, 120, 350, 160)
        + f'<text class="ept c" x="200" y="543" font-size="16">{escape(w[3] + S.setup_ap())}</text>'
        f'<text class="ept c" x="200" y="569" font-size="16">{escape(w[4] + S.setup_ip())}</text></g>'
    )


def face_issue() -> str:
    w = S.screens()["issue"]
    return (
        f'<g class="issue"><rect class="ep" width="{PW}" height="{PH}"/>'
        f'<text class="ept b c" x="200" y="70" font-size="30">{escape(w[0])}</text>'
        f'<text class="ept c" x="200" y="110" font-size="21">{escape(S.volumio_default())}</text>'
        + "".join(f'<text class="ept c" x="200" y="{141 + 24 * i}" font-size="16">{escape(t)}</text>'
                  for i, t in enumerate(w[1:-1]))
        + qr(2, 90, 196, 220)
        + f'<text class="ept c" x="200" y="446" font-size="21">{escape(w[-1])}</text>'
        f'<text class="ept c" x="200" y="485" font-size="16">{escape(S.hostname())}</text></g>'
    )


def face_idle() -> str:
    return (f'<g class="idle"><rect class="ep" width="{PW}" height="{PH}"/>'
            f'<text class="ept b c" x="200" y="311" font-size="32">{escape(S.screens()["idle"][0])}</text></g>')


def face_saver() -> str:
    """The screensaver's concentric-rings pattern, largest first (renderScreensaver(), case 1). The
    firmware picks each ring's ink at random; here they take the firmware's palette in turn."""
    pal = [INK["black"], INK["red"], INK["yellow"], INK["blue"], INK["green"]]
    r0, step = S.ring_step()
    rings = "".join(f'<circle cx="200" cy="300" r="{r}" fill="{pal[i % len(pal)]}"/>' for i, r in enumerate(range(r0, 0, -step)))
    return (f'<g class="saver"><rect class="ep" width="{PW}" height="{PH}"/>'
            f'<clipPath id="saverclip"><rect width="{PW}" height="{PH}"/></clipPath><g clip-path="url(#saverclip)">{rings}</g>'
            f'<rect class="dith" width="{PW}" height="{PH}"/></g>')


def flash(t0: float, dur: str, *, span: float) -> str:
    """The Spectra 6 refresh: the panel floods black, then white, then runs bands of every ink,
    then clears to white, all within span of the timeline from t0. Every layer's base frame is
    hidden, so the still picture is the settled screen."""
    s = span
    order = ["yellow", "red", "blue", "green", "black", "white"]
    bands = "".join(
        f'<rect y="{i * PH / 6:g}" width="{PW}" height="{PH / 6:g}" fill="{INK[n]}" opacity="0">'
        f'{blink(t0 + s * (0.42 + i * 0.03), t0 + s * 0.82, dur)}</rect>'
        for i, n in enumerate(order))
    return (
        f'<g class="flash" aria-hidden="true">'
        f'<rect width="{PW}" height="{PH}" fill="{INK["black"]}" opacity="0">{blink(t0, t0 + s * 0.2, dur)}</rect>'
        f'<rect width="{PW}" height="{PH}" fill="{INK["white"]}" opacity="0">{blink(t0 + s * 0.2, t0 + s * 0.42, dur)}</rect>'
        f"{bands}"
        f'<rect width="{PW}" height="{PH}" fill="{INK["white"]}" opacity="0">{blink(t0 + s * 0.82, t0 + s, dur)}</rect>'
        "</g>"
    )


# --- The PaperColor --------------------------------------------------------------------------------

# Body geometry from Liner's README demo (docs/liner-demo.svg): a 412 x 660 body with a 340 x 510
# screen at 36, 86, which is the 400 x 600 panel at 0.85.
BODY_W, BODY_H = 412, 660
SCR_X, SCR_Y, SCR_K = 36, 86, 340 / 400


def papercolor(screen: str, *, label: bool = True, press: str = "") -> str:
    """The M5Stack PaperColor, white plastic, its panel holding `screen` (panel units)."""
    lab = ('<text class="devlabel" x="206" y="52" text-anchor="middle">M5STACK · PAPERCOLOR</text>' if label else "")
    return (
        '<g class="pc">'
        '<ellipse class="shadow" cx="206" cy="668" rx="190" ry="16"/>'
        '<rect class="btn" x="160" y="-10" width="92" height="18" rx="9"/>'
        '<rect class="btn side" x="-8" y="118" width="10" height="44" rx="4"/>'
        '<rect class="btn side" x="-8" y="182" width="10" height="44" rx="4"/>'
        '<rect class="btn side" x="-8" y="488" width="10" height="44" rx="4"/>'
        f"{press}"
        f'<rect class="body" width="{BODY_W}" height="{BODY_H}" rx="34"/>'
        f"{lab}"
        '<rect class="bezel" x="22" y="72" width="368" height="538" rx="8"/>'
        f'<g transform="translate({SCR_X} {SCR_Y}) scale({SCR_K})">'
        f"{screen}</g>"
        "</g>"
    )


def _pc(x: float, y: float, k: float, screen: str, **kw) -> str:
    return f'<g transform="translate({x:g} {y:g}) scale({k:g})">{papercolor(screen, **kw)}</g>'


# --- Volumio, the phone, the link ------------------------------------------------------------------

def volumio_card(pid: str, x: float, y: float, w: float, h: float, old: dict, new: dict, dur: str, t: float,
                 *, compact: bool = False) -> str:
    """A Volumio 4 streamer as a small card: its host and port, and the track it's playing, which
    changes at t (the old track's progress runs out, the new one starts)."""
    port = S.volumio_port()
    th = h - 54 if not compact else h - 24
    ty = y + (44 if not compact else 12)
    tx = x + 16 + th + 14
    tw = x + w - 16 - tx
    head = (f'<text class="vhead" x="{x + 16:g}" y="{y + 26:g}">Volumio 4</text>'
            f'<text class="vhost" x="{x + w - 16:g}" y="{y + 26:g}" text-anchor="end">{escape(S.volumio_default())}:{port}</text>'
            if not compact else
            f'<text class="vhost" x="{x + w - 14:g}" y="{y + 22:g}" text-anchor="end">Volumio 4 · :{port}</text>')
    tt = ty + th * 0.36 if not compact else ty + th * 0.55
    return (
        f'<g class="vol"><rect class="vbox" x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="14"/>'
        f"{head}"
        f'<g opacity="0">{hide(t, dur)}{cover(pid + "a", old, x + 16, ty, th)}</g>'
        f'<g>{show(t, dur)}{cover(pid + "b", new, x + 16, ty, th)}</g>'
        f'<text class="vtitle" x="{tx:g}" y="{tt:g}" opacity="0">{hide(t, dur)}{escape(old["title"])}</text>'
        f'<text class="vtitle" x="{tx:g}" y="{tt:g}">{show(t, dur)}{escape(new["title"])}</text>'
        f'<text class="vartist" x="{tx:g}" y="{tt + 18:g}" opacity="0">{hide(t, dur)}{escape(old["artist"])}</text>'
        f'<text class="vartist" x="{tx:g}" y="{tt + 18:g}">{show(t, dur)}{escape(new["artist"])}</text>'
        f'<rect class="vtrack" x="{tx:g}" y="{ty + th - 6:g}" width="{tw:g}" height="4" rx="2"/>'
        f'<rect class="vfill" x="{tx:g}" y="{ty + th - 6:g}" width="{tw * 0.12:.1f}" height="4" rx="2">'
        + at("width", [(0, f"{tw * 0.9:.1f}"), (t, f"{tw:.1f}"), (t + 0.004, "0"), (1, f"{tw * 0.12:.1f}")], dur)
        + "</rect></g>"
    )


def phone(pid: str, x: float, y: float, w: float, h: float, old: dict, new: dict, dur: str,
          t_new: float, t_done: float) -> str:
    """Liner's dashboard on a phone, Now tab, in its own light colours: the cover, the track and the
    status pill, which reads Updating screen from the moment the new track shows until the e-paper
    has caught up, then Playing."""
    sx, sy, sw = x + 8, y + 8, w - 16
    cv = sw - 24
    ty = sy + 30 + cv + 22
    pill = lambda cls, label, extra, ww: (
        f'<g class="pill {cls}"{extra}><rect x="{sx + 12:g}" y="{ty + 30:g}" width="{ww}" height="20" rx="10"/>'
        f'<circle cx="{sx + 24:g}" cy="{ty + 40:g}" r="3.5"/><text x="{sx + 33:g}" y="{ty + 44:g}">{label}</text></g>')
    tabs = "".join(
        f'<text class="dtab{" on" if i == 0 else ""}" x="{sx + sw * (i + 0.5) / 3:g}" y="{y + h - 18:g}" text-anchor="middle">{n}</text>'
        for i, n in enumerate(("Now", "Settings", "Help")))
    return (
        f'<g class="phone"><rect class="pbody" x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="22"/>'
        f'<rect class="pscreen" x="{sx:g}" y="{sy:g}" width="{sw:g}" height="{h - 16:g}" rx="15"/>'
        f'<text class="dhead" x="{sx + 12:g}" y="{sy + 21:g}">Liner</text>'
        f'<text class="dhost" x="{sx + sw - 12:g}" y="{sy + 21:g}" text-anchor="end">{escape(S.hostname())}</text>'
        f'<g opacity="0">{hide(t_new, dur)}{cover(pid + "a", old, sx + 12, sy + 30, cv)}</g>'
        f'<g>{show(t_new, dur)}{cover(pid + "b", new, sx + 12, sy + 30, cv)}</g>'
        f'<text class="dtitle" x="{sx + 12:g}" y="{ty:g}" opacity="0">{hide(t_new, dur)}{escape(old["title"])}</text>'
        f'<text class="dtitle" x="{sx + 12:g}" y="{ty:g}">{show(t_new, dur)}{escape(new["title"])}</text>'
        f'<text class="dartist" x="{sx + 12:g}" y="{ty + 17:g}" opacity="0">{hide(t_new, dur)}{escape(old["artist"])}</text>'
        f'<text class="dartist" x="{sx + 12:g}" y="{ty + 17:g}">{show(t_new, dur)}{escape(new["artist"])}</text>'
        + pill("warn", "Updating screen", f' opacity="0"', 108).replace("<g class=\"pill warn\" opacity=\"0\">",
                                                                       f'<g class="pill warn" opacity="0">{blink(t_new, t_done, dur)}')
        + pill("ok", "Playing", "", 72).replace('<g class="pill ok">', f'<g class="pill ok">{at("opacity", [(0, "1"), (t_new, "1"), (t_new + 0.004, "0"), (t_done, "0"), (t_done + 0.01, "1")], dur)}')
        + f'<path class="dline" d="M{sx:g} {y + h - 40:g}h{sw:g}"/>{tabs}</g>'
    )


def link(pid: str, d: str, dur: str, t0: float, t1: float, *, cls: str = "") -> str:
    """A request between two things, with one pulse that runs it from t0 to t1."""
    return (
        f'<path class="link {cls}" d="{d}"/>'
        f'<circle class="pulse" r="6" opacity="0">{blink(t0, t1, dur)}'
        f'<animateMotion begin="indefinite" dur="{dur}" path="{d}" keyPoints="0;0;1;1" '
        f'keyTimes="0;{_k(t0)};{_k(t1)};1" calcMode="linear" fill="freeze"/></circle>'
    )


def ticks(items: list[tuple[float, str, str]], y: float, x0: float, x1: float, dur: str) -> str:
    """A baseline of steps that light in turn: (time, value, label)."""
    n = len(items)
    xs = [x0 + (x1 - x0) * i / (n - 1) for i in range(n)]
    out = [f'<path class="tickline" d="M{x0:g} {y:g}H{x1:g}"/>']
    for (t, val, label), x in zip(items, xs):
        anchor = "start" if x == x0 else "end" if x == x1 else "middle"
        out.append(
            f'<circle class="tickring" cx="{x:g}" cy="{y:g}" r="7"/>'
            f'<circle class="tickdot" cx="{x:g}" cy="{y:g}" r="4">{show(t, dur)}</circle>'
            f'<text class="tickval" x="{x:g}" y="{y - 16:g}" text-anchor="{anchor}">{show(t, dur)}{escape(val)}</text>'
            f'<text class="ticklabel" x="{x:g}" y="{y + 24:g}" text-anchor="{anchor}">{escape(label)}</text>')
    return "".join(out)


# --- Hero: a track changes, and the liner notes follow ---------------------------------------------

HERO_T = "4.6s"
# Moments on the hero's one timeline (fractions of HERO_T).
T_TRACK, T_POLL, T_DASH, T_FLASH, T_SETTLE, T_DONE = 0.08, 0.26, 0.30, 0.34, 0.74, 0.86
FLASH_SPAN = T_SETTLE - T_FLASH


def _hero_faces(pid: str, old: dict, new: dict) -> str:
    """Old cover until the flash, the refresh, then the new cover and its lines, one after another."""
    t = HERO_T
    lines = tuple(show(T_SETTLE + 0.02 + 0.025 * i, t) for i in range(4))
    return (
        f'<g opacity="0">{hide(T_FLASH, t)}{face_np(pid + "o", old)}</g>'
        f'<g>{show(T_SETTLE, t)}'
        + face_np(pid + "n", new, text_extra=lines).replace('<g class="np">', '<g class="np">', 1)
        + "</g>"
        + flash(T_FLASH, t, span=FLASH_SPAN)
    )


def _timing_ticks() -> list[tuple[float, str, str]]:
    rows = S.timing()
    notice, total, refresh = rows[0][2], rows[-1][2], rows[4][2]
    return [
        (T_TRACK, "0 s", "the track changes"),
        (T_POLL, f"{notice:g} s", "Liner notices"),
        (T_DASH, "≈ 1 s", "the dashboard shows it"),
        (T_SETTLE, f"{refresh:g} s", "e-paper refresh"),
        (T_DONE, f"{total:g} s", "liner notes, end to end"),
    ]


def _narrow_ticks() -> list[tuple[float, str, str]]:
    """On a phone three stops tell it: the change, the dashboard, the paper."""
    total = S.timing()[-1][2]
    return [
        (T_TRACK, "0 s", "track changes"),
        (T_DASH, "≈ 1 s", "on your phone"),
        (T_DONE, f"{total:g} s", "on the e-paper"),
    ]


HERO_DESC = (
    "A track changes in Volumio 4. Liner notices on its two-second poll and the dashboard on a phone "
    "shows the new track at once, reading Updating screen, while the M5Stack PaperColor's six-color "
    "e-paper flashes through its refresh and settles on the new album cover, title, artist, album "
    "and format line. Then the dashboard reads Playing."
)


def hero(*, narrow: bool = False) -> str:
    cv = S.covers()
    old, new = cv[1], cv[0]
    t = HERO_T
    if narrow:
        w, h = 440, 640
        k = 0.5
        pcx, pcy = 22, 150
        body = (
            f'<rect class="bg" width="{w}" height="{h}"/>'
            + volumio_card("hnv", 20, 18, 400, 84, old, new, t, T_TRACK, compact=True)
            + link("hn1", "M120 102 C 120 128 118 136 118 150", t, T_TRACK + 0.02, T_POLL)
            + _pc(pcx, pcy, k, _hero_faces("hn", old, new), label=False)
            + link("hn2", f"M{pcx + 206 * 1:g} 300 C 262 300 268 290 286 290", t, T_POLL, T_DASH, cls="lan")
            + phone("hnp", 286, 176, 138, 266, old, new, t, T_DASH, T_DONE)
            + f'<text class="cap" x="355" y="470" text-anchor="middle">{escape(S.hostname())}</text>'
            + ticks(_narrow_ticks(), 560, 34, 406, t)
        )
        return svg(w, h, "hero narrow", "heron", "Liner showing a new track on e-paper", HERO_DESC, body)

    w, h = 1040, 520
    body = (
        f'<rect class="bg" width="{w}" height="{h}"/>'
        + volumio_card("hwv", 40, 96, 300, 156, old, new, t, T_TRACK)
        + link("hw1", "M340 174 C 440 174 470 230 570 230", t, T_TRACK + 0.02, T_POLL)
        + f'<text class="cap mono" x="366" y="272">GET /api/v1/getState</text>'
        + f'<text class="cap" x="366" y="292">every {S.poll_s()} s, port {S.volumio_port()}</text>'
        + _pc(560, 28, 0.63, _hero_faces("hw", old, new))
        + link("hw2", "M830 236 C 850 236 856 226 872 226", t, T_POLL, T_DASH, cls="lan")
        + phone("hwp", 872, 96, 150, 290, old, new, t, T_DASH, T_DONE)
        + f'<text class="cap" x="947" y="410" text-anchor="middle">the dashboard, {escape(S.hostname())}</text>'
        + ticks(_timing_ticks(), 482, 40, 1000, t)
    )
    return svg(w, h, "hero wide", "herow", "Liner showing a new track on e-paper", HERO_DESC, body)


# --- Screens: one PaperColor, every screen Liner draws ---------------------------------------------

SCREENS_T = "1.4s"
SCREEN_LIST = [
    ("np", "Now playing"),
    ("setup", "Setup"),
    ("issue", "Can't reach Volumio"),
    ("idle", "Nothing playing"),
    ("saver", "Screensaver"),
]


def screens() -> str:
    """The PaperColor with all five of Liner's screens drawn; site.js shows one at a time and runs
    the refresh flash between them. Without the script the now-playing face shows."""
    faces = {
        "np": face_np("sc", S.covers()[1]),
        "setup": face_setup(),
        "issue": face_issue(),
        "idle": face_idle(),
        "saver": face_saver(),
    }
    screen = "".join(
        f'<g data-face="{k}"{"" if k == "np" else " display=" + chr(34) + "none" + chr(34)}>{v}</g>' for k, v in faces.items()
    ) + flash(0, SCREENS_T, span=1)
    desc = ("An M5Stack PaperColor showing each of Liner's screens: now playing with the album cover, "
            "title, artist, album and format line; setup with two QR codes, one to join Liner-Setup and "
            "one to open setup; Can't reach Volumio with a QR code to the dashboard; Nothing Playing; and "
            "the concentric-ring screensaver in the Spectra inks.")
    return svg(460, 736, "screens", "scr", "Liner's screens on the PaperColor", desc,
               f'<rect class="bg" width="460" height="736"/><g transform="translate(24 34)">{papercolor(screen)}</g>')


# --- Timing: one track change, end to end ----------------------------------------------------------

TIMING_T = "3.2s"


def timing(*, narrow: bool = False) -> str:
    """The README's table as two bars, v1.8 above v1.9, each step its own segment, drawn left to
    right in proportion; the dashboard's marker sits at about a second."""
    rows = S.timing()
    steps, total = rows[:-1], rows[-1]
    t = TIMING_T
    cls = ["notice", "download", "decode", "send", "refresh"]
    short = ["notice", "download", "decode", "dither + send", "e-paper refresh"]
    if narrow:
        w, h, x0, bw = 440, 380, 20, 400
    else:
        w, h, x0, bw = 1040, 330, 150, 800
    scale = bw / max(total[1], total[2])
    out = [f'<rect class="bg" width="{w}" height="{h}"/>']
    for bi, (ver, col) in enumerate((("v1.8", 1), ("v1.9", 2))):
        y = (70 + bi * 120) if not narrow else (84 + bi * 130)
        lab_x = (x0 - 24) if not narrow else x0
        lab_y = (y + 28) if not narrow else (y - 46)
        anchor = "end" if not narrow else "start"
        out.append(f'<text class="barver" x="{lab_x}" y="{lab_y}" text-anchor="{anchor}">{ver}</text>')
        x = x0
        last_right = -1e9
        t0 = 0.08 + bi * 0.36
        for i, row in enumerate(steps):
            v = row[col]
            seg = v * scale
            if seg <= 0:
                continue  # v1.9's cached cover: no segment, and the caption says why
            ts = t0 + 0.3 * sum(r[col] for r in steps[:i]) / total[col]
            te = t0 + 0.3 * sum(r[col] for r in steps[: i + 1]) / total[col]
            out.append(
                f'<rect class="seg {cls[i]}" x="{x:.1f}" y="{y}" width="{seg:.1f}" height="44" rx="3">'
                + at("width", [(0, "0"), (ts, "0"), (te, f"{seg:.1f}")], t) + "</rect>")
            # Every value above its segment; the step's name inside only where it fits whole.
            val = f"{v:g} s"
            half = len(val) * (4.6 if narrow else 3.8)
            cx_ = x + seg / 2
            vy = y - 8 if cx_ - half > last_right + 10 else y - 26  # step up when a neighbour is too close
            last_right = max(last_right, cx_ + half) if vy == y - 8 else last_right
            out.append(f'<text class="segsmall" x="{cx_:.1f}" y="{vy}" text-anchor="middle">{show(te, t)}{val}</text>')
            if seg >= len(short[i]) * 7.6 + 16:
                out.append(f'<text class="seglabel {cls[i]}" x="{x + 8:.1f}" y="{y + 27}">{show(te, t)}{short[i]}</text>')
            x += seg
        out.append(f'<text class="bartotal" x="{x + 10:.1f}" y="{y + 29}">{show(t0 + 0.3, t)}{total[col]:g} s</text>'
                   if not narrow else
                   f'<text class="bartotal" x="{x0 + bw:g}" y="{lab_y}" text-anchor="end">{show(t0 + 0.3, t)}{total[col]:g} s</text>')
    # The dashboard: about a second after the change, in v1.9.
    dx = x0 + 1.0 * scale
    y9 = (70 + 120) if not narrow else (84 + 130)
    out.append(
        f'<g class="dash">{show(0.9, t)}<path class="dashmark" d="M{dx:g} {y9 + 2}V{y9 + 62}"/>'
        f'<text class="dashlabel" x="{dx + 8:g}" y="{y9 + 76}">dashboard shows the new track ≈ 1 s</text></g>')
    saved = total[1] - total[2]
    out.append(f'<text class="cap" x="{x0:g}" y="{h - 26}">{show(0.85, t)}v1.9 saves {saved:.1f} s: a quicker poll and a cover that\'s already cached.</text>'
               if not narrow else
               f'<text class="cap" x="{x0:g}" y="{h - 44}">{show(0.85, t)}v1.9 saves {saved:.1f} s: a quicker poll</text>'
               f'<text class="cap" x="{x0:g}" y="{h - 22}">{show(0.85, t)}and a cover that\'s already cached.</text>')
    desc = (f"Two bars, one per version, split into the README's five steps. v1.8: {', '.join(f'{r[0].lower()} {r[1]:g} s' for r in steps)}, "
            f"{total[1]:g} s in all. v1.9: {', '.join(f'{r[0].lower()} {r[2]:g} s' for r in steps)}, {total[2]:g} s in all. "
            "In v1.9 the dashboard shows the new track after about a second, while the e-paper is still refreshing.")
    return svg(w, h, f"timing {'narrow' if narrow else 'wide'}", "timn" if narrow else "timw",
               "One track change, end to end, v1.8 and v1.9", desc, "".join(out))


# --- Cover cache: four slots, the next two fetched ahead -------------------------------------------

CACHE_T = "3.4s"


def _slot(x: float, y: float, s: float, c: dict | None, pid: str, extra: str = "") -> str:
    inner = cover(pid, c, x + 4, y + 4, s - 8) if c else ""
    return f'<g{extra}><rect class="slot" x="{x:g}" y="{y:g}" width="{s:g}" height="{s:g}" rx="6"/>{inner}</g>'


def cache(*, narrow: bool = False) -> str:
    """The README's two lanes. Album lane: four tracks share one cover, downloaded once. Playlist
    lane: while each track plays, Liner pre-fetches the next two covers into the four-slot cache,
    so the change is a cache hit."""
    cv = S.covers()
    n = S.cache_slots()
    t = CACHE_T
    out = []
    if narrow:
        w, h = 440, 520
        s = 78
    else:
        w, h = 1040, 390
        s = 92
    out.append(f'<rect class="bg" width="{w}" height="{h}"/>')
    # Album lane
    ay = 54 if not narrow else 48
    out.append(f'<text class="lanelabel" x="24" y="{ay - 18}">Album: four tracks, one cover</text>')
    ax = 24
    for i in range(4):
        x = ax + i * (s + 16)
        hit = "download" if i == 0 else "cache hit"
        note = hit if narrow else f"track {i + 1} · {hit}"  # a phone's slot is too narrow for both
        out.append(
            f'<g>{show(0.06 + i * 0.08, t)}' + _slot(x, ay, s, cv[0], f"ca{i}{'n' if narrow else 'w'}")
            + f'<text class="slotnote{" ok" if i else ""}" x="{x + s / 2:g}" y="{ay + s + 18}" text-anchor="middle">{note}</text></g>')
    # The cache itself
    if narrow:
        cy, cx = ay + s + 70, 24
    else:
        cy, cx = 54, 560
    out.append(f'<text class="lanelabel" x="{cx}" y="{cy - 18}">The cache: {n} covers in PSRAM</text>')
    out.append(f'<rect class="cachebox" x="{cx - 8}" y="{cy - 8}" width="{n * (s + 12) + 4}" height="{s + 16}" rx="12"/>')
    order = [cv[0], cv[1], cv[2], None]
    for i in range(n):
        x = cx + i * (s + 12)
        c = order[i]
        extra = f' opacity="1">{show(0.4 + i * 0.1, t)}' if c else ">"
        out.append(_slot(x, cy, s, c, f"cs{i}{'n' if narrow else 'w'}", "").replace("<g>", f"<g{extra}", 1) if c else _slot(x, cy, s, None, ""))
    # Playlist lane: under the cache, each slot below the cache slot its cover lands in.
    py = cy + s + 56 if narrow else ay + s + 104
    px = cx
    # The label sits beside (wide) or under (narrow) the row, clear of the arrows rising into the cache.
    out.append(f'<text class="lanelabel" x="24" y="{py + 12}">Playlist: the next {S.prefetch()} covers,</text>'
               f'<text class="lanelabel" x="24" y="{py + 32}">fetched while this one plays</text>'
               if not narrow else
               f'<text class="lanelabel" x="24" y="{py + s + 46}">Playlist: the next {S.prefetch()} covers, fetched ahead</text>')
    names = ["now", "next", "after"]
    for i in range(3):
        x = px + i * (s + 12)
        out.append(_slot(x, py, s, cv[i], f"cp{i}{'n' if narrow else 'w'}")
                   + f'<text class="slotnote{" ok" if i else ""}" x="{x + s / 2:g}" y="{py + s + 18}" text-anchor="middle">{names[i] if narrow else names[i] + (" · fetched" if i else " · playing")}</text>')
    for i in (1, 2):
        tx = px + i * (s + 12) + s / 2
        d = f"M{tx:g} {py - 6} C {tx - 14:g} {py - 24} {tx - 14:g} {cy + s + 30} {tx:g} {cy + s + 12}"
        out.append(link(f"cl{i}{'n' if narrow else 'w'}", d, t, 0.5 + i * 0.1, 0.66 + i * 0.1))
    if not narrow:
        out.append(f'<text class="cap" x="24" y="{py + 66}">{show(0.92, t)}Each cover is about 35 KB.</text>')
        out.append(f'<text class="cap" x="24" y="{py + 88}">{show(0.92, t)}Going back a track usually hits the cache too.</text>')
        out.append(f'<text class="cap" x="24" y="{py + 110}">{show(0.92, t)}On shuffle, Liner skips the pre-fetch.</text>')
    else:
        out.append(f'<text class="cap" x="24" y="{py + s + 70}">{show(0.92, t)}About 35 KB each. On shuffle, no pre-fetch.</text>')
    desc = ("Album lane: four tracks of one album share a cover, downloaded once, then cache hits. "
            f"The cache keeps {n} covers in PSRAM. Playlist lane: while one track plays, Liner fetches the "
            f"next {S.prefetch()} tracks' covers from Volumio's queue, so the next track change is a cache hit.")
    return svg(w, h, f"cache {'narrow' if narrow else 'wide'}", "cachen" if narrow else "cachew",
               "How Liner caches and pre-fetches album covers", desc, "".join(out))


# --- How it works: the system, and the loop --------------------------------------------------------

HOW_T = "3.6s"


def _box(x, y, w, h, title, lines, cls="", extra=""):
    ls = "".join(f'<text class="boxline" x="{x + 14:g}" y="{y + 44 + i * 18:g}">{escape(l)}</text>' for i, l in enumerate(lines))
    return (f'<g class="node {cls}"{extra}><rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="12"/>'
            f'<text class="boxtitle" x="{x + 14:g}" y="{y + 24:g}">{escape(title)}</text>{ls}</g>')


def how(*, narrow: bool = False) -> str:
    """The schematic from the README: Volumio 4, the wsrv.nl proxy and the streaming CDN, the phone's
    dashboard, all over Wi-Fi into the ESP32-S3, which keeps covers in PSRAM and settings in NVS and
    drives the Spectra 6 panel; buttons on GPIO; and the main loop that never blocks for long."""
    t = HOW_T
    loop = ["read the buttons", "serve the dashboard", f"poll Volumio every {S.poll_s()} s", "redraw on a change"]
    if narrow:
        w, h = 440, 720
        nodes = [
            _box(20, 20, 192, 78, "Volumio 4", [f":{S.volumio_port()} REST API"], "src"),
            _box(228, 20, 192, 78, "wsrv.nl", ["re-encodes covers"], "src"),
            _box(20, 112, 400, 60, "Phone or laptop", [f"dashboard at {S.hostname()}"], "src"),
            _box(20, 236, 400, 132, "ESP32-S3", ["16 MB flash · 8 MB PSRAM", f"{S.cache_slots()} covers in PSRAM", "settings in NVS"], "chip"),
            _box(20, 432, 190, 78, "Spectra 6 panel", [f"{PW}×{PH}, six inks"], "out"),
            _box(230, 432, 190, 78, "Buttons", ["GPIO 1, 10, 9"], "out"),
        ]
        links = [
            link("hn1", "M116 98 V 236", t, 0.12, 0.3),
            link("hn2", "M324 98 V 236", t, 0.2, 0.38),
            link("hn3", "M220 172 V 236", t, 0.28, 0.44),
            link("hn4", "M115 368 V 432", t, 0.5, 0.64, cls="out"),
            link("hn5", "M325 432 V 368", t, 0.46, 0.6, cls="out"),
        ]
        ringy, ringx = 610, 220
    else:
        w, h = 1040, 470
        nodes = [
            _box(30, 40, 230, 84, "Volumio 4", [f"REST API, port {S.volumio_port()}", "getState · getQueue · commands"], "src"),
            _box(30, 150, 230, 84, "wsrv.nl image proxy", ["streaming art → baseline JPEG", "400 × 400"], "src"),
            _box(30, 260, 230, 66, "Phone, tablet or laptop", [f"the dashboard, {S.hostname()}"], "src"),
            _box(370, 100, 280, 170, "ESP32-S3", ["16 MB flash · 8 MB octal PSRAM", f"PSRAM: {S.cache_slots()} cached covers", "NVS: Wi-Fi, Volumio host, options", "web server · captive DNS · OTA"], "chip"),
            _box(760, 70, 250, 84, "Spectra 6 e-paper", [f"{PW} × {PH}, six inks", "refreshes on its own"], "out"),
            _box(760, 190, 250, 66, "Buttons", ["top GPIO1 · up GPIO10 · down GPIO9"], "out"),
        ]
        links = [
            link("hw1", "M260 82 C 320 82 320 150 370 150", t, 0.1, 0.28),
            link("hw2", "M260 192 C 310 192 320 185 370 185", t, 0.18, 0.34),
            link("hw3", "M260 293 C 320 293 320 230 370 230", t, 0.26, 0.42),
            link("hw4", "M650 140 C 700 140 710 112 760 112", t, 0.5, 0.64, cls="out"),
            link("hw5", "M760 223 C 710 223 700 215 650 215", t, 0.44, 0.58, cls="out"),
        ]
        ringy, ringx = 390, 510
    # The main loop, as a ring of four steps that light in turn.
    r = 62 if narrow else 54
    pts = [(ringx, ringy - r), (ringx + r * 1.9, ringy), (ringx, ringy + r), (ringx - r * 1.9, ringy)]
    ring = [f'<ellipse class="loop" cx="{ringx}" cy="{ringy}" rx="{r * 1.9:g}" ry="{r}"/>',
            f'<text class="looptitle" x="{ringx}" y="{ringy + 5}" text-anchor="middle">the main loop</text>']
    for i, ((x, y), label) in enumerate(zip(pts, loop)):
        ty = y - 12 if i == 0 else y + 26 if i == 2 else y + 5
        tx = x + 14 if i == 1 else x - 14 if i == 3 else x
        anchor = "start" if i == 1 else "end" if i == 3 else "middle"
        if narrow and i in (1, 3):
            ty, tx, anchor = (y - 14, x, "middle")
        ring.append(f'<circle class="loopdot" cx="{x:g}" cy="{y:g}" r="7"/>'
                    f'<circle class="loopon" cx="{x:g}" cy="{y:g}" r="4">{show(0.66 + i * 0.07, t)}</circle>'
                    f'<text class="looplabel" x="{tx:g}" y="{ty:g}" text-anchor="{anchor}">{escape(label)}</text>')
    if not narrow:
        ring.append(f'<path class="link faint" d="M510 270 V 336"/>')
    else:
        ring.append(f'<path class="link faint" d="M220 510 V 548"/>')
    desc = ("Liner's schematic: Volumio 4's REST API, the wsrv.nl image proxy and the phone's dashboard "
            f"reach the ESP32-S3 over Wi-Fi; it keeps {S.cache_slots()} covers in PSRAM and its settings in NVS, "
            "drives the Spectra 6 e-paper panel and reads three buttons. Its main loop reads the buttons, serves "
            f"the dashboard, polls Volumio every {S.poll_s()} seconds and redraws only when the track changes.")
    body = f'<rect class="bg" width="{w}" height="{h}"/>' + "".join(links) + "".join(nodes) + "".join(ring)
    return svg(w, h, f"how {'narrow' if narrow else 'wide'}", "hown" if narrow else "howw", "How Liner works", desc, body)


# --- Setup: four steps, from QR codes to now playing -----------------------------------------------

SETUP_T = "3.4s"


def setup(*, narrow: bool = False) -> str:
    """The README's setup flow: Liner shows two QR codes; scanning the first joins Liner-Setup; the
    setup page opens by itself to pick your Wi-Fi; Liner joins it and shows now playing."""
    t = SETUP_T
    ap = S.setup_ap()
    labels = [
        ("Liner shows two QR codes", "on first boot"),
        (f"Scan one: join {ap}", "an open setup network"),
        ("The setup page opens", "pick your Wi-Fi and Volumio"),
        ("Liner joins and plays", f"then it's at {S.hostname()}"),
    ]
    k = 0.34 if not narrow else 0.28
    pw, ph = BODY_W * k, BODY_H * k
    cols = 4 if not narrow else 2
    cw = 1040 / 4 if not narrow else 220
    rh = ph + 100
    w = 1040 if not narrow else 440
    h = (ph + 120) if not narrow else 2 * rh + 30
    out = [f'<rect class="bg" width="{w}" height="{h}"/>']
    wifi_ui = (
        '<g class="mini"><rect class="pscreen" x="0" y="0" width="120" height="220" rx="14"/>'
        '<text class="dhead" x="12" y="24">Wi-Fi</text>'
        + "".join(
            f'<rect class="row{" on" if i == 1 else ""}" x="10" y="{40 + i * 30}" width="100" height="24" rx="6"/>'
            f'<text class="rowt" x="18" y="{56 + i * 30}">{n}</text>'
            for i, n in enumerate(("Home-5G", ap, "Guest")))
        + "</g>")
    page_ui = (
        '<g class="mini"><rect class="pscreen" x="0" y="0" width="120" height="220" rx="14"/>'
        '<text class="dhead" x="12" y="24">Liner setup</text>'
        '<text class="rowt" x="12" y="50">Network</text><rect class="field" x="10" y="56" width="100" height="22" rx="5"/>'
        '<text class="rowt" x="12" y="96">Volumio host</text><rect class="field" x="10" y="102" width="100" height="22" rx="5"/>'
        f'<text class="fieldt" x="16" y="117">{escape(S.volumio_default())}</text>'
        '<rect class="save" x="10" y="140" width="100" height="26" rx="13"/><text class="savet" x="60" y="157" text-anchor="middle">Save</text></g>')
    for i, (head, sub) in enumerate(labels):
        col, row = (i, 0) if not narrow else (i % 2, i // 2)
        cx = cw * col + cw / 2
        top = 20 + row * rh
        g = f'<g>{show(0.08 + i * 0.2, t)}'
        if i in (0, 3):
            screen = face_setup() if i == 0 else face_np(f"su{'n' if narrow else 'w'}", S.covers()[0])
            g += _pc(cx - pw / 2, top + 6, k, screen, label=False)
        else:
            sk = (ph - 10) / 220
            ui = wifi_ui if i == 1 else page_ui
            g += (f'<g transform="translate({cx - 60 * sk - 6:g} {top + 4}) scale({sk:.4f})">'
                  f'<rect class="pbody" x="-6" y="-6" width="132" height="232" rx="18"/>{ui}</g>')
        g += (f'<text class="stepn" x="{cx:g}" y="{top + ph + 34:g}" text-anchor="middle">{i + 1:02d}</text>'
              f'<text class="stephead" x="{cx:g}" y="{top + ph + 56:g}" text-anchor="middle">{escape(head)}</text>'
              f'<text class="stepsub" x="{cx:g}" y="{top + ph + 74:g}" text-anchor="middle">{escape(sub)}</text></g>')
        out.append(g)
    desc = ("Setup in four steps: Liner shows two QR codes on its e-paper; scanning the first joins "
            f"{ap}; the setup page opens by itself to pick your Wi-Fi and Volumio host; Liner joins your "
            "Wi-Fi and shows now playing.")
    return svg(w, h, f"setupflow {'narrow' if narrow else 'wide'}", "setn" if narrow else "setw", "Setting up Liner", desc, "".join(out))


# --- The dashboard: one page, three tabs -----------------------------------------------------------

DASH_T = "3.6s"


def dashboard(*, narrow: bool = False) -> str:
    """The dashboard's three tabs, from the README's table, on a phone: Now with the status pill,
    Settings with its three switches, Help. The phone lands on Now."""
    t = DASH_T
    c = S.covers()[0]
    tabs = [r[0].strip("*") for r in S.dashboard_tabs()]
    pw, ph = 230, 440
    sx, sy, sw = 8, 8, pw - 16
    # Now
    now = (
        f'<g class="tabface">' + cover("dbn" + ("n" if narrow else "w"), c, sx + 14, sy + 44, sw - 28)
        + f'<text class="dtitle big" x="{sx + 14}" y="{sy + 44 + sw - 28 + 30}">{escape(c["title"])}</text>'
        f'<text class="dartist" x="{sx + 14}" y="{sy + 44 + sw - 28 + 50}">{escape(c["artist"])} · {escape(c["album"])}</text>'
        f'<text class="dmeta" x="{sx + 14}" y="{sy + 44 + sw - 28 + 70}">{escape(c["meta"])}</text>'
        f'<g class="pill ok"><rect x="{sx + 14}" y="{sy + 44 + sw - 28 + 82}" width="72" height="20" rx="10"/>'
        f'<circle cx="{sx + 26}" cy="{sy + 44 + sw - 28 + 92}" r="3.5"/><text x="{sx + 35}" y="{sy + 44 + sw - 28 + 96}">Playing</text></g></g>'
    )
    sw_rows = ["OTA updates", "Idle screensaver", "Password protection"]
    settings = '<g class="tabface">' + "".join(
        f'<text class="rowt big" x="{sx + 16}" y="{sy + 70 + i * 46}">{n}</text>'
        f'<rect class="switch{" on" if i < 2 else ""}" x="{sx + sw - 60}" y="{sy + 56 + i * 46}" width="40" height="22" rx="11"/>'
        f'<circle class="knob" cx="{sx + sw - (31 if i < 2 else 49)}" cy="{sy + 67 + i * 46}" r="8"/>'
        for i, n in enumerate(sw_rows)) + (
        f'<text class="rowt big" x="{sx + 16}" y="{sy + 220}">Wi-Fi &amp; Volumio</text>'
        f'<rect class="field" x="{sx + 16}" y="{sy + 232}" width="{sw - 32}" height="26" rx="6"/>'
        f'<text class="rowt big" x="{sx + 16}" y="{sy + 290}">Scan to open</text>'
        + qr(1, sx + sw / 2 - 45, sy + 302, 90) + "</g>")
    helps = ["The screen looks frozen", "The QR screen", "Missing album art", "Wi-Fi trouble", "OTA", "Forgot the password"]
    helpf = '<g class="tabface">' + "".join(
        f'<rect class="row" x="{sx + 14}" y="{sy + 50 + i * 44}" width="{sw - 28}" height="34" rx="8"/>'
        f'<text class="rowt big" x="{sx + 26}" y="{sy + 72 + i * 44}">{h}</text>' for i, h in enumerate(helps)) + "</g>"
    faces = [now, settings, helpf]
    # Order of the tour: Settings, Help, then back to Now, which is the final frame.
    windows = {1: (0.08, 0.38), 2: (0.40, 0.70)}
    body_faces = ""
    for i, f in enumerate(faces):
        if i == 0:
            body_faces += f'<g>{at("opacity", [(0, "0"), (0.72, "0"), (0.73, "1")], t)}{f}</g>'
        else:
            a, b = windows[i]
            body_faces += f'<g opacity="0">{blink(a, b, t)}{f}</g>'
    tabx = [sx + sw * (i + 0.5) / 3 for i in range(3)]
    under = (f'<rect class="tabbar" x="{tabx[0] - 26:g}" y="{ph - 22}" width="52" height="3" rx="1.5">'
             + at("x", [(0, f"{tabx[1] - 26:g}"), (0.08, f"{tabx[1] - 26:g}"), (0.40, f"{tabx[2] - 26:g}"), (0.72, f"{tabx[0] - 26:g}")], t, ease=True)
             + "</rect>")
    phone_svg = (
        f'<rect class="pbody" width="{pw}" height="{ph}" rx="30"/>'
        f'<rect class="pscreen" x="{sx}" y="{sy}" width="{sw}" height="{ph - 16}" rx="23"/>'
        f'<text class="dhead big" x="{sx + 16}" y="{sy + 30}">Liner</text>'
        f'<text class="dhost" x="{sx + sw - 16}" y="{sy + 30}" text-anchor="end">{escape(S.hostname())}</text>'
        f"{body_faces}"
        f'<path class="dline" d="M{sx} {ph - 52}h{sw}"/>'
        + "".join(f'<text class="dtab" x="{x:g}" y="{ph - 30}" text-anchor="middle">{escape(n)}</text>' for x, n in zip(tabx, tabs))
        + under
    )
    if narrow:
        w, h = 440, 520
        body = f'<rect class="bg" width="{w}" height="{h}"/><g transform="translate(105 30)">{phone_svg}</g>'
        notes = ""
    else:
        w, h = 1040, 520
        notes = "".join(
            f'<g>{show(a, t)}<text class="notehead" x="560" y="{120 + i * 120}">{escape(tabs[k])}</text>'
            f'<text class="note" x="560" y="{144 + i * 120}">{escape(line)}</text></g>'
            for i, (k, a, line) in enumerate((
                (1, 0.1, "Three switches that apply as soon as you tap them, and a QR code."),
                (2, 0.42, "Answers for a frozen-looking screen, Wi-Fi trouble and more."),
                (0, 0.74, "The track, a status pill and the device's details."),
            )))
        body = f'<rect class="bg" width="{w}" height="{h}"/><g transform="translate(260 40)">{phone_svg}</g>{notes}'
    desc = ("Liner's dashboard on a phone, with bottom tabs Now, Settings and Help. Settings shows switches "
            "for OTA updates, Idle screensaver and Password protection, a Wi-Fi and Volumio form and a Scan to open "
            "QR code; Help lists answers; Now shows the album cover, the track and a Playing pill.")
    return svg(w, h, f"dash {'narrow' if narrow else 'wide'}", "dashn" if narrow else "dashw", "Liner's dashboard", desc, body)


# --- Small icons for the feature cards ------------------------------------------------------------

ICONS = {
    "paper": '<rect x="11" y="5" width="22" height="34" rx="3"/><rect x="14" y="9" width="16" height="14"/><path d="M14 28h16M14 33h10"/>',
    "redraw": '<path d="M34 16a12 12 0 1 0 2 9"/><path d="M35 8v8h-8"/>',
    "cache": '<rect x="6" y="12" width="12" height="12" rx="2"/><rect x="20" y="12" width="12" height="12" rx="2"/><path d="M36 18h4M6 30h28"/>',
    "dash": '<rect x="13" y="5" width="18" height="34" rx="4"/><path d="M17 33h10M17 12h10v10H17z"/>',
    "qr": '<path d="M7 7h11v11H7zM26 7h11v11H26zM7 26h11v11H7zM26 26h4v4h-4zM33 33h4v4h-4zM26 33h4"/>',
    "buttons": '<rect x="10" y="6" width="24" height="32" rx="5"/><path d="M6 14v6M6 24v6M18 3h8"/>',
    "ota": '<path d="M22 30V10M15 17l7-7 7 7"/><path d="M8 28a14 14 0 0 0 28 0"/>',
    "saver": '<circle cx="22" cy="22" r="15"/><circle cx="22" cy="22" r="9"/><circle cx="22" cy="22" r="3"/>',
}


def icon(name: str) -> str:
    return f'<svg class="ico" viewBox="0 0 44 44" aria-hidden="true" focusable="false">{ICONS[name]}</svg>'


# --- Light-mode palette, for the still social card (rsvg has no var()) -----------------------------

LIGHT = {
    "--bg": "#f2f0e9", "--panel": "#faf9f5", "--ink": "#161514", "--stone": "#5f5d57",
    "--rule": "#d8d4c9", "--accent": "#2f5aa8", "--accent-ink": "#24498c", "--desk": "#e7dcc8",
}


def social_card(stats: list[tuple[int, str]]) -> str:
    L = LIGHT
    cells = []
    for i, (n, label) in enumerate(stats):
        x = 70 + i * 170
        cells.append(
            f'<text x="{x}" y="534" font-family="Schibsted Grotesk" font-weight="700" font-size="46" fill="{L["--ink"]}">{n}</text>'
            f'<text x="{x}" y="564" font-family="JetBrains Mono" font-size="14" fill="{L["--stone"]}">{escape(label)}</text>')
    c = S.covers()[0]
    device = f'<g transform="translate(862 60) scale(0.74)">{papercolor(face_np("og", c))}</g>'
    stripe = "".join(f'<rect x="{70 + i * 58}" y="300" width="58" height="8" fill="{INK[n]}"/>'
                     for i, n in enumerate(("black", "white", "yellow", "red", "blue", "green")))
    grain = DEFS[DEFS.index('<filter id="grain"'):DEFS.index("</defs>")]
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">'
        f"<defs>{grain}</defs>"
        f"<style>{OG_CSS}</style>"
        f'<rect width="1200" height="630" fill="{L["--bg"]}"/>'
        f'<rect x="800" width="400" height="630" fill="{L["--desk"]}"/>'
        f'<path d="M800 0V630" stroke="{L["--rule"]}"/>'
        f'<g transform="translate(70 62)" fill="{L["--ink"]}"><svg width="33" height="37" viewBox="{RYOPS_BOX}"><path d="{RYOPS_PATH}"/></svg></g>'
        f'<text x="116" y="91" font-family="Schibsted Grotesk" font-weight="650" font-size="26" fill="{L["--ink"]}">ry-ops.dev</text>'
        f'<text x="70" y="214" font-family="Schibsted Grotesk" font-weight="700" font-size="112" letter-spacing="-4" fill="{L["--ink"]}">Liner</text>'
        f'<text x="70" y="270" font-family="Source Serif 4" font-size="32" fill="{L["--ink"]}">Liner notes for whatever Volumio is playing,</text>'
        + stripe
        + f'<text x="70" y="352" font-family="Source Serif 4" font-size="32" fill="{L["--ink"]}">on six-color e-paper.</text>'
        f'<text x="70" y="398" font-family="Source Serif 4" font-size="22" fill="{L["--stone"]}">M5Stack PaperColor · Volumio 4 · a dashboard on your phone</text>'
        f'<path d="M70 474H760" stroke="{L["--rule"]}"/>'
        + "".join(cells) + device
        + f'<text x="1160" y="610" text-anchor="end" font-family="JetBrains Mono" font-size="14" fill="{L["--stone"]}">m5stack-lab.github.io/Liner</text>'
        + "</svg>"
    )


# The scene paint the social card needs (librsvg reads a <style> block but no CSS variables).
OG_CSS = (
    f".body{{fill:#f3f2ee;stroke:#cfcfca;stroke-width:2}}.bezel{{fill:#e5e5e1}}.btn{{fill:#9a9a95}}.btn.side{{fill:#cfcfca}}"
    f".devlabel{{font:600 12px 'Schibsted Grotesk';letter-spacing:4px;fill:#a3a39e}}.shadow{{fill:#000;opacity:.13}}"
    f".ep{{fill:{PAPER}}}.dith{{fill:url(#dither)}}.ept{{font-family:'Schibsted Grotesk';fill:#1a1a1a}}.ept.b{{font-weight:700}}"
    f".ept.dim{{fill:#444}}.ept.c{{text-anchor:middle}}.qrbg{{fill:#fff}}.qrm{{fill:#1a1a1a}}"
)
