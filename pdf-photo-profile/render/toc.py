"""Printed table-of-contents page and the rule for when to show it."""

from __future__ import annotations

from typing import Optional

from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, Table, TableStyle

from models import Section
from .elements import (
    TOC_NAME_STYLE,
    TOC_PAGE_STYLE,
    HeadingP,
    PageMarker,
    escape,
    heading_style,
    section_key,
)
from .layout import Layout


def should_show_toc(sections: list[Section]) -> bool:
    """Decide whether a printed ToC page is warranted.

    Shown only when there is at least one valid (photo-bearing) subfolder AND
    it is not a lone entry: the root has adjacent photos, or there are >= 2
    valid subfolders, or the sole subfolder has valid subfolders nested inside.
    (Scanner only emits sections whose subtree contains photos, so any section
    with level >= 1 is a valid subfolder.)
    """
    if not sections:
        return False
    root_has_photos = bool(sections[0].groups) if sections[0].level == 0 else True
    level1 = sum(1 for s in sections if s.level == 1)
    nested = any(s.level >= 2 for s in sections)
    return level1 >= 1 and (root_has_photos or level1 >= 2 or nested)


def toc_flowables(layout: Layout, sections: list[Section],
                  title: Optional[str], pages: dict,
                  page_info: Optional[dict] = None,
                  linked: bool = True, page_placeholder: str = "") -> list:
    """Build the front ToC page: main title (or a 'Table of Contents:'
    heading when no title), then entries with photo-page numbers.

    With ``linked`` the entry names are clickable anchors; the preview passes
    False since most link targets don't exist in a one-photo-page file, and
    shows ``page_placeholder`` ('x') instead of unresolved page numbers. When
    ``page_info`` is given, a page break plus start-of-content marker is
    appended (the full build's numbering hand-off).
    """
    flow: list = []

    if title:
        flow.append(HeadingP(escape(title), heading_style(0),
                             key="doc-title", outline_title=title,
                             outline_level=0, page_h=layout.page_h,
                             outline=True))
    else:
        flow.append(Paragraph("Table of Contents:", heading_style(0)))

    rows = []
    for i, sec in enumerate(sections):
        if sec.level < 1 or not sec.title:
            continue
        key = section_key(i)
        indent = (sec.level - 1) * 14
        name_style = ParagraphStyle(name=f"TocName{i}", parent=TOC_NAME_STYLE,
                                    leftIndent=indent)
        escaped = escape(sec.title)
        text = (f'<a href="#{key}" color="#1a0dab">{escaped}</a>'
                if linked else escaped)
        name = Paragraph(text, name_style)
        page_no = pages.get(key)
        page = Paragraph(str(page_no) if page_no else page_placeholder,
                        TOC_PAGE_STYLE)
        rows.append([name, page])

    if rows:
        table = Table(rows,
                      colWidths=[layout.content_w - 14 * mm, 14 * mm])
        table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 1),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
        ]))
        flow.append(table)

    if page_info is not None:
        flow.append(PageBreak())
        flow.append(PageMarker(page_info))
    return flow
