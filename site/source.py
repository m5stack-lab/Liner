"""Read Liner's repository for the site: the README, ROADMAP.md, the firmware's own constants and
screen strings, and the product's own README art (its example covers and its QR codes).

Everything the site states comes through here. If something it reads moves or is renamed, need()
stops the build and names it, so the site can't quietly ship a gap.
"""

from __future__ import annotations

import re
import subprocess
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class SourceError(SystemExit):
    pass


def need(cond: object, what: str) -> None:
    if not cond:
        raise SourceError(f"site/source.py: couldn't read {what} from the repository")


@cache
def text(rel: str) -> str:
    p = ROOT / rel
    need(p.exists(), rel)
    return p.read_text()


def readme() -> str:
    return text("README.md")


def roadmap_md() -> str:
    return text("ROADMAP.md")


def firmware() -> str:
    return text("src/main.cpp")


def config_h() -> str:
    return text("include/config.h")


# --- README structure ----------------------------------------------------------------------------

def strip_html(s: str) -> str:
    s = re.sub(r'<a href="([^"]+)">(.*?)</a>', r"[\2](\1)", s)
    s = re.sub(r"<br\s*/?>", " ", s)
    s = re.sub(r"</?(b|strong)>", "**", s)
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"[ \t]+", " ", s).strip()


@cache
def sections() -> tuple[str, dict[str, str]]:
    """The README's intro and its H2 sections, without the org footer."""
    md = readme().split("<!-- org-footer -->")[0]
    parts = re.split(r"(?m)^## (.+)$", md)
    intro, rest = parts[0], parts[1:]
    secs = {rest[i].strip(): rest[i + 1].strip() for i in range(0, len(rest), 2)}
    need(len(secs) >= 8, "the README's sections")
    return intro, secs


def section(name: str) -> str:
    _, secs = sections()
    need(name in secs, f"README section '## {name}'")
    return secs[name]


def section_named(prefix: str) -> tuple[str, str]:
    """A section whose heading starts with prefix (the 'What's new in v1.9' heading moves)."""
    _, secs = sections()
    hits = [k for k in secs if k.startswith(prefix)]
    need(len(hits) == 1, f"README section starting '## {prefix}'")
    return hits[0], secs[hits[0]]


def table(md: str, n: int = 0) -> list[list[str]]:
    """The nth Markdown table in md, as rows of cells (header row dropped)."""
    tables = re.findall(r"((?:^\|.*\|[ \t]*\n?)+)", md, re.M)
    need(len(tables) > n, f"table {n + 1}")
    rows = [r.strip() for r in tables[n].strip().splitlines()]
    out = []
    for r in rows[2:]:
        cells = re.split(r"(?<!\\)\|", r.strip().strip("|"))
        out.append([c.strip().replace("\\|", "|") for c in cells])
    return out


def bullets(md: str) -> list[str]:
    return [m.strip() for m in re.findall(r"(?m)^- (.+)$", md)]


def tagline() -> str:
    intro, _ = sections()
    m = re.search(r"<p align=\"center\"><b>(.+?)</b>", intro, re.S)
    need(m, "the README's bold tagline")
    return strip_html(m.group(1))


def subline() -> str:
    """The two lines under the tagline: what's on the screen, and when it redraws."""
    intro, _ = sections()
    m = re.search(r"</b><br>\s*(.+?)</p>", intro, re.S)
    need(m, "the README's line under the tagline")
    return strip_html(m.group(1))


def name_note() -> str:
    intro, _ = sections()
    m = re.search(r"(?m)^The name is a nod to .+$", intro)
    need(m, "the README's note on the name")
    return m.group(0).strip()


def features() -> list[tuple[str, str]]:
    intro, _ = sections()
    m = re.search(r"### What it does\n(.+)", intro, re.S)
    need(m, "### What it does")
    out = []
    for b in bullets(m.group(1)):
        mm = re.match(r"\*\*(.+?)\*\*\s*(.*)", b)
        out.append((mm.group(1).rstrip("."), mm.group(2)) if mm else (b, ""))
    need(len(out) >= 6, "the 'What it does' list")
    return out


# --- Facts from the firmware ---------------------------------------------------------------------

