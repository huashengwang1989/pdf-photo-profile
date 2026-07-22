"""Per-build page geometry."""

from __future__ import annotations

from dataclasses import dataclass

from .theme import Insets


@dataclass(frozen=True)
class Layout:
    """Geometry for one build: page size, columns, per-side page margins, gap."""

    page_w: float
    page_h: float
    margins: Insets      # page edge-to-content inset (top/right/bottom/left)
    cols: int
    col_gap: float
    row_gap: float
    content_w: float
    col_full_w: float    # full column stride
    cell_pad: float      # padding each side of a column -> col_gap total
    square: float        # square photo area inside a cell

    @property
    def usable_h(self) -> float:
        return self.page_h - self.margins.y

    @property
    def content_x(self) -> float:
        return self.margins.left

    @property
    def content_y(self) -> float:
        return self.margins.bottom


def make_layout(page_size: tuple[float, float], cols: int,
                margins: Insets, col_gap: float, row_gap: float) -> Layout:
    page_w, page_h = page_size
    cols = max(int(cols), 1)
    content_w = page_w - margins.x
    col_full_w = content_w / cols
    # Keep the square positive even with many columns / large gaps.
    square = max(col_full_w - col_gap, 1.0)
    return Layout(
        page_w=page_w,
        page_h=page_h,
        margins=margins,
        cols=cols,
        col_gap=col_gap,
        row_gap=row_gap,
        content_w=content_w,
        col_full_w=col_full_w,
        cell_pad=col_gap / 2,
        square=square,
    )


def frame_rect(page_size: tuple[float, float], margins: Insets
               ) -> tuple[float, float, float, float]:
    """(x, y, width, height) of the content frame for the given page margins."""
    page_w, page_h = page_size
    return (margins.left, margins.bottom,
            page_w - margins.x, page_h - margins.y)
