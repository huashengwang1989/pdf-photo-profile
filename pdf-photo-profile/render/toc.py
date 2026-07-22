"""Printed table-of-contents page and the rule for when to show it."""

from __future__ import annotations

from typing import Optional

from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.platypus import Paragraph, Spacer, Table, TableStyle

from models import Section
from .elements import (
    HeadingP,
    escape,
    heading_style,
    para_style,
    section_key,
)
from .layout import Layout
from .theme import Theme, color_hex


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


def toc_flowables(theme: Theme, layout: Layout, sections: list[Section],
                  title: Optional[str], pages: dict,
                  linked: bool = True, page_placeholder: str = "") -> list:
    """Build the front ToC page content: main title (or a 'Table of Contents:'
    heading when no title), then entries with photo-page numbers. The caller
    adds the page break / template hand-off.

    With ``linked`` the entry names are clickable anchors; the preview passes
    False since most link targets don't exist in a one-photo-page file, and
    shows ``page_placeholder`` ('x') instead of unresolved page numbers.
    """
    flow: list = []
    title_style = heading_style(theme.heading(0))

    if title:
        flow.append(HeadingP(escape(title), title_style,
                             key="doc-title", outline_title=title,
                             outline_level=0, page_h=layout.page_h,
                             outline=True))
    else:
        flow.append(Paragraph("Table of Contents:", title_style))

    if theme.toc_section.top:
        flow.append(Spacer(0, theme.toc_section.top))

    line_hex = color_hex(theme.toc_line.color)
    page_style = para_style("TocPage", theme.toc_line_page, align=TA_RIGHT)

    rows = []
    for i, sec in enumerate(sections):
        if sec.level < 1 or not sec.title:
            continue
        key = section_key(i)
        name_style = para_style("TocName", theme.toc_line, align=TA_LEFT,
                                left_indent=(sec.level - 1) * 14)
        escaped = escape(sec.title)
        text = (f'<a href="#{key}" color="{line_hex}">{escaped}</a>'
                if linked else escaped)
        name = Paragraph(text, name_style)
        page_no = pages.get(key)
        page = Paragraph(str(page_no) if page_no else page_placeholder,
                        page_style)
        rows.append([name, page])

    if rows:
        num_w = max(theme.toc_line_page.size * 2.2, 20.0)
        table = Table(rows, colWidths=[layout.content_w - num_w, num_w])
        table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 1),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
        ]))
        flow.append(table)

    return flow
