"""CLI entry point for the photo-profile PDF generator.

Usage:
    python pdf-photo-profile <path-to-folder> [--title TITLE] [--filename NAME.pdf]
"""

from __future__ import annotations

import argparse
import os
import sys

from render import (
    STYLE_FILENAME,
    build_pdf,
    build_theme,
    export_template,
    find_style_file,
    load_style_file,
)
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


_DESCRIPTION = """\
Compile a folder of photos into a grid PDF contact sheet: a square thumbnail
per photo, filename(s) and capture datetime underneath, headings and a table
of contents built from your subfolders, and clickable PDF bookmarks.

Example usage:
  pdf-photo-profile                          # uses the current directory
  pdf-photo-profile ./my-trip
  pdf-photo-profile ./my-trip -t "My Trip 2026" -f trip.pdf
  pdf-photo-profile ./my-trip -sz letter -o h -c 4 --dpi 150
  pdf-photo-profile ./my-trip --preview
"""

_EPILOG = "See README.md for the full parameter reference and layout rules."


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="pdf-photo-profile",
        description=_DESCRIPTION,
        epilog=_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("folder", nargs="?", default=".",
                        help="Path to the folder of photos to compile "
                             "(default: current directory).")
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
    parser.add_argument("--styles", "-stl", default=None,
                        help=f"Path to a style file (JSONC). If omitted, a "
                             f"{STYLE_FILENAME} in the photo folder is used "
                             f"automatically when present.")
    parser.add_argument("--export-styles-template", action="store_true",
                        help=f"Write a {STYLE_FILENAME} template (current "
                             f"defaults + size flags) into the folder and exit.")
    parser.add_argument("--force", "-y", action="store_true",
                        help="Overwrite the style template without prompting.")
    args = parser.parse_args(argv)

    folder = os.path.abspath(args.folder)
    if not os.path.isdir(folder):
        print(f"error: not a folder: {args.folder}", file=sys.stderr)
        return 2

    # Build the theme (defaults <- CLI size flags <- style file).
    try:
        theme, style_note = _resolve_theme(args, folder)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.export_styles_template:
        return _export_template(theme, folder, force=args.force)

    filename = args.filename
    if not filename.lower().endswith(".pdf"):
        filename += ".pdf"
    if args.preview:
        # e.g. compiled-photos_preview.pdf, then _preview_001, _preview_002...
        stem, ext = os.path.splitext(filename)
        filename = f"{stem}_preview{ext}"

    print(f"Scanning {folder} ...")
    if style_note and not args.quiet:
        print(style_note, file=sys.stderr)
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
                  columns=args.column, dpi=args.dpi, preview=args.preview,
                  theme=theme)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"Wrote {out_path}")
    return 0


def _resolve_theme(args, folder: str):
    """Build the theme from CLI size flags plus a style file (explicit path,
    else auto-pickup in the folder). Returns (theme, note-or-None)."""
    style_path = args.styles
    note = None
    if style_path:
        if not os.path.isfile(style_path):
            raise ValueError(f"style file not found: {style_path}")
        note = f"Using styles: {style_path}"
    else:
        found = find_style_file(folder)
        if found:
            style_path = found
            note = f"Using styles: {os.path.basename(found)} (from folder)"

    style = load_style_file(style_path) if style_path else None
    theme = build_theme(style,
                        page_margin=args.page_margin,
                        col_gap=args.col_gap,
                        row_gap=args.row_gap)
    return theme, note


def _export_template(theme, folder: str, force: bool) -> int:
    """Write a styles template into the folder (prompting before overwrite)."""
    dest = os.path.join(folder, STYLE_FILENAME)
    if os.path.exists(dest) and not force:
        if not sys.stdin.isatty():
            print(f"error: {dest} already exists (use --force to overwrite).",
                  file=sys.stderr)
            return 2
        reply = input(f"{dest} already exists. Replace it? [y/N] ").strip().lower()
        if reply not in ("y", "yes"):
            print("Aborted; existing style file kept.", file=sys.stderr)
            return 1
    with open(dest, "w", encoding="utf-8") as fh:
        fh.write(export_template(theme))
    print(f"Wrote style template: {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
