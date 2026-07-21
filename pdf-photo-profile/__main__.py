"""CLI entry point for the photo-profile PDF generator.

Usage:
    python pdf-photo-profile <path-to-folder> [--title TITLE] [--filename NAME.pdf]
"""

from __future__ import annotations

import argparse
import os
import sys

from render import build_pdf
from scanner import build_sections

DEFAULT_FILENAME = "compiled-photos.pdf"


def _unique_path(folder: str, filename: str) -> str:
    """Return a non-colliding path in ``folder`` by appending _001, _002, ..."""
    base, ext = os.path.splitext(filename)
    if not ext:
        ext = ".pdf"
    candidate = os.path.join(folder, base + ext)
    if not os.path.exists(candidate):
        return candidate
    i = 1
    while True:
        candidate = os.path.join(folder, f"{base}_{i:03d}{ext}")
        if not os.path.exists(candidate):
            return candidate
        i += 1


def _count_photos(sections) -> int:
    return sum(len(s.groups) for s in sections)


def _columns_arg(value: str) -> int:
    """Lenient column parser: 0, negative, or non-numeric all fall back to 5."""
    try:
        n = int(value)
    except (TypeError, ValueError):
        return 5
    return n if n > 0 else 5


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="pdf-photo-profile",
        description="Compile a folder of photos into a grid PDF contact sheet.",
    )
    parser.add_argument("folder", help="Path to the folder of photos to compile.")
    parser.add_argument("--title", "-t", default=None,
                        help="Optional title, shown as the heading on page 1.")
    parser.add_argument("--filename", "-f", default=DEFAULT_FILENAME,
                        help=f"Output filename (default: {DEFAULT_FILENAME}).")
    parser.add_argument("--size", "-sz", default="A4",
                        help="Page size: A4 (default), letter, legal, A3, A5, ...")
    parser.add_argument("--orientation", "-o", default="vertical",
                        help="Page orientation: v/vertical (default) or h/horizontal.")
    parser.add_argument("--quiet", "-q", action="store_true",
                        help="Suppress the progress bar and per-page logging.")
    parser.add_argument("--jobs", "-j", type=int, default=0,
                        help="Parallel worker processes for thumbnails "
                             "(default: one per CPU core; 1 = sequential).")
    parser.add_argument("--column", "-c", "-col", dest="column",
                        type=_columns_arg, default=5,
                        help="Number of grid columns (default 5; 0/invalid = 5).")
    _size_levels = ["default", "medium", "small", "narrow"]
    parser.add_argument("--col-gap-size", "-cg", dest="col_gap",
                        choices=_size_levels, default="default",
                        help="Gap between columns (small/narrow = half).")
    parser.add_argument("--row-gap-size", "-rg", dest="row_gap",
                        choices=_size_levels, default="default",
                        help="Gap between rows (small/narrow = half).")
    parser.add_argument("--page-margin", "-pm", dest="page_margin",
                        choices=_size_levels, default="default",
                        help="Page margin on all sides (small/narrow = half).")
    parser.add_argument("--dpi", type=float, default=None,
                        help="Thumbnail resolution, e.g. 72/150/300 "
                             "(default: current built-in cap).")
    parser.add_argument("--preview", action="store_true",
                        help="Render only page 1; total page count is estimated.")
    args = parser.parse_args(argv)

    folder = os.path.abspath(args.folder)
    if not os.path.isdir(folder):
        print(f"error: not a folder: {args.folder}", file=sys.stderr)
        return 2

    filename = args.filename
    if not filename.lower().endswith(".pdf"):
        filename += ".pdf"
    if args.preview:
        # e.g. compiled-photos_preview.pdf, then _preview_001, _preview_002...
        stem, ext = os.path.splitext(filename)
        filename = f"{stem}_preview{ext}"

    print(f"Scanning {folder} ...")
    sections = build_sections(folder)
    n = _count_photos(sections)
    if n == 0:
        print("No photos found; nothing to do.", file=sys.stderr)
        return 1

    out_path = _unique_path(folder, filename)
    print(f"Found {n} photo(s). Building PDF ...")
    try:
        build_pdf(sections, out_path, args.title,
                  page_size=args.size, orientation=args.orientation,
                  verbose=not args.quiet, jobs=args.jobs,
                  columns=args.column, col_gap=args.col_gap,
                  row_gap=args.row_gap, page_margin=args.page_margin,
                  dpi=args.dpi, preview=args.preview)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"Wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
