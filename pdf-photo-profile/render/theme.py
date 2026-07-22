"""User-overridable styling ("theme").

A theme resolves every styleable element down to concrete values (points,
reportlab colors, font names). It is layered: built-in defaults <- CLI params
<- a style file. The style file is JSONC (JSON + // and /* */ comments) using
React-Native-style camelCase keys.

Units: sizes are in px, where 1px == 1pt (the PDF point). Colors are #RRGGBB.
"""

from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass, field, replace
from typing import Optional, Union

from reportlab.lib.colors import Color, HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from constants import (
    BASE_COL_GAP,
    BASE_MARGIN,
    BASE_ROW_GAP,
    CAPTION_DATE_SIZE,
    CAPTION_DATE_SIZE_SMALL,
    CAPTION_NAME_SIZE,
    CAPTION_NAME_SIZE_SMALL,
    HEADING_SIZE_DEFAULT,
    HEADING_SIZES,
    HEADING_SPACE_BEFORE,
    HEADING_SPACE_BEFORE_DEFAULT,
    SIZE_SCALE,
    heading_space_after_factor,
)

STYLE_FILENAME = "styles.jsonc"

# 1 CSS px == 1 PDF point in this tool.
PX = 1.0

_MAX_HEADING_LEVEL = 5  # precompute h1..h6; deeper levels reuse the last

# Standard-14 PDF fonts by friendly family name -> (regular, bold).
_STD_FONTS = {
    "helvetica": ("Helvetica", "Helvetica-Bold"),
    "helvetica neue": ("Helvetica", "Helvetica-Bold"),
    "arial": ("Helvetica", "Helvetica-Bold"),
    "sans-serif": ("Helvetica", "Helvetica-Bold"),
    "times": ("Times-Roman", "Times-Bold"),
    "times new roman": ("Times-Roman", "Times-Bold"),
    "serif": ("Times-Roman", "Times-Bold"),
    "courier": ("Courier", "Courier-Bold"),
    "monospace": ("Courier", "Courier-Bold"),
    "mono": ("Courier", "Courier-Bold"),
}

DEFAULT_FONT = "Helvetica"
DEFAULT_FONT_BOLD = "Helvetica-Bold"

_registered_ttf: dict[str, str] = {}   # path -> registered font name
_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _warn(msg: str) -> None:
    print(f"warning (styles): {msg}", file=sys.stderr)


# ---- Value parsers -------------------------------------------------------
def px(value: Union[int, float, str, None], default: float = 0.0) -> float:
    """Parse a px size ('12', '12px', 12) into points (1px == 1pt)."""
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return float(value) * PX
    s = str(value).strip().lower().removesuffix("px").strip()
    try:
        return float(s) * PX
    except ValueError:
        _warn(f"invalid size {value!r}; ignoring")
        return default


def parse_color(value, default: Color) -> Color:
    """Parse a '#RRGGBB' string into a reportlab Color."""
    if value is None:
        return default
    s = str(value).strip()
    if _HEX_RE.match(s):
        return HexColor(s)
    _warn(f"invalid color {value!r} (expected #RRGGBB); ignoring")
    return default


def color_hex(c: Color) -> str:
    return "#{:02X}{:02X}{:02X}".format(
        round(c.red * 255), round(c.green * 255), round(c.blue * 255))


# Reverse map: resolved PDF font -> a friendly family name that re-resolves.
_FONT_TO_FAMILY = {
    "Helvetica": "Helvetica", "Helvetica-Bold": "Helvetica",
    "Times-Roman": "Times", "Times-Bold": "Times",
    "Courier": "Courier", "Courier-Bold": "Courier",
}


def font_family_name(font: str) -> str:
    """Friendly family name for export (round-trips back to the same font)."""
    return _FONT_TO_FAMILY.get(font, font)


def resolve_font(family, bold: bool, default: str) -> str:
    """Resolve a font-family (name, path, or list of them) to a usable font.

    Tries each candidate in order (basic fallback): a standard family name, or
    a .ttf/.otf path (registered on first use). Returns ``default`` if none
    resolve. TTF fonts have no synthetic bold; the same face is used.
    """
    if family is None:
        return default
    candidates = family if isinstance(family, list) else [family]
    for cand in candidates:
        name = str(cand).strip()
        low = name.lower()
        if low in _STD_FONTS:
            reg, bld = _STD_FONTS[low]
            return bld if bold else reg
        if low.endswith((".ttf", ".otf")):
            resolved = _register_ttf(name)
            if resolved:
                return resolved
        else:
            _warn(f"unknown font-family {name!r}; trying next / default")
    return default


