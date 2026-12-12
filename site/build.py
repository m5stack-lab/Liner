"""Build Liner's GitHub Pages site: python3 site/build.py [OUTDIR] (default: _site).

Standard library only, so the Pages workflow needs nothing but Python. It writes one page,
index.html, whose facts come from the repository through site/source.py: the README's sections and
tables, ROADMAP.md, and the firmware's own constants (src/main.cpp, include/config.h): version,
panel size, poll interval, cover cache, setup network, the words each screen draws. The pictures
(site/art.py) are the product's own: the PaperColor and its screens as the firmware lays them out,
the example covers and QR codes from Liner's README art, and the dashboard in its own colours.

ry-ops copy is first person singular. Liner's README is already written that way (it says "Liner"
and "you", never "we"), so the FAQ quotes it word for word and site/test_site.py checks every
answer is in the repo. The site has no releases page or feed: the repo keeps no CHANGELOG, so the
versions shown come from the README's "What's new" list and ROADMAP.md (noted in the PR).

Liner lives in m5stack-lab, ry-ops' org for unofficial M5Stack projects. The page says so in the
hero, the footer and the structured data: ry-ops made it, M5Stack didn't.

python3 site/build.py --og redraws site/og.png from site/art.py (rsvg-convert, or librsvg through
ctypes) and stamps site/og.json; site/test_site.py fails when the stamp is stale. site/PLAYBOOK.md
is the benchmark every ry-ops project site matches.
"""

from __future__ import annotations

import base64
import hashlib
import html
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import art  # noqa: E402
import source as S  # noqa: E402

NAME = "Liner"
SLUG = "m5stack-lab/Liner"
SITE = "https://m5stack-lab.github.io/Liner/"
REPO = "https://github.com/m5stack-lab/Liner"
ORG_URL = "https://github.com/m5stack-lab"
BLOB = REPO + "/blob/main/"
TREE = REPO + "/tree/main/"
RELEASES = REPO + "/releases"
BRAND = "ry-ops"
BRAND_URL = "https://ry-ops.dev"
TITLE = "Liner: now-playing liner notes for Volumio 4, on six-color e-paper"
DESC = ("Liner turns an M5Stack PaperColor into liner notes for Volumio 4: album art, title, artist and "
        "format line on six-color e-paper, plus a phone dashboard.")
UNOFFICIAL = "An unofficial M5Stack project, not affiliated with M5Stack."
STAR = art.STAR

# Each README section maps to the question it answers and its anchor on the page. A README section
# that isn't listed here fails the build, so a new section can't silently go missing.
QUESTIONS = {
    "What's new in v1.10": ("new", "What's new in Liner 1.10?"),
    "Built for Volumio 4": ("volumio", "Which Volumio does Liner work with?"),
    "The dashboard": ("dashboard", "What's on Liner's dashboard?"),
    "One track change, end to end": ("timing", "How long does a track change take?"),
    "Album art": ("art", "How does Liner get album art onto e-paper?"),
    "How it works": ("how", "How does Liner work?"),
    "Setup": ("setup", "How do I set up Liner?"),
    "Controls": ("controls", "What do the buttons do?"),
    "Hardware": ("hardware", "What hardware does Liner run on?"),
    "Known limitations": ("limits", "What doesn't Liner do yet?"),
}

# Anchors for bands that aren't README sections.
EXTRA = {
    "what": "What is Liner?",
    "screens": "What does Liner show on the e-paper?",
    "safety": "How does Liner keep its dashboard safe?",
    "roadmap": "What's next for Liner?",
    "faq": "Liner FAQ",
}

# FAQ answers are passages from the README and ROADMAP.md, word for word. Liner's docs carry no
# we/our/us, so the first-person site shows them as they stand; site/test_site.py checks each.
FAQ = [
    ("Does Liner need a Volumio plugin?",
     "Liner talks to Volumio 4's REST API on port 3000 and needs no Volumio plugin."),
    ("Which music services does Liner work with?",
     "Volumio presents every source (local library, Tidal, Spotify, internet radio and more) through this one "
     "interface, so Liner doesn't need to know which service is playing."),
    ("Is album art verified for every service?",
     "Only the Tidal album-art path is verified; local files, Spotify and other services are untested "
     "(see `resolveAlbumArtUrl()`)."),
    ("Why doesn't the e-paper change the instant a track does?",
     "The refresh is the Spectra 6 panel's own cycle, so Liner can't shorten it. The dashboard no longer waits for it."),
    ("Does the dashboard need the internet?",
     "It's one page served from Liner's flash. It works without the internet."),
    ("Does opening the dashboard add load on Volumio?",
     "The dashboard reads the same state the e-paper uses, so opening it doesn't add any requests to Volumio."),
    ("Is the dashboard password on by default?",
     "The dashboard password is optional and off by default, and OTA has no password."),
    ("How do I remove a forgotten dashboard password?",
     "Forgot it? Hold the device's **top button for 5 seconds**: the password is removed and the screen confirms it."),
    ("How do I switch Liner to another Wi-Fi network?",
     "**Setup mode** starts on first boot, when a saved network fails to connect, or whenever you press the "
     "**top button** (which disconnects first, so it doubles as \"switch networks\")."),
    ("How does Liner have the next cover ready?",
     "Liner keeps the last **4 covers** in PSRAM (about 35 KB each). Every track of an album shares one cover, "
     "so the album downloads it once."),
    ("Where does the name come from?",
     "The name is a nod to *liner notes*: the printed text and art that ship inside an album's packaging. "
     "Liner recreates them on e-paper."),
]


# --- Markdown (only what the quoted passages and tables need) -----------------------------------

ITALIC = r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])"
ANCHORS = {a for a, _ in list(QUESTIONS.values())} | set(EXTRA)


def _link(url: str) -> str:
    if url.startswith(("http://", "https://")):
        return url
    if url.startswith("#"):
        return url if url[1:] in ANCHORS else BLOB + "README.md" + url
    path = url.split("#")[0]
    return (TREE if (ROOT / path).is_dir() else BLOB) + url