def _const(src: str, name: str) -> str:
    m = re.search(rf"\b{name}\s*=\s*\"?([^\";]+)\"?;", src) or re.search(rf"#define {name} \"?([^\"\n]+)\"?", src)
    need(m, f"{name} in the firmware")
    return m.group(1).strip()


def version() -> str:
    return _const(firmware(), "LINER_VERSION")


def whatsnew() -> tuple[str, list[tuple[str, str, str]]]:
    head, body = section_named("What's new in ")
    ver = head.removeprefix("What's new in ").strip()
    rows = []
    for cell, change in table(body):
        m = re.search(r"\*\*(.+?)\*\*\s*(?:\((v[\d.]+)\))?", cell)
        need(m, "a What's new row")
        rows.append((m.group(1), m.group(2) or ver, change))
    return ver, rows


def poll_s() -> int:
    return int(_const(config_h(), "POLL_INTERVAL_MS")) // 1000


def cache_slots() -> int:
    return int(_const(firmware(), "ART_CACHE_SLOTS"))


def prefetch() -> int:
    return int(_const(firmware(), "PREFETCH_AHEAD"))


def panel() -> tuple[int, int]:
    return int(_const(firmware(), "PANEL_W")), int(_const(firmware(), "PANEL_H"))


def art_size() -> int:
    return int(_const(firmware(), "ART_SIZE"))


def setup_ap() -> str:
    return _const(config_h(), "SETUP_AP_NAME")


def setup_ip() -> str:
    return _const(firmware(), "SETUP_AP_IP")


def volumio_default() -> str:
    return _const(config_h(), "VOLUMIO_HOST_DEFAULT")


def ring_step() -> int:
    """The screensaver's concentric rings: radius start and step, from renderScreensaver()."""
    m = re.search(r"for \(int r = (\d+); r > 0; r -= (\d+)\)", firmware())
    need(m, "the screensaver's rings")
    return int(m.group(1)), int(m.group(2))


def hostname() -> str:
    return _const(firmware(), "MDNS_HOSTNAME") + ".local"


def volumio_port() -> int:
    return int(_const(config_h(), "VOLUMIO_PORT"))


def inks() -> int:
    m = re.search(r"Spectra (\d)", readme())
    need(m, "the Spectra ink count")
    return int(m.group(1))


def screens() -> dict[str, list[str]]:
    """The words Liner draws on each of its screens, from the firmware's render functions."""
    src = firmware()

    def body(fn: str) -> str:
        m = re.search(rf"void {fn}\(\) \{{(.+?)\n\}}", src, re.S)
        need(m, f"{fn}() in src/main.cpp")
        return m.group(1)

    setup = re.findall(r'drawCentered\((?:String\()?"([^"]+)"', body("renderSetupScreen"))
    issue = re.findall(r'drawCentered\("([^"]+)"', body("renderNetworkIssue"))
    idle = re.findall(r'drawString\("([^"]+)"', body("renderIdle"))
    need(len(setup) >= 4 and len(issue) >= 3 and idle, "the screen strings")
    return {"setup": setup, "issue": issue, "idle": idle}


# --- Sections as data ----------------------------------------------------------------------------

def volumio_rows() -> list[list[str]]:
    return table(section("Built for Volumio 4"), 0)


def endpoints() -> list[list[str]]:
    return table(section("Built for Volumio 4"), 1)


def volumio_lead() -> str:
    m = re.search(r"(?m)^Liner talks to Volumio 4's REST API.+$", section("Built for Volumio 4"))
    need(m, "the Volumio API sentence")
    return m.group(0).rstrip(":")


def volumio_tail() -> str:
    m = re.search(r"(?m)^Volumio presents every source.+$", section("Built for Volumio 4"))
    need(m, "the Volumio sources sentence")
    return m.group(0)


def dashboard_lead() -> str:
    m = re.search(r"(?m)^Open `http://liner\.local/`.+$", section("The dashboard"))
    need(m, "the dashboard's opening sentence")
    return m.group(0)


def dashboard_layouts() -> list[str]:
    return bullets(section("The dashboard").split("| Tab")[0])


def dashboard_tabs() -> list[list[str]]:
    return table(section("The dashboard"), 0)


