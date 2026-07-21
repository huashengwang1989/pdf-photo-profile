"""Turn scanned sections into a platypus flowable story."""

from __future__ import annotations

from typing import Optional

from reportlab.platypus import KeepTogether, Spacer, Table

from models import Section
from .elements import (
    HeadingP,
    PageBreakIfNotTop,
    cell,
    escape,
    heading_style,
    row_table,
    section_key,
)
from .layout import Layout

# One thumbnail result: (output_path_or_None, (w, h)_or_None).
ThumbInfo = tuple[Optional[str], Optional[tuple[int, int]]]


def build_story(layout: Layout, sections: list[Section], title: Optional[str],
                thumb_info: list[ThumbInfo], keep_together: bool = True,
                registry: Optional[dict] = None, outline: bool = False,
                outline_offset: int = 0) -> tuple[list, list[int]]:
    """Build the flowable story plus a parallel list giving the number of
    photos each flowable represents (0 for headings/spacers). The counts let
    the preview mode estimate the total page count from page 1.

    With ``keep_together`` (normal builds) rows are wrapped in KeepTogether so
    page breaks never split a photo from its caption or orphan a heading, and
    first-level (H2) subsections start on a fresh page (the first one may sit
    under the main title). The preview path sets it False: KeepTogether always
    reports "force a split", which Frame.addFromList (one-page fill) can't
    place, and it renders a single page anyway.

    Inter-section spacing comes from each heading's level-based spacing; rows
    within a section are separated by ``row_gap`` spacers.

    Headings are link/bookmark anchors: ``registry`` (if given) collects
    anchor-key -> physical page while building; ``outline`` adds sidebar
    bookmark entries at level ``section.level + outline_offset``.
    """
    story: list = []
    counts: list[int] = []

    def add(flowable, photos: int = 0) -> None:
        story.append(flowable)
        counts.append(photos)

    counter = 0
    seen_h2 = False
    for i, sec in enumerate(sections):
        # Non-first H2 sections always begin on a new page.
        force_break = keep_together and sec.level == 1 and seen_h2
        if sec.level == 1:
            seen_h2 = True

        heading_text = title if sec.level == 0 else sec.title
        heading = None
        if heading_text:
            # At the top of a forced-break page, drop the extra top margin.
            style = (heading_style(sec.level, space_before=0.0)
                     if force_break else heading_style(sec.level))
            heading = HeadingP(
                escape(heading_text), style,
                key=("doc-title" if sec.level == 0 else section_key(i)),
                outline_title=heading_text,
                outline_level=sec.level + outline_offset,
                page_h=layout.page_h,
                registry=registry,
                outline=outline,
            )

        # Build grid rows for this section, tracking photos per row.
        row_tables: list[Table] = []
        row_counts: list[int] = []
        cells: list = []
        for group in sec.groups:
            thumb_path, size = thumb_info[counter]
            counter += 1
            cells.append(cell(layout, group, thumb_path, size))
            if len(cells) == layout.cols:
                row_tables.append(row_table(layout, cells))
                row_counts.append(len(cells))
                cells = []
        if cells:
            row_tables.append(row_table(layout, cells))
            row_counts.append(len(cells))

        if force_break:
            add(PageBreakIfNotTop(layout.usable_h), 0)

        if keep_together:
            # Emit heading with the first row kept together (avoid orphan header).
            if heading is not None and row_tables:
                add(KeepTogether([heading, row_tables[0]]), row_counts[0])
                rest = list(zip(row_tables[1:], row_counts[1:]))
            elif heading is not None:
                add(heading, 0)
                rest = []
            else:
                rest = list(zip(row_tables, row_counts))

            for rt, rc in rest:
                add(Spacer(0, layout.row_gap), 0)
                # Keep each grid row (photo + captions) intact across page cuts.
                add(KeepTogether(rt), rc)
        else:
            # Plain flowables so Frame.addFromList can fill a single page.
            if heading is not None:
                add(heading, 0)
            for j, (rt, rc) in enumerate(zip(row_tables, row_counts)):
                if j > 0:
                    add(Spacer(0, layout.row_gap), 0)
                add(rt, rc)

    return story, counts
