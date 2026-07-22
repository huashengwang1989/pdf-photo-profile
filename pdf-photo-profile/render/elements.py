"""Reusable PDF building blocks: paragraph styles, photo cells, grid rows,
heading/anchor flowables, and the page-number stamp. All styling comes from a
resolved Theme so it can be overridden by the user's style file."""

from __future__ import annotations

from typing import Optional

from reportlab.lib.enums import TA_CENTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Flowable, Image, Paragraph, Table, TableStyle

from constants import BOTTOM_NUM_Y, CAPTION_COMPACT_MAX_SQUARE
from .layout import Layout
from .theme import HeadingStyle, TextStyle, Theme


# ---- Style helpers -------------------------------------------------------
def para_style(name: str, t: TextStyle, *, align: int = TA_CENTER,
               left_indent: float = 0.0,
               space_before: float = 0.0,
               space_after: float = 0.0) -> ParagraphStyle:
    """Build a reportlab ParagraphStyle from a resolved TextStyle."""
    return ParagraphStyle(
        name=name,
        fontName=t.font,
        fontSize=t.size,
        leading=t.leading,
        textColor=t.color,
        alignment=align,
        leftIndent=left_indent,
        spaceBefore=space_before,
        spaceAfter=space_after,
    )


def heading_style(h: HeadingStyle, *, space_before: Optional[float] = None
                  ) -> ParagraphStyle:
    sb = h.space_before if space_before is None else space_before
    return ParagraphStyle(
        name="Heading",
        fontName=h.text.font,
        fontSize=h.text.size,
        leading=h.text.leading,
        textColor=h.text.color,
        spaceBefore=sb,
        spaceAfter=h.space_after,
    )


def escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _fit(w: int, h: int, box_w: float, box_h: float) -> tuple[float, float]:
    """Scale (w, h) to fit within box_w x box_h, keeping aspect."""
    if w <= 0 or h <= 0:
        return box_w, box_h
    scale = min(box_w / w, box_h / h)
    return w * scale, h * scale


def cell(theme: Theme, layout: Layout, group, thumb_path: Optional[str],
         thumb_size: Optional[tuple[int, int]]) -> Table:
    """Build the flowable for one photo cell (image + filenames + datetime).

    Caption fonts drop one level when squares get small; photo-square and
    photo-info insets come from the theme."""
    compact = layout.square <= CAPTION_COMPACT_MAX_SQUARE
    name_t = theme.filename_small if compact else theme.filename
    date_t = theme.datetime_small if compact else theme.datetime
    name_style = para_style("Filename", name_t)
    date_style = para_style("DateTime", date_t)

    sq_pad = theme.square_padding
    info_pad = theme.info_padding

    # Image drawn inside the square minus the square padding.
    box_w = max(layout.square - sq_pad.x, 1.0)
    box_h = max(layout.square - sq_pad.y, 1.0)
    if thumb_path and thumb_size:
        dw, dh = _fit(thumb_size[0], thumb_size[1], box_w, box_h)
        img = Image(thumb_path, width=dw, height=dh)
    else:
        img = Paragraph("<font color='grey'>[no preview]</font>", name_style)

    rows: list = [[img]]
    style_cmds = [
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
        # image row: fixed square height, image sits at the bottom
        ("VALIGN", (0, 0), (0, 0), "BOTTOM"),
        ("TOPPADDING", (0, 0), (0, 0), sq_pad.top),
        ("BOTTOMPADDING", (0, 0), (0, 0), sq_pad.bottom + 2),
    ]

    first_info_row = len(rows)
    for fname in group.filenames:
        rows.append([Paragraph(escape(fname), name_style)])
    if group.datetime:
        rows.append([Paragraph(escape(group.datetime), date_style)])
    # Space above the info block.
    if len(rows) > first_info_row and info_pad.top:
        style_cmds.append(("TOPPADDING", (0, first_info_row),
                           (0, first_info_row), 1 + info_pad.top))

    inner = Table(rows, colWidths=[layout.square])
    inner.setStyle(TableStyle(style_cmds))
    # Force the image row to occupy a full square so rows align.
    inner._argH[0] = layout.square  # type: ignore[attr-defined]

    # Optional cell padding/margin: wrap in an outer 1-cell table.
    cm, cp = theme.cell_margin, theme.cell_padding
    if any((cm.x, cm.y, cp.x, cp.y)):
        outer = Table([[inner]], colWidths=[layout.square])
        outer.setStyle(TableStyle([
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), cp.left),
            ("RIGHTPADDING", (0, 0), (-1, -1), cp.right),
            ("TOPPADDING", (0, 0), (-1, -1), cm.top + cp.top),
            ("BOTTOMPADDING", (0, 0), (-1, -1), cm.bottom + cp.bottom),
        ]))
        return outer
    return inner