def dashboard_leads() -> str:
    m = re.search(r"(?m)^\*\*The dashboard leads, the paper follows\.\*\*.+$", section("The dashboard"))
    need(m, "'The dashboard leads, the paper follows'")
    return m.group(0)


def api_routes() -> list[list[str]]:
    return table(section("The dashboard"), 1)


@cache
def timing() -> list[tuple[str, float, float]]:
    rows = table(section("One track change, end to end"))
    out = []
    for step, a, b in rows:
        num = lambda s: float(re.sub(r"[^\d.]", "", s))
        out.append((step.replace("**", ""), num(a), num(b)))
    need(out[-1][0] == "Total", "the timing table's Total row")
    need(abs(sum(r[1] for r in out[:-1]) - out[-1][1]) < 0.05, "a v1.8 total that adds up")
    need(abs(sum(r[2] for r in out[:-1]) - out[-1][2]) < 0.05, "a v1.9 total that adds up")
    return out


def timing_note() -> str:
    m = re.search(r"(?m)^Measured on the device\..+$", section("One track change, end to end"))
    need(m, "the timing note")
    return m.group(0)


def art_lead() -> str:
    m = re.search(r"(?m)^Liner keeps the last \*\*\d+ covers\*\*.+$", section("Album art"))
    need(m, "the album-art paragraph")
    need(f"**{cache_slots()} covers**" in m.group(0), "a cache size that matches ART_CACHE_SLOTS")
    return m.group(0)


def proxy_url() -> str:
    m = re.search(r"```\n(https://wsrv\.nl/[^\n]+)\n```", section("Album art"))
    need(m, "the wsrv.nl URL")
    return m.group(1)


def how_lead() -> str:
    m = re.search(r"(?m)^Built with \[PlatformIO\].+$", section("How it works"))
    need(m, "the 'How it works' paragraph")
    return m.group(0)


def loop_lead() -> str:
    m = re.search(r"(?m)^The main loop never blocks for long.+$", section("How it works"))
    need(m, "the main-loop paragraph")
    return m.group(0)


def setup_steps() -> list[tuple[str, str]]:
    """The four numbered Setup steps: (prose, code)."""
    body = section("Setup").split("<details>")[0]
    items = re.split(r"(?m)^\d\. ", body)[1:]
    need(len(items) == 4, "the four Setup steps")
    out = []
    for it in items:
        code = re.search(r"```\n(.+?)\n\s*```", it, re.S)
        prose = re.sub(r"```.+?```", "", it, flags=re.S)
        prose = " ".join(prose.split()).split(" From then on")[0].rstrip(":")
        out.append((prose, code.group(1).strip() if code else ""))
    return out


def prebuilt() -> str:
    m = re.search(r"> \*\*Prebuilt binary:\*\* (.+)", section("Setup"))
    need(m, "the prebuilt-binary note")
    return m.group(1).strip()


def ota_cmd() -> str:
    m = re.search(r"From then on, update over the air:\n\n```\n(.+?)\n```", section("Setup"))
    need(m, "the OTA command")
    return m.group(1)


def controls() -> list[list[str]]:
    return table(section("Controls"))


def hardware() -> list[tuple[str, str]]:
    out = []
    for b in bullets(section("Hardware")):
        m = re.match(r"\*\*(.+?)\*\*:\s*(.+)", b)
        need(m, "a Hardware line")
        out.append((m.group(1), m.group(2)))
    return out


def limitations() -> list[str]:
    return bullets(section("Known limitations"))


@cache
def roadmap() -> dict[str, list[tuple[str, str]]]:
    """ROADMAP checkboxes: done ones with the version that shipped them, and open ones."""
    done, todo = [], []
    for state, item in re.findall(r"(?m)^- \[([ x])\] (.+)$", roadmap_md()):
        m = re.search(r"\s*(?:—\s*|\()(v\d+\.\d+\.\d+)\)?\s*$", item)
        ver = m.group(1) if m else ""
        item = item[: m.start()].rstrip(" —") if m else item
        (done if state == "x" else todo).append((item, ver))
    need(done and todo, "ROADMAP.md's checklists")
    return {"done": done, "todo": todo}


def cve() -> str:
    m = re.search(r"CVE-\d{4}-\d+", section_named("What's new in ")[1])
    need(m, "the CVE in What's new")
    return m.group(0)


