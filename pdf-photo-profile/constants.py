"""Central constants: file extensions, thumbnail settings, and base layout
values. Kept in one place so they're easy to find and tune."""

from __future__ import annotations

from reportlab.lib.units import mm

# ---- File extensions (lowercase, no leading dot) ------------------------
RAW_EXTS = {
    "arw", "cr2", "cr3", "nef", "nrw", "dng", "raf",
    "orf", "rw2", "pef", "srw", "sr2", "raw", "3fr",
}

IMAGE_EXTS = {
    "jpg", "jpeg", "png", "heic", "heif", "tif", "tiff",
    "webp", "bmp", "gif",
} | RAW_EXTS

MOVIE_EXTS = {"mov", "mp4", "m4v", "avi", "mkv", "hevc"}

# Preference order for choosing a group's thumbnail source (non-RAW first).
THUMB_PREF = ["heic", "heif", "jpg", "jpeg", "png", "tif", "tiff",
              "webp", "bmp", "gif"]

# ---- Thumbnail generation -----------------------------------------------
THUMB_MAX_PX = 500          # default long-edge pixel cap (no --dpi given)
PARALLEL_MIN = 16           # below this many photos, skip the process pool

# ---- Base layout values (scaled/overridden per build) -------------------
DEFAULT_COLS = 5
BASE_MARGIN = 15 * mm        # page margin (all four sides)
BASE_COL_GAP = 4 * mm       # horizontal gap between columns
BASE_ROW_GAP = 6 * mm       # vertical gap between grid rows
BOTTOM_NUM_Y = 8 * mm       # baseline for the page-number footer

# Named "size" levels for margins/gaps: default/medium keep the base value;
# small/narrow halve it.
SIZE_SCALE = {"default": 1.0, "medium": 1.0, "small": 0.5, "narrow": 0.5}

# ---- Heading appearance --------------------------------------------------
# Font size per heading level (0 = H1 title, 1 = H2, ...).
HEADING_SIZES = {0: 20, 1: 16, 2: 13, 3: 12}
HEADING_SIZE_DEFAULT = 11

# Space above each heading level (H2 gets the most, tapering for H3/H4/...).
HEADING_SPACE_BEFORE = {0: 0.0, 1: 24.0, 2: 16.0, 3: 12.0}
HEADING_SPACE_BEFORE_DEFAULT = 10.0

# Space below a heading, as a multiple of its own line height:
# H1 ~ 1 line, H2 ~ 0.8, tapering by 0.2 per level down to a 0.4 floor.
def heading_space_after_factor(level: int) -> float:
    return max(1.0 - 0.2 * level, 0.4)

# ---- Caption sizing ------------------------------------------------------
# When photo squares get small, drop the caption fonts one level (filename
# ~12px -> ~10px, datetime ~10px -> ~8px). The threshold is the square width
# you get at 7 columns on A4 with default margin/gap (~61.5pt), so "> 6
# columns under A4 default" trips it, and equivalent squares from other page
# sizes / margins / gaps behave the same.
CAPTION_COMPACT_MAX_SQUARE = 62.0  # points

CAPTION_NAME_SIZE = 8.0        # ~12px
CAPTION_NAME_SIZE_SMALL = 7.0  # ~10px
CAPTION_DATE_SIZE = 7.0        # ~10px
CAPTION_DATE_SIZE_SMALL = 6.0  # ~8px