def _register_ttf(path: str) -> Optional[str]:
    if path in _registered_ttf:
        return _registered_ttf[path]
    if not os.path.isfile(path):
        _warn(f"font file not found: {path}")
        return None
    name = f"user_{os.path.splitext(os.path.basename(path))[0]}"
    try:
        pdfmetrics.registerFont(TTFont(name, path))
        _registered_ttf[path] = name
        return name
    except Exception as exc:  # pragma: no cover - font-dependent
        _warn(f"could not register font {path}: {exc}")
        return None


# ---- Resolved style structures ------------------------------------------
@dataclass(frozen=True)
class Insets:
    top: float = 0.0
    right: float = 0.0
    bottom: float = 0.0
    left: float = 0.0

    @property
    def x(self) -> float:
        return self.left + self.right

    @property
    def y(self) -> float:
        return self.top + self.bottom


@dataclass(frozen=True)
class TextStyle:
    font: str
    size: float
    leading: float
    color: Color


@dataclass(frozen=True)
class HeadingStyle:
    text: TextStyle
    space_before: float
    space_after: float


@dataclass
class Theme:
    content_padding: Insets              # page margins for photo pages
    toc_padding: Insets                  # page margins for the ToC page
    headings: dict[int, HeadingStyle]
    toc_section: Insets                  # space around the ToC entries block
    toc_line: TextStyle
    toc_line_page: TextStyle
    row_gap: float
    col_gap: float
    cell_margin: Insets
    cell_padding: Insets
    square_padding: Insets
    info_padding: Insets
    filename: TextStyle
    filename_small: TextStyle
    datetime: TextStyle
    datetime_small: TextStyle
    pagination: TextStyle

    def heading(self, level: int) -> HeadingStyle:
        return self.headings[min(max(level, 0), _MAX_HEADING_LEVEL)]


# ---- Inset / text resolution helpers ------------------------------------
def _resolve_insets(d: dict, kind: str, default: Insets) -> Insets:
    """Resolve a box (``kind`` = 'margin' or 'padding') with CSS-like
    shorthands: aggregate, Horizontal/Vertical, then per-side (most specific
    wins)."""
    top, right, bottom, left = default.top, default.right, default.bottom, default.left
    if kind in d:
        v = px(d[kind])
        top = right = bottom = left = v
    if f"{kind}Horizontal" in d:
        left = right = px(d[f"{kind}Horizontal"])
    if f"{kind}Vertical" in d:
        top = bottom = px(d[f"{kind}Vertical"])
    if f"{kind}Top" in d:
        top = px(d[f"{kind}Top"])
    if f"{kind}Right" in d:
        right = px(d[f"{kind}Right"])
    if f"{kind}Bottom" in d:
        bottom = px(d[f"{kind}Bottom"])
    if f"{kind}Left" in d:
        left = px(d[f"{kind}Left"])
    return Insets(top, right, bottom, left)


def _resolve_text(d: dict, default: TextStyle, bold: bool = False) -> TextStyle:
    font = resolve_font(d.get("fontFamily"), bold, default.font)
    if "fontSize" in d:
        size = px(d["fontSize"], default.size)
    else:
        size = default.size
    if "lineHeight" in d:
        leading = px(d["lineHeight"], default.leading)
    elif "fontSize" in d:
        leading = size * 1.2
    else:
        leading = default.leading
    color = parse_color(d.get("color"), default.color)
    return TextStyle(font=font, size=size, leading=leading, color=color)


def _warn_unsupported_margin(name: str, d: dict) -> None:
    if any(k.startswith("margin") for k in d):
        _warn(f"'{name}': margin has no meaning on a page (nothing lies "
              f"outside it); use padding for the edge-to-content inset")