def inline(md: str) -> str:
    codes: list[str] = []

    def stash(m: re.Match) -> str:
        codes.append(f"<code>{html.escape(m.group(1))}</code>")
        return f"\x00{len(codes) - 1}\x00"

    s = re.sub(r"`([^`]+)`", stash, md)
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*\*(.+?)\*\*\*", r"<strong><em>\1</em></strong>", s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(ITALIC, r"<em>\1</em>", s)
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)",
               lambda m: f'<a href="{html.escape(_link(html.unescape(m.group(2))))}">{m.group(1)}</a>', s)
    return re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], s)


def plain(md: str) -> str:
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", md)
    s = s.replace("***", "").replace("**", "").replace("`", "")
    s = re.sub(ITALIC, r"\1", s)
    return re.sub(r"\s+", " ", s).strip()


def code_block(code: str, lang: str = "") -> str:
    cls = f' class="language-{lang}"' if lang else ""
    return f"<pre><code{cls}>{html.escape(code)}</code></pre>"


def sentence(md: str) -> str:
    md = md.strip()
    return md if md.endswith((".", "!", "?", ")")) else md + "."


# --- Shared page parts --------------------------------------------------------------------------

CSS = (HERE / "style.css").read_text() + (HERE / "liner.css").read_text()
FONT = "fonts/schibsted-grotesk-latin-wght-normal.woff2"
ORG_ID = SITE + "#ry-ops"
LAB_ID = SITE + "#m5stack-lab"
APP_ID = SITE + "#app"
ORG = {
    "@type": "Organization", "@id": ORG_ID, "name": BRAND, "url": BRAND_URL,
    "logo": {"@type": "ImageObject", "url": SITE + "ry-ops.png", "width": 512, "height": 512},
    "sameAs": ["https://github.com/ry-ops"],
}  # fmt: skip
LAB = {
    "@type": "Organization", "@id": LAB_ID, "name": "m5stack-lab", "url": ORG_URL,
    "description": "Unofficial M5Stack projects by ry-ops, not affiliated with M5Stack.",
    "founder": {"@id": ORG_ID},
}  # fmt: skip
THEME_JS = (
    'try{var t=localStorage.getItem("theme");if(t)document.documentElement.dataset.theme=t;'
    'if(localStorage.getItem("motion")==="off")document.documentElement.classList.add("still")}catch(e){}'
    'document.documentElement.classList.add("js")'
)


def csp() -> str:
    digest = base64.b64encode(hashlib.sha256(THEME_JS.encode()).digest()).decode()
    return (
        f"default-src 'self'; script-src 'self' 'sha256-{digest}'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; font-src 'self'; connect-src https://api.github.com; object-src 'none'; "
        "frame-src 'none'; base-uri 'self'; form-action 'none'"
    )


def ld_script(graph: list[dict]) -> str:
    blob = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False)
    return '<script type="application/ld+json">' + blob.replace("</", "<\\/") + "</script>"


OG_ALT = ("Liner by ry-ops: an M5Stack PaperColor showing an album cover, title, artist and format line "
          "on six-color e-paper, with the counts of its inks, cached covers, pre-fetched covers and poll seconds.")


def head(*, title: str, desc: str, url: str, depth: int, graph: list[dict], robots: str = "") -> str:
    up = "../" * depth
    css = CSS.replace("url(fonts/", f"url({up}fonts/")
    robots = robots or "index, follow, max-image-preview:large, max-snippet:-1"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{csp()}">
<meta name="referrer" content="strict-origin-when-cross-origin">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="canonical" href="{url}">
<meta name="robots" content="{robots}">
<meta name="author" content="{BRAND}">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" media="(prefers-color-scheme: light)" content="#f2f0e9">
<meta name="theme-color" media="(prefers-color-scheme: dark)" content="#181715">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{NAME} by {BRAND}">
<meta property="og:locale" content="en_US">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}og.png">
<meta property="og:image:type" content="image/png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{html.escape(OG_ALT)}">
<meta property="og:logo" content="{SITE}ry-ops.png">
<meta property="article:author" content="{BRAND_URL}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{html.escape(title)}">
<meta name="twitter:description" content="{html.escape(desc)}">
<meta name="twitter:image" content="{SITE}og.png">
<meta name="twitter:image:alt" content="{html.escape(OG_ALT)}">
<link rel="icon" href="{up}favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{up}ry-ops.png">
<link rel="manifest" href="{up}site.webmanifest">
<link rel="author" href="{BRAND_URL}">
<link rel="alternate" type="text/plain" title="llms.txt" href="{up}llms.txt">
<link rel="alternate" type="application/json" title="Liner, as JSON" href="{up}liner.json">
<link rel="preload" href="{up}{FONT}" as="font" type="font/woff2" crossorigin>
<script>{THEME_JS}</script>
{ld_script(graph)}
<style>{css}</style>
<script src="{up}site.js" defer></script>
</head>"""


NAV = [
    ("#screens", "Screens", True),
    ("#timing", "Timing", True),
    ("#dashboard", "Dashboard", False),
    ("#setup", "Setup", False),
    ("#faq", "FAQ", False),
]

# Liner's mark: the PaperColor's outline, a cover square and two text lines (the liner notes).
LOGO_PATHS = ('<rect x="9" y="3" width="26" height="38" rx="5"/><rect x="13" y="8" width="18" height="16" rx="1.5"/>'
              '<path d="M13 29h18M13 34h11"/>')


def liner_logo() -> str:
    return ('<svg class="logo" viewBox="0 0 44 44" aria-hidden="true" focusable="false">'
            f'<g fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round">{LOGO_PATHS}</g></svg>')


def header() -> str:
    out = []
    for href, label, opt in NAV:
        out.append(f'<li{" class=opt" if opt else ""}><a href="{href}">{label}</a></li>')
    return f"""<body>