# --- The product's own art ------------------------------------------------------------------------

@cache
def covers() -> list[dict]:
    """The example covers Liner's README banner shows, as drawn in docs/banner.svg: each cover's art
    (a 196-unit square at 96,96 in the banner) and its four text lines."""
    s = text("docs/banner.svg")
    out = []
    for m in re.finditer(
        r'<g><clipPath id="(bc\d+)"><rect[^>]*/></clipPath>\s*<g clip-path="url\(#\1\)">(.+?)</g></g>'
        r'<text[^>]*>([^<]+)</text><text[^>]*>([^<]+)</text><text[^>]*>([^<]+)</text><text[^>]*>([^<]+)</text>',
        s, re.S,
    ):
        out.append({"art": m.group(2).strip(), "title": m.group(3), "artist": m.group(4),
                    "album": m.group(5), "meta": m.group(6)})
    need(len(out) >= 3, "the example covers in docs/banner.svg")
    for c in out:
        need("<script" not in c["art"] and "href" not in c["art"], "cover art with nothing but shapes")
    return out


@cache
def qr_paths() -> list[str]:
    """The QR codes Liner's README demo draws on the panel (29 modules each), from docs/liner-demo.svg."""
    s = text("docs/liner-demo.svg")
    out = re.findall(r'<rect width="29" height="29" fill="#ffffff"/><path d="([^"]+)"', s)
    need(len(out) >= 2, "the QR codes in docs/liner-demo.svg")
    for p in out:
        need(re.fullmatch(r"[MhvzZ\d\s.-]+", p), "a QR path made only of moves")
    return out


INKS = {  # The Spectra 6 inks as Liner's own README art draws them (docs/banner.svg)
    "black": "#1a1a1a", "white": "#faf9f6", "yellow": "#f4c400",
    "red": "#c0392b", "blue": "#1b3a6b", "green": "#2e6f40",
}


def inks_in_art() -> dict[str, str]:
    s = text("docs/banner.svg").lower()
    for name, hexv in INKS.items():
        need(hexv in s, f"the {name} ink {hexv} in docs/banner.svg")
    return INKS


# --- Facts, dates, corpus ------------------------------------------------------------------------

def facts() -> list[tuple[int, str]]:
    return [
        (inks(), "e-paper inks"),
        (cache_slots(), "covers kept in PSRAM"),
        (prefetch(), "next covers pre-fetched"),
        (poll_s(), "seconds between polls"),
    ]


def git(*args: str) -> str:
    try:
        return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def last_commit_date() -> str:
    """The day of the last commit, so two builds of one commit are identical."""
    d = git("log", "-1", "--format=%cs")
    need(re.fullmatch(r"\d{4}-\d{2}-\d{2}", d or ""), "the last commit's date (git log)")
    return d


def corpus() -> str:
    return readme() + "\n" + roadmap_md()


def screensaver_minutes() -> tuple[int, int]:
    """How long Liner shows Nothing Playing before the screensaver starts, and how often it draws a
    new pattern after that, in minutes (SCREENSAVER_DELAY_MS and SCREENSAVER_INTERVAL_MS)."""
    out = []
    for name in ("SCREENSAVER_DELAY_MS", "SCREENSAVER_INTERVAL_MS"):
        m = re.search(rf"{name}\s*=\s*(\d+)UL\s*\*\s*60\s*\*\s*1000;", firmware())
        need(m, name)
        out.append(int(m.group(1)))
    return out[0], out[1]


def setup_details() -> list[str]:
    """The three bullets in the Setup section's "Wi-Fi settings, setup mode and recovery" block."""
    out = bullets(section("Setup"))
    need(len(out) == 3 and out[0].startswith("**Setup mode**"), "the Setup section's setup-mode bullets")
    return out


def ota_note() -> str:
    m = re.search(r"\n(OTA is on by default.+?)\n", section("Setup"))
    need(m, "the Setup section's OTA paragraph")
    return m.group(1).strip()


def controls_note() -> str:
    m = re.search(r"\n\n(Buttons are read.+)$", section("Controls"), re.S)
    need(m, "the Controls section's note")
    return m.group(1).strip()
