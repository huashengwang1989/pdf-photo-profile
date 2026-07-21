"""Page-size resolution: turn a size name + orientation into (width, height)
points, using reportlab's named sizes plus a couple of aliases."""

from __future__ import annotations

from reportlab.lib import pagesizes
from reportlab.lib.pagesizes import landscape, portrait

# Extra named sizes on top of what reportlab.lib.pagesizes exposes.
_SIZE_ALIASES = {"LETTER": pagesizes.LETTER, "LEGAL": pagesizes.LEGAL}


def resolve_page_size(name: str, orientation: str) -> tuple[float, float]:
    """Resolve a size name (e.g. 'A4', 'letter') + orientation to (w, h) points.

    Raises ValueError for an unknown size or orientation.
    """
    key = (name or "A4").strip().upper()
    size = _SIZE_ALIASES.get(key) or getattr(pagesizes, key, None)
    if size is None:
        raise ValueError(f"Unknown page size: {name!r}")

    orient = (orientation or "vertical").strip().lower()
    if orient in ("h", "horizontal", "landscape"):
        return landscape(size)
    if orient in ("v", "vertical", "portrait"):
        return portrait(size)
    raise ValueError(f"Unknown orientation: {orientation!r}")