# ---- Building the theme --------------------------------------------------
def build_theme(style: Optional[dict], *,
                page_margin: str = "default",
                col_gap: str = "default",
                row_gap: str = "default") -> Theme:
    """Layer built-in defaults <- CLI size levels <- ``style`` dict."""
    style = style or {}
    black = HexColor("#000000")
    grey = HexColor("#808080")

    margin_pt = BASE_MARGIN * SIZE_SCALE.get(page_margin, 1.0)
    col_gap_pt = BASE_COL_GAP * SIZE_SCALE.get(col_gap, 1.0)
    row_gap_pt = BASE_ROW_GAP * SIZE_SCALE.get(row_gap, 1.0)

    # Pages (padding = edge-to-content inset; margin is meaningless).
    for key in ("page", "pageContent", "pageToc"):
        if key in style:
            _warn_unsupported_margin(key, style[key])
    base_pad = Insets(margin_pt, margin_pt, margin_pt, margin_pt)
    page_pad = _resolve_insets(style.get("page", {}), "padding", base_pad)
    content_pad = _resolve_insets(style.get("pageContent", {}), "padding", page_pad)
    toc_pad = _resolve_insets(style.get("pageToc", {}), "padding", page_pad)

    # Headings.
    headings: dict[int, HeadingStyle] = {}
    for level in range(_MAX_HEADING_LEVEL + 1):
        size = HEADING_SIZES.get(level, HEADING_SIZE_DEFAULT)
        leading = size * 1.2
        color = black
        default_text = TextStyle(DEFAULT_FONT_BOLD, size, leading, color)
        d = style.get(f"h{level + 1}", {})
        text = _resolve_text(d, default_text, bold=True)
        sb = px(d["marginTop"], HEADING_SPACE_BEFORE.get(
            level, HEADING_SPACE_BEFORE_DEFAULT)) if "marginTop" in d \
            else HEADING_SPACE_BEFORE.get(level, HEADING_SPACE_BEFORE_DEFAULT)
        sa = px(d["marginBottom"]) if "marginBottom" in d \
            else heading_space_after_factor(level) * text.leading
        headings[level] = HeadingStyle(text=text, space_before=sb, space_after=sa)

    # ToC.
    toc_section = _resolve_insets(style.get("tocSection", {}), "margin",
                                  Insets())
    toc_line = _resolve_text(style.get("tocLine", {}),
                             TextStyle(DEFAULT_FONT, 10.0, 15.0,
                                       HexColor("#1A0DAB")))
    toc_line_page = _resolve_text(style.get("tocLinePage", {}),
                                  TextStyle(DEFAULT_FONT, 10.0, 15.0, grey))

    # Photo grid.
    row_box = _resolve_insets(style.get("photoRow", {}), "margin",
                              Insets(bottom=row_gap_pt))
    row_gap_final = row_box.bottom
    cell_margin = _resolve_insets(style.get("photoCell", {}), "margin", Insets())
    cell_padding = _resolve_insets(style.get("photoCell", {}), "padding", Insets())
    square_padding = _resolve_insets(style.get("photoSquare", {}), "padding",
                                     Insets())
    info_padding = _resolve_insets(style.get("photoInfo", {}), "padding",
                                   Insets())

    # Captions.
    filename = _resolve_text(style.get("filename", {}),
                             TextStyle(DEFAULT_FONT, CAPTION_NAME_SIZE,
                                       CAPTION_NAME_SIZE * 1.2, black))
    datetime = _resolve_text(style.get("datetime", {}),
                             TextStyle(DEFAULT_FONT, CAPTION_DATE_SIZE,
                                       CAPTION_DATE_SIZE * 1.2, grey))
    filename_small = _small(filename, CAPTION_NAME_SIZE, CAPTION_NAME_SIZE_SMALL,
                            "filename" in style and "lineHeight" in style["filename"])
    datetime_small = _small(datetime, CAPTION_DATE_SIZE, CAPTION_DATE_SIZE_SMALL,
                            "datetime" in style and "lineHeight" in style["datetime"])

    pagination = _resolve_text(style.get("pagination", {}),
                               TextStyle(DEFAULT_FONT, 8.0, 9.6, grey))

    return Theme(
        content_padding=content_pad, toc_padding=toc_pad, headings=headings,
        toc_section=toc_section, toc_line=toc_line, toc_line_page=toc_line_page,
        row_gap=row_gap_final, col_gap=col_gap_pt,
        cell_margin=cell_margin, cell_padding=cell_padding,
        square_padding=square_padding, info_padding=info_padding,
        filename=filename, filename_small=filename_small,
        datetime=datetime, datetime_small=datetime_small,
        pagination=pagination,
    )


def _small(base: TextStyle, ref_size: float, ref_small: float,
           explicit_leading: bool) -> TextStyle:
    """Compact caption: one level smaller, keeping the same drop as the
    defaults (or the user's size minus that same delta)."""
    delta = ref_size - ref_small
    size = max(base.size - delta, 5.0)
    leading = base.leading if explicit_leading else size * 1.2
    return replace(base, size=size, leading=leading)