<a class="skip" href="#main">Skip to content</a>
{art.DEFS}
<header class="top">
<div class="wrap">
<a class="by" href="{BRAND_URL}" title="ry-ops.dev">{art.ryops("mark", "ry-ops")}</a>
<span class="sep" aria-hidden="true">/</span>
<a class="brand" href="./">{liner_logo()}<span>{NAME}</span></a>
<nav aria-label="Main"><ul>
{chr(10).join(out)}
</ul></nav>
<a class="star" href="{REPO}" title="Star {NAME} on GitHub">{STAR}<span class="w">Star</span><span class="n" data-stars="{SLUG}"></span></a>
<button class="toggle" type="button" aria-label="Dark theme" aria-pressed="false">{art.SUN}{art.MOON}</button>
</div>
</header>"""


def share(url: str, text: str) -> str:
    u, t = quote(url, safe=""), quote(text, safe="")
    links = [
        ("X", f"https://x.com/intent/tweet?text={t}&url={u}"),
        ("LinkedIn", f"https://www.linkedin.com/sharing/share-offsite/?url={u}"),
        ("Bluesky", f"https://bsky.app/intent/compose?text={t}%20{u}"),
        ("Hacker News", f"https://news.ycombinator.com/submitlink?u={u}&t={t}"),
        ("Reddit", f"https://www.reddit.com/submit?url={u}&title={t}"),
    ]
    a = "".join(
        f'<a href="{html.escape(h)}" target="_blank" rel="noopener noreferrer">{n}<span class="sr"> (opens in a new tab)</span></a>'
        for n, h in links)
    return (
        f'<aside class="share" aria-label="Share this page"><span class="lbl">Share</span>{a}'
        f'<button class="copylink" type="button" data-url="{url}">Copy link</button>'
        f'<button class="native" type="button" data-url="{url}">Share…</button>'
        f'<a class="star" href="{REPO}">{STAR}Star on GitHub<span class="n" data-stars="{SLUG}"></span></a></aside>'
    )


def footer() -> str:
    project = [
        ("Source on GitHub", REPO),
        ("README", BLOB + "README.md"),
        ("Roadmap", BLOB + "ROADMAP.md"),
        ("Releases", RELEASES),
        ("Firmware (main.cpp)", BLOB + "src/main.cpp"),
        ("m5stack-lab", ORG_URL),
    ]
    machine = [
        ("llms.txt", "llms.txt"),
        ("llms-full.txt", "llms-full.txt"),
        ("liner.json", "liner.json"),
        ("sitemap.xml", "sitemap.xml"),
    ]
    upstream = [
        ("Volumio", "https://volumio.com/"),
        ("M5Stack PaperColor", "https://docs.m5stack.com/en/core/PaperColor"),
        ("M5Unified", "https://github.com/m5stack/M5Unified"),
        ("M5GFX", "https://github.com/m5stack/M5GFX"),
        ("PlatformIO", "https://platformio.org/"),
        ("wsrv.nl", "https://wsrv.nl/"),
    ]

    def col(title: str, links: list[tuple[str, str]]) -> str:
        lis = "".join(f'<li><a href="{h}">{t}</a></li>' for t, h in links)
        return f"<div><h2>{title}</h2><ul>{lis}</ul></div>"

    return f"""<footer>
<div class="wrap">
{share(SITE, TITLE)}
<div class="cols">
<div class="me">
<a class="by big" href="{BRAND_URL}">{art.ryops("mark")}<span>ry-ops</span></a>
<p>Hi, I'm Ryan, and ry-ops is the name I make things under. I build small tools for gadgets I own and share them openly, so anyone can see how they work. Liner is one of my side projects for M5Stack devices, kept with the others in <a href="{ORG_URL}">m5stack-lab</a>. M5Stack makes the hardware, but it doesn't make Liner. You'll find more of my work at <a href="{BRAND_URL}">ry-ops.dev</a>.</p>
<p>This page rebuilds itself from Liner's own instructions and code every time I make a change, so it always matches the latest version.</p>
</div>
{col("Project", project)}
{col("Built on", upstream)}
{col("For machines", machine)}
</div>
<p class="legal">Liner by <a href="{BRAND_URL}">ry-ops</a>, part of <a href="{ORG_URL}">m5stack-lab</a>. {UNOFFICIAL} Fonts: Schibsted Grotesk, Source Serif 4 and JetBrains Mono (SIL Open Font License). M5Stack and PaperColor are trademarks of M5Stack Technology Co., Ltd.; Volumio is a trademark of Volumio S.r.l.; E Ink and Spectra are trademarks of E Ink Holdings Inc.; TIDAL and Spotify are trademarks of their owners. Liner isn't affiliated with any of them. The album covers are made-up examples from Liner's README.</p>
</div>
</footer>
</body>
</html>
"""


# --- Facts -------------------------------------------------------------------------------------

def facts() -> list[tuple[int, str]]:
    return S.facts()


OG_LABELS = ("e-paper inks", "covers cached", "pre-fetched", "seconds a poll")


def og_facts() -> list[tuple[int, str]]:
    return [(n, label) for (n, _), label in zip(facts(), OG_LABELS)]


def og_stamp() -> dict:
    return {"facts": [[n, label] for n, label in og_facts()], "cover": S.covers()[0]["title"]}


# --- Landing bands -----------------------------------------------------------------------------

def band(aid: str, q: str, n: int, run: str, body: str, *, alt: bool = False, extra: str = "") -> str:
    return (
        f'<section class="band{" alt" if alt else ""}" id="{aid}" aria-labelledby="{aid}-h">'
        f'<div class="wrap"><span class="run"><b>{n:03d}</b> / {html.escape(run)}</span>'
        f'<h2 id="{aid}-h">{html.escape(q)}</h2>{body}</div>{extra}</section>'
    )


def scene(fig_cls: str, *svgs: str, attrs: str = "") -> str:
    return f'<figure class="{fig_cls} scene" data-scene{attrs}>{"".join(svgs)}</figure>'


def hero() -> str:
    stats = "".join(
        f'<li><b data-count="{n}">{n}</b><span>{html.escape(label)}</span></li>' for n, label in facts())
    w, h = S.panel()
    return f"""<section class="hero" aria-labelledby="top-h">
