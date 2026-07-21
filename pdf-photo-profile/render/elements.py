"""Reusable PDF building blocks: paragraph styles, photo cells, grid rows,
heading/anchor flowables, and the page-number stamp."""

from __future__ import annotations

from typing import Optional

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Flowable, Image, Paragraph, Table, TableStyle

from constants import (
    BOTTOM_NUM_Y,
    CAPTION_COMPACT_MAX_SQUARE,
    CAPTION_DATE_SIZE,
    CAPTION_DATE_SIZE_SMALL,
    CAPTION_NAME_SIZE,
    CAPTION_NAME_SIZE_SMALL,
    HEADING_SIZE_DEFAULT,
    HEADING_SIZES,
    HEADING_SPACE_BEFORE,
    HEADING_SPACE_BEFORE_DEFAULT,
    heading_space_after_factor,
)
from .layout import Layout


# ---- Paragraph styles ----------------------------------------------------
def heading_style(level: int,
                  space_before: Optional[float] = None) -> ParagraphStyle:
    """H1 for level 0, H2 for level 1, etc.

    ``space_before`` overrides the level's default top margin (used to zero it
    at the top of a fresh page). Space below is a fraction of the heading's own
    line height: ~1 line for H1, ~0.8 for H2, tapering for deeper levels.
    """
    size = HEADING_SIZES.get(level, HEADING_SIZE_DEFAULT)
    leading = size * 1.2
    if space_before is None:
        space_before = HEADING_SPACE_BEFORE.get(level, HEADING_SPACE_BEFORE_DEFAULT)
    space_after = heading_space_after_factor(level) * leading
    return ParagraphStyle(
        name=f"H{level + 1}_sb{int(space_before)}",
        fontName="Helvetica-Bold",
        fontSize=size,
        leading=leading,
        spaceBefore=space_before,
        spaceAfter=space_after,
        textColor=colors.black,
    )


def _name_style(size: float) -> ParagraphStyle:
    return ParagraphStyle(
        name=f"Filename{int(size * 10)}",
        fontName="Helvetica",
        fontSize=size,
        leading=size * 1.2,
        alignment=TA_CENTER,
        textColor=colors.black,
    )


def _date_style(size: float) -> ParagraphStyle:
    return ParagraphStyle(
        name=f"DateTime{int(size * 10)}",
        fontName="Helvetica",
        fontSize=size,
        leading=size * 1.2,
        alignment=TA_CENTER,
        textColor=colors.grey,
    )


# Regular and compact (small-square) caption styles.
NAME_STYLE = _name_style(CAPTION_NAME_SIZE)
NAME_STYLE_SMALL = _name_style(CAPTION_NAME_SIZE_SMALL)
DATE_STYLE = _date_style(CAPTION_DATE_SIZE)
DATE_STYLE_SMALL = _date_style(CAPTION_DATE_SIZE_SMALL)

TOC_NAME_STYLE = ParagraphStyle(
    name="TocName",
    fontName="Helvetica",
    fontSize=10,
    leading=15,
    textColor=colors.black,
)

TOC_PAGE_STYLE = ParagraphStyle(
    name="TocPage",
    fontName="Helvetica",
    fontSize=10,
    leading=15,
    alignment=2,  # right
    textColor=colors.grey,
)


def escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _fit(w: int, h: int, box: float) -> tuple[float, float]:
    """Scale (w, h) to fit within a square of side ``box``, keeping aspect."""
    if w <= 0 or h <= 0:
        return box, box
    scale = min(box / w, box / h)
    return w * scale, h * scale


def cell(layout: Layout, group, thumb_path: Optional[str],
         thumb_size: Optional[tuple[int, int]]) -> Table:
    """Build the flowable for one photo cell (image + filenames + datetime).

    Caption fonts drop one level when squares get small (see
    ``CAPTION_COMPACT_MAX_SQUARE``)."""
    compact = layout.square <= CAPTION_COMPACT_MAX_SQUARE
    name_style = NAME_STYLE_SMALL if compact else NAME_STYLE
    date_style = DATE_STYLE_SMALL if compact else DATE_STYLE

    rows: list = []
    if thumb_path and thumb_size:
        dw, dh = _fit(thumb_size[0], thumb_size[1], layout.square)
        img = Image(thumb_path, width=dw, height=dh)
    else:
        img = Paragraph("<font color='grey'>[no preview]</font>", name_style)
    rows.append([img])

    for fname in group.filenames:
        rows.append([Paragraph(escape(fname), name_style)])
    if group.datetime:
        rows.append([Paragraph(escape(group.datetime), date_style)])

    inner = Table(rows, colWidths=[layout.square])
    inner.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
        # image row: fixed square height, image sits at the bottom
        ("VALIGN", (0, 0), (0, 0), "BOTTOM"),
        ("TOPPADDING", (0, 0), (0, 0), 0),
        ("BOTTOMPADDING", (0, 0), (0, 0), 2),
    ]))
    # Force the image row to occupy a full square so rows align.
    inner._argH[0] = layout.square  # type: ignore[attr-defined]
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


def stamp_page_number(layout: Layout, cnv, shown: int, total: int) -> None:
    """Draw '<shown> / <total>' at the bottom-right of the current page."""
    cnv.saveState()
    cnv.setFont("Helvetica", 8)
    cnv.setFillColor(colors.grey)
    cnv.drawRightString(layout.page_w - layout.margin, BOTTOM_NUM_Y,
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