# ---- JSONC loading -------------------------------------------------------
def _strip_jsonc(text: str) -> str:
    """Remove // and /* */ comments, ignoring those inside string literals."""
    out = []
    i, n = 0, len(text)
    in_str = False
    quote = ""
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:      # keep escaped char verbatim
                out.append(text[i + 1])
                i += 2
                continue
            if ch == quote:
                in_str = False
            i += 1
            continue
        if ch in ('"', "'"):
            in_str = True
            quote = ch
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] not in "\r\n":
                i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def load_style_file(path: str) -> dict:
    """Load a JSONC style file into a dict (raises ValueError on bad JSON)."""
    import json

    with open(path, "r", encoding="utf-8") as fh:
        raw = fh.read()
    try:
        data = json.loads(_strip_jsonc(raw))
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid style file {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"style file {path} must contain a JSON object")
    return data


def find_style_file(folder: str) -> Optional[str]:
    """Return the auto-pickup style file in ``folder`` if present."""
    candidate = os.path.join(folder, STYLE_FILENAME)
    return candidate if os.path.isfile(candidate) else None


# ---- Template export -----------------------------------------------------
def _n(v: float) -> str:
    """Format a point value as a compact px number."""
    return f"{v:.1f}".rstrip("0").rstrip(".")


def _text_block(name: str, t: TextStyle, comment: str) -> str:
    return (f'  // {comment}\n'
            f'  "{name}": {{\n'
            f'    "fontFamily": "{font_family_name(t.font)}",\n'
            f'    "fontSize": {_n(t.size)},\n'
            f'    "lineHeight": {_n(t.leading)},\n'
            f'    "color": "{color_hex(t.color)}"\n'
            f'  }}')


def _pad_block(name: str, box: Insets, comment: str, prop: str = "padding") -> str:
    cap = prop.capitalize()
    return (f'  // {comment}\n'
            f'  "{name}": {{\n'
            f'    "{prop}Top": {_n(box.top)},\n'
            f'    "{prop}Right": {_n(box.right)},\n'
            f'    "{prop}Bottom": {_n(box.bottom)},\n'
            f'    "{prop}Left": {_n(box.left)}\n'
            f'  }}')


def export_template(theme: Theme) -> str:
    """Render the current effective theme as a documented JSONC template."""
    blocks: list[str] = []

    blocks.append(_pad_block(
        "page", theme.content_padding,
        "Page margins (edge-to-content inset) applied to all pages."))
    blocks.append(_pad_block(
        "pageContent", theme.content_padding,
        "Overrides for photo pages only."))
    blocks.append(_pad_block(
        "pageToc", theme.toc_padding,
        "Overrides for the Table of Contents page only."))

    for level in range(4):
        h = theme.heading(level)
        blocks.append(
            f'  // Heading level {level + 1} '
            f'({"title" if level == 0 else "subheader H" + str(level + 1)}).\n'
            f'  "h{level + 1}": {{\n'
            f'    "fontFamily": "{font_family_name(h.text.font)}",\n'
            f'    "fontSize": {_n(h.text.size)},\n'
            f'    "lineHeight": {_n(h.text.leading)},\n'
            f'    "color": "{color_hex(h.text.color)}",\n'
            f'    "marginTop": {_n(h.space_before)},\n'
            f'    "marginBottom": {_n(h.space_after)}\n'
            f'  }}')

    blocks.append(_pad_block(
        "tocSection", theme.toc_section,
        "Space around the block of ToC entries.", prop="margin"))
    blocks.append(_text_block("tocLine", theme.toc_line, "ToC entry text."))
    blocks.append(_text_block("tocLinePage", theme.toc_line_page,
                              "ToC entry page number."))

    blocks.append(
        f'  // Vertical gap between photo rows.\n'
        f'  "photoRow": {{\n'
        f'    "marginBottom": {_n(theme.row_gap)}\n'
        f'  }}')
    blocks.append(_pad_block("photoCell", theme.cell_padding,
                             "Inset inside each photo cell.", prop="padding"))
    blocks.append(_pad_block("photoSquare", theme.square_padding,
                             "Inset of the photo within its square.",
                             prop="padding"))
    blocks.append(_pad_block("photoInfo", theme.info_padding,
                             "Inset around the filename/datetime block.",
                             prop="padding"))
    blocks.append(_text_block("filename", theme.filename,
                              "Filename text under each photo."))
    blocks.append(_text_block("datetime", theme.datetime,
                              "Capture-datetime text under each photo."))
    blocks.append(_text_block("pagination", theme.pagination,
                              "Page-number footer."))

    header = (
        "// Photo Profile PDF — style overrides.\n"
        "// Sizes are in px (1px = 1pt). Colors are #RRGGBB.\n"
        "// Any key or property you delete falls back to the built-in default.\n"
        "// Values below reflect the current defaults (plus any CLI size flags).\n"
    )
    return header + "{\n" + ",\n\n".join(blocks) + "\n}\n"