<div class="wrap">
<span class="run"><b>000</b> / Liner {html.escape(S.version())} · M5Stack PaperColor · Volumio 4</span>
<h1 id="top-h">Liner notes for whatever's playing<em>.</em> On six-color e-paper.</h1>
<p class="lede">{inline(S.tagline())} {inline(S.subline())}</p>
<ul class="cta">
<li><a class="btn on" href="#setup">{art.DOWN}Set it up</a></li>
<li><a class="btn" href="{REPO}">{STAR}Star on GitHub<span class="n" data-stars="{SLUG}"></span></a></li>
<li><a class="btn ghost" href="{RELEASES}/latest">Latest release</a></li>
</ul>
<figure class="heroart scene" data-scene>
{art.hero()}
{art.hero(narrow=True)}
<figcaption class="sr">When the track changes, Liner's dashboard shows it first, then the {w}×{h} e-paper refreshes and settles on the new cover.</figcaption>
<button class="motion" type="button" aria-pressed="false">Pause motion</button>
</figure>
<ul class="facts">{stats}</ul>
<p class="lab">{art.ryops("mark")}<span>Made by <a href="{BRAND_URL}">ry-ops</a> in <a href="{ORG_URL}">m5stack-lab</a>. {UNOFFICIAL}</span></p>
</div>
</section>"""


CARD_ICONS = ["paper", "redraw", "cache", "dash", "qr", "buttons", "ota", "saver"]


def what() -> str:
    feats = S.features()
    S.need(len(feats) == len(CARD_ICONS), "one icon per README feature")
    lis = []
    for k, ((title, rest), ic) in enumerate(zip(feats, CARD_ICONS)):
        rest = rest.lstrip(", ")
        lis.append(f'<li style="--i:{k}"><span class="n">{k + 1:02d}</span>{art.icon(ic)}'
                   f'<h3>{html.escape(title)}</h3><p>{inline(sentence(rest[0].upper() + rest[1:]))}</p></li>')
    answer = (f"Liner is firmware I wrote for the M5Stack PaperColor. It reads what your Volumio 4 streamer is "
              f"playing and draws it on the PaperColor's {S.panel()[0]}×{S.panel()[1]} six-color e-paper: the cover, "
              "the title, the artist, the album and the format line. A dashboard on your phone shows the same thing, "
              "and the screen only redraws when the music changes.")
    return band("what", EXTRA["what"], 1, "What it is",
                f'<p class="answer lede">{inline(answer)}</p>'
                f'<p>{inline(S.name_note())}</p>'
                f'<ul class="cards scene" data-scene="quiet">{"".join(lis)}</ul>', alt=True)


SCREEN_NOTES = {
    "np": "The cover across the top, then the title, artist, album and the bold format line, laid out the way the firmware draws them.",
    "setup": "Two QR codes: the first joins {ap}, the second opens setup at {ip}. It shows on first boot and whenever you press the top button.",
    "issue": "After about 15 s without an answer from Volumio, a QR code to the dashboard. It goes back to now playing once Volumio answers.",
    "idle": "When Volumio has nothing playing.",
    "saver": "After {delay} minutes of nothing playing, a generative pattern in the Spectra inks, a new one every {every} minutes.",
}


def screens_band() -> str:
    delay, every = S.screensaver_minutes()
    fill = {"ap": S.setup_ap(), "ip": S.setup_ip(), "delay": delay, "every": every}
    radios = "".join(
        f'<button type="button" role="radio" aria-checked="{"true" if k == "np" else "false"}" data-pick="{k}">{html.escape(label)}</button>'
        for k, label in art.SCREEN_LIST)
    dl = "".join(
        f'<div data-note="{k}"><dt>{html.escape(label)}</dt><dd>{inline(SCREEN_NOTES[k].format(**fill))}</dd></div>'
        for k, label in art.SCREEN_LIST)
    body = (
        '<div class="split even"><div>'
        f'<p class="answer">Five screens, each drawn by the firmware itself: now playing, setup, '
        "Can't reach Volumio, Nothing Playing and the screensaver. Every change is a full Spectra 6 refresh, "
        "the flash of ink you see before each screen settles.</p>"
        f'<div class="picker" role="radiogroup" aria-label="Show a screen on the PaperColor">{radios}</div>'
        f'<dl class="screenlist" aria-live="polite">{dl}</dl></div>'
        + scene("routeart device", art.screens(), attrs=' data-screens')
        + "</div>"
    )
    return band("screens", EXTRA["screens"], 2, "On the glass", body)


def timing_band() -> str:
    aid, q = QUESTIONS["One track change, end to end"]
    rows = S.timing()
    trows = "".join(
        f'<tr><th scope="row">{html.escape(step)}</th><td>{a:g}&nbsp;s</td><td>{b:g}&nbsp;s</td></tr>' for step, a, b in rows[:-1])
    total = rows[-1]
    body = (
        f'<p class="answer">About {total[2]:g} s on v1.9, down from {total[1]:g} s on v1.8. Most of it is the '
        "e-paper's own refresh. The dashboard shows the new track after about a second, while the panel is still "
        "refreshing.</p>"
        + scene("routeart", art.timing(), art.timing(narrow=True))
        + '<table class="tbl"><caption class="sr">One track change, end to end, v1.8 and v1.9</caption>'
          '<thead><tr><th scope="col">Step</th><th scope="col">v1.8</th><th scope="col">v1.9</th></tr></thead>'
          f'<tbody>{trows}</tbody><tfoot><tr><th scope="row">Total</th><td>{total[1]:g}&nbsp;s</td><td>{total[2]:g}&nbsp;s</td></tr></tfoot></table>'
        + f'<p class="aside">{inline(S.timing_note())}</p>'
    )
    return band(aid, q, 3, "End to end", body, alt=True)


def new_band() -> str:
    aid, q = QUESTIONS["What's new in v1.10"]
    tag, items = S.whatsnew()
    lis = "".join(
        f'<li><span class="ver">{html.escape(ver)}</span><div><h3>{html.escape(t)}</h3><p>{inline(sentence(c))}</p></div></li>'
        for t, ver, c in items)
    return band(aid, q, 4, f"What's new in {tag}",
                f'<p class="answer">Switching between Volumio servers from the buttons or the dashboard, and finding '
                f'Volumio on the network you\'re on. Liner is at {html.escape(S.version())}; here is what each recent release brought.</p>'
                f'<ul class="changes">{lis}</ul>')


def volumio_band() -> str:
    aid, q = QUESTIONS["Built for Volumio 4"]
    vrows = "".join(
        f'<tr><th scope="row">{inline(a)}</th><td>{inline(b)}</td><td>{inline(sentence(c))}</td></tr>' for a, b, c in S.volumio_rows())
    erows = "".join(
        f'<tr><th scope="row">{inline(a)}</th><td>{inline(b)}</td><td>{inline(c)}</td></tr>' for a, b, c in S.endpoints())
    body = (
        f'<p class="answer">{inline(sentence(S.volumio_lead()))} {inline(S.volumio_tail())}</p>'
        '<table class="tbl stack"><caption class="sr">Which Liner release for which Volumio</caption>'
        '<thead><tr><th scope="col">Volumio</th><th scope="col">Liner</th><th scope="col">Notes</th></tr></thead>'
        f'<tbody>{vrows}</tbody></table>'
        '<h3 class="sub">The three calls Liner makes</h3>'
        '<table class="tbl stack"><caption class="sr">Volumio REST endpoints Liner uses</caption>'
        '<thead><tr><th scope="col">Call</th><th scope="col">When</th><th scope="col">What for</th></tr></thead>'
        f'<tbody>{erows}</tbody></table>'
    )
    return band(aid, q, 5, "Volumio 4", body)


def dashboard_band() -> str:
    aid, q = QUESTIONS["The dashboard"]
    lay = "".join(f"<li>{inline(sentence(x))}</li>" for x in S.dashboard_layouts())
    tabs = "".join(f'<tr><th scope="row">{inline(a)}</th><td>{inline(sentence(b))}</td></tr>' for a, b in S.dashboard_tabs())
    api = "".join(f'<tr><th scope="row">{inline(a)}</th><td>{inline(b)}</td></tr>' for a, b in S.api_routes())
    body = (
        f'<p class="answer">{inline(S.dashboard_lead().rstrip(":"))}.</p>'
        + scene("routeart", art.dashboard(), art.dashboard(narrow=True))
        + f'<ul class="ticks">{lay}</ul>'
        + '<table class="tbl stack"><caption class="sr">The dashboard\'s tabs</caption>'
          '<thead><tr><th scope="col">Tab</th><th scope="col">What it holds</th></tr></thead>'
          f'<tbody>{tabs}</tbody></table>'
        + f'<div class="warn note" role="note"><p>{inline(S.dashboard_leads())}</p></div>'
        + '<h3 class="sub">Its JSON API</h3>'
          '<table class="tbl stack"><caption class="sr">Liner\'s dashboard API</caption>'
          '<thead><tr><th scope="col">Route</th><th scope="col">What it does</th></tr></thead>'
          f'<tbody>{api}</tbody></table>'
    )
    return band(aid, q, 6, "The dashboard", body, alt=True)


def art_band() -> str:
    aid, q = QUESTIONS["Album art"]
    body = (
        f'<p class="answer">{inline(S.art_lead())}</p>'
        + scene("routeart", art.cache(), art.cache(narrow=True))
        + '<p>Streaming services hand out covers in formats a microcontroller can\'t decode, so Liner asks the '
          'wsrv.nl image proxy for a 400 × 400 baseline JPEG:</p>'
        + code_block(S.proxy_url())
    )
    return band(aid, q, 7, "Album art", body)


def how_band() -> str:
    aid, q = QUESTIONS["How it works"]
    body = (
        f'<p class="answer">{inline(S.how_lead())}</p>'
        + scene("routeart", art.how(), art.how(narrow=True))
        + f'<p>{inline(S.loop_lead())}</p>'
    )
    return band(aid, q, 8, "How it works", body, alt=True)


def setup_band() -> str:
    aid, q = QUESTIONS["Setup"]
    lis = []
    for k, (prose, cmd) in enumerate(S.setup_steps()):
        title = ["Build", "Flash over USB", "Boot it", "Set it up from your phone"][k]
        prose = re.sub(r"^Build:?$", "Build the firmware with PlatformIO:", prose)
        if k == 3:
            cmd = ""
        lis.append(f'<li><div><h3>{title}</h3><p>{inline(sentence(prose.rstrip(":")) if not cmd else prose.rstrip(":") + ":")}</p>'
                   f'{code_block(cmd, "bash") if cmd else ""}</div></li>')
    details = "".join(f"<li>{inline(d)}</li>" for d in S.setup_details())
    body = (
        '<p class="answer">Four steps the first time: build, flash over USB, boot, then scan the QR codes on the '
        'screen with your phone. After that, updates go over the air.</p>'
        + scene("routeart", art.setup(), art.setup(narrow=True))
        + f'<div class="warn" role="note"><p><strong>Prebuilt binary:</strong> {inline(S.prebuilt())}</p></div>'
        + f'<ol class="steps">{"".join(lis)}</ol>'
        + '<p>From then on, update over the air:</p>'
        + code_block(S.ota_cmd(), "bash")
        + f'<h3 class="sub">Wi-Fi settings, setup mode and recovery</h3><ul class="plainlist">{details}</ul>'
        + f'<h3 class="sub">Over-the-air updates</h3><p>{inline(S.ota_note())}</p>'
    )
    return band(aid, q, 9, "Setup", body)


def controls_band() -> str:
    aid, q = QUESTIONS["Controls"]
    rows = "".join(
        f'<tr><th scope="row">{html.escape(b)}</th><td>{html.escape(g)}</td><td>{inline(p)}</td><td>{inline(h) or "—"}</td></tr>'
        for b, g, p, h in S.controls())
    body = (
        '<p class="answer">Up skips forward, down skips back, and the top button starts setup. Hold up for 2 s '
        'to find Volumio, down for 2 s to switch servers, and the top button for 5 s to remove the dashboard password.</p>'
        '<table class="tbl"><caption class="sr">Liner\'s buttons</caption>'
        '<thead><tr><th scope="col">Button</th><th scope="col">GPIO</th><th scope="col">Press</th><th scope="col">Hold</th></tr></thead>'
        f'<tbody>{rows}</tbody></table>'
        f'<p class="aside">{inline(S.controls_note())}</p>'
    )
    return band(aid, q, 10, "Controls", body, alt=True)


def hardware_band() -> str:
    aid, q = QUESTIONS["Hardware"]
    dl = "".join(f"<div><dt>{html.escape(k)}</dt><dd>{inline(v)}</dd></div>" for k, v in S.hardware())
    body = (
        '<p class="answer">One board, nothing to solder: the M5Stack PaperColor, an ESP32-S3 with a 4" Spectra 6 '
        'e-paper panel and three buttons, on your 2.4 GHz Wi-Fi.</p>'
        f'<dl class="spec">{dl}</dl>'
    )
    return band(aid, q, 11, "Hardware", body)


def safety_band() -> str:
    done = [d for d, _ in S.roadmap()["done"]]
    pick = [d for d in done if re.search(r"X-Liner|textContent|OTA switch|Content-Length|password", d)]
    S.need(len(pick) >= 4, "the roadmap's security items")
    lis = "".join(f"<li>{inline(sentence(d))}</li>" for d in pick)
    body = (
        f'<p class="answer">Liner {html.escape(S.version())} is built on Arduino-ESP32 3.3.12, which patches '
        f'{html.escape(S.cve())} in the settings web server, and the dashboard was rebuilt with these guards:</p>'
        f'<ul class="ticks">{lis}</ul>'
        '<p>It\'s made for a home network I trust, and I say so plainly: the password is optional and OTA has none '
        f'yet. The fixes still to come are in <a href="{BLOB}ROADMAP.md">ROADMAP.md</a>.</p>'
    )
    return band("safety", EXTRA["safety"], 12, "Security", body, alt=True)


def limits_band() -> str:
    aid, q = QUESTIONS["Known limitations"]
    lis = "".join(f"<li>{inline(x)}</li>" for x in S.limitations())
    return band(aid, q, 13, "Known limitations",
                '<p class="answer">Three things, written down so nobody is surprised by them:</p>'
                f'<ul class="plainlist">{lis}</ul>')


def roadmap_band() -> str:
    todo = [t for t, _ in S.roadmap()["todo"]]
    lis = "".join(f"<li>{inline(sentence(t))}</li>" for t in todo)
    body = (
        '<p class="answer">Next I verify the rest on hardware, cut a release from the new toolchain, and harden '
        'the network side: an OTA password, a WPA2 password for the setup network, and NVS encryption.</p>'
        f'<ul class="todo">{lis}</ul>'
        f'<p class="aside">The full list, with what each release already shipped, is in <a href="{BLOB}ROADMAP.md">ROADMAP.md</a>.</p>'
    )
    return band("roadmap", EXTRA["roadmap"], 14, "Roadmap", body)


def faq_band() -> str:
    items = []
    for k, (q, a) in enumerate(FAQ):
        items.append(
            f'<div class="qa" id="faq-{k + 1}"><h3 class="q">{inline(q)}</h3>'
            f'<div class="a">{inline(sentence(" ".join(a.split())))}</div></div>')
    return band("faq", EXTRA["faq"], 15, "FAQ", f'<div class="faq">{"".join(items)}</div>', alt=True)


# --- JSON-LD -----------------------------------------------------------------------------------

def howtos() -> list[dict]:
    steps = [
        ("Build the firmware", "Run pio run."),
        ("Flash over USB", "Hold the PaperColor's reset button while it's connected over USB, then run pio run -t upload."),
        ("Boot it", "Press the power button once after flashing to boot the new firmware."),
        ("Set it up from your phone", f"Scan the QR codes on the screen, or join {S.setup_ap()} and browse to "
                                      f"{S.setup_ip()}, then pick your network. Hold the up button for 2 s to find Volumio."),
    ]
    return [{
        "@type": "HowTo", "@id": SITE + "#howto-setup", "name": "Set up Liner on an M5Stack PaperColor",
        "totalTime": "PT15M",
        "tool": [{"@type": "HowToTool", "name": "PlatformIO"}, {"@type": "HowToTool", "name": "A USB-C cable"}],
        "supply": [{"@type": "HowToSupply", "name": "M5Stack PaperColor"}],
        "step": [{"@type": "HowToStep", "position": i + 1, "name": n, "text": t, "url": SITE + "#setup"}
                 for i, (n, t) in enumerate(steps)],
    }]


def graph() -> list[dict]:
    when = S.last_commit_date()
    feats = [plain(t) for t, _ in S.features()]
    nodes = [
        {"@type": "WebSite", "@id": SITE + "#website", "url": SITE, "name": NAME, "inLanguage": "en", "publisher": {"@id": ORG_ID}},
        ORG,
        LAB,
        {
            "@type": "WebPage", "@id": SITE + "#webpage", "url": SITE, "name": TITLE, "description": DESC,
            "isPartOf": {"@id": SITE + "#website"}, "about": {"@id": APP_ID}, "inLanguage": "en",
            "primaryImageOfPage": {"@type": "ImageObject", "url": SITE + "og.png", "width": 1200, "height": 630},
            "breadcrumb": {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "m5stack-lab", "item": ORG_URL},
                {"@type": "ListItem", "position": 2, "name": "Liner", "item": SITE}]},
            "speakable": {"@type": "SpeakableSpecification", "cssSelector": [".hero .lede", ".answer", ".faq .a"]},
            "mentions": [
                {"@type": "SoftwareApplication", "name": "Volumio", "url": "https://volumio.com/"},
                {"@type": "Product", "name": "M5Stack PaperColor", "url": "https://docs.m5stack.com/en/core/PaperColor"},
                {"@type": "Thing", "name": "E Ink Spectra 6"},
                {"@type": "Thing", "name": "ESP32-S3"},
                {"@type": "SoftwareApplication", "name": "PlatformIO", "url": "https://platformio.org/"},
            ],
            "dateModified": when, "author": {"@id": ORG_ID}, "publisher": {"@id": ORG_ID},
        },
        {
            "@type": "SoftwareApplication", "@id": APP_ID, "name": NAME, "softwareVersion": S.version(),
            "description": DESC, "applicationCategory": "MultimediaApplication", "applicationSubCategory": "Firmware",
            "operatingSystem": "ESP32-S3 (M5Stack PaperColor)", "downloadUrl": RELEASES + "/latest", "installUrl": SITE + "#setup",
            "softwareRequirements": "An M5Stack PaperColor and a Volumio 4 streamer on the same 2.4 GHz Wi-Fi network",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
            "isAccessibleForFree": True, "featureList": feats,
            "image": SITE + "og.png", "url": SITE, "sameAs": [REPO],
            "author": {"@id": ORG_ID}, "publisher": {"@id": ORG_ID}, "sourceOrganization": {"@id": LAB_ID},
        },
        {
            "@type": "SoftwareSourceCode", "@id": SITE + "#source", "name": NAME, "codeRepository": REPO,
            "programmingLanguage": ["C++", "HTML", "JavaScript"], "runtimePlatform": "Arduino-ESP32 3.3 on ESP32-S3",
            "targetProduct": {"@id": APP_ID}, "author": {"@id": ORG_ID}, "publisher": {"@id": ORG_ID},
            "sourceOrganization": {"@id": LAB_ID},
        },
        {
            "@type": "ItemList", "@id": SITE + "#screens", "name": "Liner's e-paper screens",
            "numberOfItems": len(art.SCREEN_LIST),
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "name": label, "url": SITE + "#screens"}
                for i, (_, label) in enumerate(art.SCREEN_LIST)],
        },
        {
            "@type": "FAQPage", "@id": SITE + "#faq",
            "mainEntity": [
                {"@type": "Question", "name": plain(q), "acceptedAnswer": {"@type": "Answer", "text": plain(sentence(a))},
                 "url": SITE + f"#faq-{k + 1}"}
                for k, (q, a) in enumerate(FAQ)],
        },
    ]
    nodes += howtos()
    return nodes


# --- Page --------------------------------------------------------------------------------------

def landing() -> str:
    return (
        head(title=TITLE, desc=DESC, url=SITE, depth=0, graph=graph())
        + header()
        + '<main id="main">'
        + hero() + what() + screens_band() + timing_band() + new_band() + volumio_band() + dashboard_band()
        + art_band() + how_band() + setup_band() + controls_band() + hardware_band() + safety_band()
        + limits_band() + roadmap_band() + faq_band()
        + "</main>" + footer()
    )


def page_404() -> str:
    page = (
        head(title="Page not found · Liner", desc="This page isn't on the Liner site.",
             url=SITE + "404.html", depth=0,
             graph=[{"@type": "WebPage", "@id": SITE + "404.html", "url": SITE + "404.html",
                     "name": "Page not found", "isPartOf": {"@id": SITE + "#website"}, "publisher": {"@id": ORG_ID}},
                    {"@type": "WebSite", "@id": SITE + "#website", "url": SITE, "name": NAME, "publisher": {"@id": ORG_ID}}, ORG],
             robots="noindex")
        + header()
        + '<main id="main"><section class="hero slim"><div class="wrap"><span class="run"><b>404</b> / Nothing playing</span>'
          '<h1>Nothing Playing.</h1><p class="lede">The page you asked for isn\'t on this site. The liner notes are back on the home page.</p>'
          f'<ul class="cta"><li><a class="btn on" href="{SITE}">Back to Liner</a></li>'
          f'<li><a class="btn" href="{SITE}#faq">FAQ</a></li></ul></div></section></main>'
        + footer()
    )
    page = re.sub(r'(href|src)="(?!https?:|#)(?:\./)?([^"]*)"', lambda m: f'{m.group(1)}="{SITE}{m.group(2)}"', page)
    page = re.sub(r'(href|src)="#(?!main)([^"]+)"', lambda m: f'{m.group(1)}="{SITE}#{m.group(2)}"', page)
    return page.replace("url(fonts/", f"url({SITE}fonts/")


# --- Machine-readable files --------------------------------------------------------------------

def llms_txt() -> str:
    w, h = S.panel()
    return "\n".join([
        f"# {NAME}", "",
        f"> {plain(S.tagline())} {plain(S.subline())}", "",
        f"Made by ry-ops ({BRAND_URL}) in m5stack-lab ({ORG_URL}). {UNOFFICIAL} Version {S.version()}. "
        f"Hardware: M5Stack PaperColor (ESP32-S3, {w}x{h} E Ink Spectra 6). Talks to Volumio 4's REST API on port "
        f"{S.volumio_port()}; polls every {S.poll_s()} s; caches {S.cache_slots()} covers and pre-fetches the next "
        f"{S.prefetch()}. Dashboard at http://{S.hostname()}/.", "",
        "## Pages", "",
        f"- [{NAME}]({SITE}): what it is, the e-paper screens, track-change timing, what's new, Volumio 4, the "
        "dashboard, album art, how it works, setup, buttons, hardware, security, limitations, roadmap, FAQ",
        f"- [Everything in one file]({SITE}llms-full.txt)",
        f"- [Liner as JSON]({SITE}liner.json)", "",
        "## Links", "",
        f"- [Source]({REPO})",
        f"- [README]({BLOB}README.md)",
        f"- [Roadmap]({BLOB}ROADMAP.md)",
        f"- [Releases]({RELEASES})",
        f"- [m5stack-lab]({ORG_URL})",
        f"- [ry-ops]({BRAND_URL})", "",
    ])


def llms_full() -> str:
    readme = S.readme().split("<!-- org-footer -->")[0]
    out = [llms_txt(), "", "## README", "", S.strip_html(readme).strip(), "",
           "## ROADMAP", "", S.roadmap_md().strip(), "",
           "## FAQ", ""]
    out += [f"Q: {plain(q)}\nA: {plain(sentence(a))}\n" for q, a in FAQ]
    return "\n".join(out)


def liner_json() -> str:
    w, h = S.panel()
    tag, items = S.whatsnew()
    data = {
        "name": NAME, "version": S.version(), "url": SITE, "source": REPO,
        "by": {"name": BRAND, "url": BRAND_URL}, "org": {"name": "m5stack-lab", "url": ORG_URL, "note": UNOFFICIAL},
        "summary": plain(S.tagline()),
        "hardware": {k: plain(v) for k, v in S.hardware()},
        "panel": {"width": w, "height": h, "inks": S.inks(), "type": "E Ink Spectra 6"},
        "volumio": {"version": 4, "port": S.volumio_port(), "default_host": S.volumio_default(),
                    "endpoints": [{"call": plain(a), "when": plain(b), "for": plain(c)} for a, b, c in S.endpoints()]},
        "poll_seconds": S.poll_s(), "cover_cache": S.cache_slots(), "prefetch": S.prefetch(),
        "dashboard": {"url": f"http://{S.hostname()}/", "tabs": [plain(a) for a, _ in S.dashboard_tabs()],
                      "api": [{"route": plain(a), "does": plain(b)} for a, b in S.api_routes()]},
        "screens": [label for _, label in art.SCREEN_LIST],
        "setup": {"network": S.setup_ap(), "address": S.setup_ip()},
        "track_change_seconds": [{"step": s, "v1.8": a, "v1.9": b} for s, a, b in S.timing()],
        "whats_new": [{"title": t, "version": v, "change": plain(c)} for t, v, c in items],
        "buttons": [{"button": b, "gpio": int(g), "press": plain(p), "hold_5s": plain(hh) or None} for b, g, p, hh in S.controls()],
        "limitations": [plain(x) for x in S.limitations()],
    }
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def manifest() -> str:
    return json.dumps({
        "name": "Liner", "short_name": "Liner", "description": DESC,
        "start_url": "./", "scope": "./", "display": "browser",
        "background_color": "#f2f0e9", "theme_color": "#f2f0e9",
        "icons": [{"src": "ry-ops.png", "sizes": "512x512", "type": "image/png"},
                  {"src": "favicon.svg", "sizes": "any", "type": "image/svg+xml"}],
    }, indent=2) + "\n"


def sitemap() -> str:
    when = S.last_commit_date()
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            f"<url><loc>{SITE}</loc><lastmod>{when}</lastmod></url></urlset>\n")


def favicon() -> str:
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 44 44">'
            '<style>g{stroke:#161514}@media (prefers-color-scheme:dark){g{stroke:#f2f0e9}}</style>'
            f'<g fill="none" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round">{LOGO_PATHS}</g></svg>\n')


# --- Social card -------------------------------------------------------------------------------

def draw_og() -> None:
    svg = art.social_card(og_facts()).encode()
    out = HERE / "og.png"
    rsvg = shutil.which("rsvg-convert")
    if rsvg:
        subprocess.run([rsvg, "-w", "1200", "-h", "630", "-o", str(out)], input=svg, check=True)
    else:
        import ctypes

        lib, cairo = ctypes.CDLL("librsvg-2.so.2"), ctypes.CDLL("libcairo.so.2")

        class Rect(ctypes.Structure):
            _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double), ("w", ctypes.c_double), ("h", ctypes.c_double)]

        lib.rsvg_handle_new_from_data.restype = ctypes.c_void_p
        lib.rsvg_handle_new_from_data.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p]
        lib.rsvg_handle_render_document.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(Rect), ctypes.c_void_p]
        cairo.cairo_image_surface_create.restype = ctypes.c_void_p
        cairo.cairo_create.restype = ctypes.c_void_p
        cairo.cairo_create.argtypes = [ctypes.c_void_p]
        cairo.cairo_surface_write_to_png.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        h = lib.rsvg_handle_new_from_data(svg, len(svg), None)
        assert h, "librsvg couldn't read the social card"
        surf = cairo.cairo_image_surface_create(0, 1200, 630)
        assert lib.rsvg_handle_render_document(h, cairo.cairo_create(surf), ctypes.byref(Rect(0, 0, 1200, 630)), None)
        assert cairo.cairo_surface_write_to_png(surf, str(out).encode()) == 0
    (HERE / "og.json").write_text(json.dumps(og_stamp()) + "\n")


# --- Build -------------------------------------------------------------------------------------

def build(out: Path) -> None:
    _, secs = S.sections()
    unknown = [k for k in secs if k not in QUESTIONS]
    S.need(not unknown, f"README has sections the site doesn't show: {unknown} (add them to QUESTIONS in site/build.py)")
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    files = {
        "index.html": landing(),
        "404.html": page_404(),
        "llms.txt": llms_txt(),
        "llms-full.txt": llms_full(),
        "liner.json": liner_json(),
        "site.webmanifest": manifest(),
        "sitemap.xml": sitemap(),
        "robots.txt": f"User-agent: *\nAllow: /\n\nSitemap: {SITE}sitemap.xml\n",
        "favicon.svg": favicon(),
        ".nojekyll": "",
    }
    for name, text in files.items():
        (out / name).write_text(text)
    for name in ("site.js", "og.png", "ry-ops.png"):
        shutil.copy(HERE / name, out / name)
    shutil.copytree(HERE / "fonts", out / "fonts")


if __name__ == "__main__":
    if sys.argv[1:] == ["--og"]:
        draw_og()
        print("drew", HERE / "og.png")
    else:
        dest = Path(sys.argv[1]) if sys.argv[1:] else ROOT / "_site"
        build(dest)
        print("built", dest)