def row_table(layout: Layout, cells: list) -> Table:
    """Assemble up to ``layout.cols`` cells into one grid row with gaps."""
    while len(cells) < layout.cols:
        cells.append("")
    table = Table([cells], colWidths=[layout.col_full_w] * layout.cols)
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), layout.cell_pad),
        ("RIGHTPADDING", (0, 0), (-1, -1), layout.cell_pad),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    return table


def stamp_page_number(theme: Theme, layout: Layout, cnv,
                      shown: int, total: int) -> None:
    """Draw '<shown> / <total>' at the bottom-right of the current page."""
    t = theme.pagination
    cnv.saveState()
    cnv.setFont(t.font, t.size)
    cnv.setFillColor(t.color)
    cnv.drawRightString(layout.page_w - layout.margins.right, BOTTOM_NUM_Y,
                        f"{shown} / {total}")
    cnv.restoreState()


def section_key(index: int) -> str:
    return f"sec{index}"


class HeadingP(Paragraph):
    """A heading Paragraph that, when drawn, drops a named bookmark, records
    its (physical) page number in ``registry``, and optionally adds a PDF
    outline (sidebar bookmark) entry."""

    def __init__(self, text: str, style: ParagraphStyle, *, key: str,
                 outline_title: str, outline_level: int, page_h: float,
                 registry: Optional[dict] = None,
                 outline: bool = False) -> None:
        super().__init__(text, style)
        self._key = key
        self._outline_title = outline_title
        self._outline_level = outline_level
        self._page_h = page_h
        self._registry = registry
        self._outline = outline

    def draw(self) -> None:
        canv = self.canv
        # Anchor slightly above the heading so link jumps show it in context.
        _x, y = canv.absolutePosition(0, self.height)
        canv.bookmarkPage(self._key, fit="XYZ", left=0,
                          top=min(y + 12, self._page_h))
        if self._registry is not None:
            self._registry[self._key] = canv.getPageNumber()
        if self._outline and self._outline_level >= 0:
            canv.addOutlineEntry(self._outline_title, self._key,
                                 level=self._outline_level, closed=False)
        super().draw()


class PageMarker(Flowable):
    """Invisible zero-height flowable recording the physical page it lands on
    into ``page_info['first']`` (start of numbered photo content)."""

    def __init__(self, page_info: dict) -> None:
        super().__init__()
        self._page_info = page_info

    def wrap(self, aW: float, aH: float) -> tuple[float, float]:
        return 0, 0

    def draw(self) -> None:
        self._page_info["first"] = self.canv.getPageNumber()


class PageBreakIfNotTop(Flowable):
    """Force a page break, unless the frame is already at its top.

    Lets a first-level subheading always start a fresh page while avoiding a
    leading blank page: at the top of a page it takes no space; otherwise it
    consumes the rest of the page so the next flowable starts on a new one.
    """

    def __init__(self, usable_h: float) -> None:
        super().__init__()
        self._usable_h = usable_h

    def wrap(self, aW: float, aH: float) -> tuple[float, float]:
        if aH >= self._usable_h - 1.0:   # effectively at the top -> do nothing
            return 0, 0
        return aW, aH                    # eat the remaining height -> break

    def draw(self) -> None:  # nothing to paint
        pass
