"""Render Liner's SVG scenes to still PNGs (final frame) via librsvg, for review where no browser runs.

python3 site/render_stills.py [OUTDIR]  (default: site/stills). Not part of the build or tests.
Each scene is wrapped with the page's light-mode CSS so it paints exactly as the page does at rest.
"""

import ctypes
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import art  # noqa: E402
import build as B  # noqa: E402
import source as S  # noqa: E402


def light_css() -> str:
    """The page CSS, light mode, with custom properties inlined (librsvg honours neither
    light-dark() nor var())."""
    css = B.CSS
    css = re.sub(r"light-dark\(\s*([^,]+?)\s*,[^()]*\)", r"\1", css)
    props = dict(re.findall(r"(--[\w-]+)\s*:\s*([^;{}]+);", css))
    for _ in range(4):
        for name, val in props.items():
            props[name] = re.sub(r"var\((--[\w-]+)(?:,[^)]*)?\)",
                                 lambda m: props.get(m.group(1), m.group(0)), val).strip()
    for _ in range(4):
        css = re.sub(r"var\((--[\w-]+)(?:,([^)]*))?\)",
                     lambda m: props.get(m.group(1), (m.group(2) or "").strip()), css)
    return css


ENTITIES = {"&rarr;": "&#8594;", "&larr;": "&#8592;", "&middot;": "&#183;", "&times;": "&#215;",
            "&hellip;": "&#8230;", "&mdash;": "&#8212;", "&ndash;": "&#8211;", "&check;": "&#10003;"}


def to_xml(svg: str) -> str:
    for k, v in ENTITIES.items():
        svg = svg.replace(k, v)
    return svg


def render(svg: str, out: Path, w: int, h: int) -> None:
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
    data = svg.encode()
    hnd = lib.rsvg_handle_new_from_data(data, len(data), None)
    assert hnd, f"librsvg couldn't read {out.name}"
    surf = cairo.cairo_image_surface_create(0, w, h)
    cr = cairo.cairo_create(surf)
    # paper background so the transparent scene sits on the page's colour
    cairo.cairo_set_source_rgb = cairo.cairo_set_source_rgb
    cairo.cairo_set_source_rgb.argtypes = [ctypes.c_void_p, ctypes.c_double, ctypes.c_double, ctypes.c_double]
    cairo.cairo_paint.argtypes = [ctypes.c_void_p]
    cairo.cairo_set_source_rgb(cr, 0xF2 / 255, 0xF0 / 255, 0xE9 / 255)
    cairo.cairo_paint(cr)
    assert lib.rsvg_handle_render_document(hnd, cr, ctypes.byref(Rect(0, 0, w, h)), None)
    assert cairo.cairo_surface_write_to_png(surf, str(out).encode()) == 0


def wrap(scene: str, css: str) -> tuple[str, int, int]:
    m = re.match(r'<svg[^>]*viewBox="0 0 ([\d.]+) ([\d.]+)"', scene)
    w, h = round(float(m.group(1))), round(float(m.group(2)))
    scene = scene.replace(">", f"><defs>{_grain()}</defs><style>{css}</style>", 1)
    return to_xml(scene), w, h


def _grain() -> str:
    """The page's shared defs (paper grain and the e-paper dot screen), which each scene refers to."""
    d = art.DEFS
    return d[d.index("<defs>") + 6:d.index("</defs>")]


SCENES = {
    "hero": lambda: art.hero(),
    "hero-phone": lambda: art.hero(narrow=True),
    "screens": art.screens,
    "timing": lambda: art.timing(),
    "cache": lambda: art.cache(),
    "how": lambda: art.how(),
    "setup": lambda: art.setup(),
    "dashboard": lambda: art.dashboard(),
}


def main() -> None:
    out = Path(sys.argv[1]) if sys.argv[1:] else HERE / "stills"
    out.mkdir(parents=True, exist_ok=True)
    css = light_css()
    for name, fn in SCENES.items():
        svg, w, h = wrap(fn(), css)
        render(svg, out / f"{name}.png", w, h)
        print("drew", out / f"{name}.png", f"{w}x{h}")


if __name__ == "__main__":
    main()
