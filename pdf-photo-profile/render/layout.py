"""Per-build page geometry."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from constants import (
    BASE_COL_GAP,
    BASE_MARGIN,
    BASE_ROW_GAP,
    DEFAULT_COLS,
    SIZE_SCALE,
)


def scale_for(name: Optional[str]) -> float:
    """Map a size level ('default'/'medium'/'small'/'narrow') to a factor."""
    return SIZE_SCALE.get((name or "default").strip().lower(), 1.0)


@dataclass(frozen=True)
class Layout:
    """Geometry for one build: depends on page size, columns, margin, gaps."""

    page_w: float
    page_h: float
    margin: float
    cols: int
    col_gap: float
    row_gap: float
    content_w: float
    col_full_w: float   # full column stride
    cell_pad: float     # padding each side of a column -> col_gap total
    square: float       # square photo area inside a cell

    @property
    def usable_h(self) -> float:
        return self.page_h - 2 * self.margin


def make_layout(page_size: tuple[float, float],
                cols: int = DEFAULT_COLS,
                margin: float = BASE_MARGIN,
                col_gap: float = BASE_COL_GAP,
                row_gap: float = BASE_ROW_GAP) -> Layout:
    page_w, page_h = page_size
    cols = max(int(cols), 1)
    content_w = page_w - 2 * margin
    col_full_w = content_w / cols
    # Keep the square positive even with many columns / large gaps.
    square = max(col_full_w - col_gap, 1.0)
    return Layout(
        page_w=page_w,
        page_h=page_h,
        margin=margin,
        cols=cols,
        col_gap=col_gap,
        row_gap=row_gap,
        content_w=content_w,
        col_full_w=col_full_w,
        cell_pad=col_gap / 2,
        square=square,
    )
