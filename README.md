# Photo Profile PDF

Compile a folder of photos into a clean, paginated **grid PDF contact sheet** —
a grid of square thumbnails (5 columns by default, configurable), each labelled
with its filename(s) and (when available) the capture datetime from EXIF.

## Install

```bash
pip install -r requirements.txt
```

Only `reportlab` and `Pillow` are required. The rest are optional and the tool
degrades gracefully without them:

| Package       | Enables                                             |
| ------------- | --------------------------------------------------- |
| `pillow-heif` | HEIC/HEIF thumbnails (iPhone Live Photos)           |
| `rawpy`       | RAW thumbnails (ARW, CR2/3, NEF, DNG, ...)          |
| `exifread`    | EXIF datetime fallback, including many RAW formats  |

Without `pillow-heif`/`rawpy`, unreadable images render a small `[no preview]`
placeholder in their cell; without `exifread`, some datetimes may be omitted.

## Usage

```bash
python pdf-photo-profile [path-to-folder] [options]
```

`path-to-folder` is optional and defaults to the current directory, so you
can `cd` into a folder of photos and just run the script with no arguments.

Examples:

```bash
# From inside a folder of photos: writes compiled-photos.pdf right there
cd ./my-trip && python /path/to/pdf-photo-profile

# Or point at a folder explicitly
python pdf-photo-profile ./my-trip

# With a title, custom filename, US Letter, landscape
python pdf-photo-profile ./my-trip -t "My Trip 2026" -f trip.pdf -sz letter -o h
```

## Options

| Flag                  | Default              | Description                                                                 |
| --------------------- | -------------------- | --------------------------------------------------------------------------- |
| `folder` (positional) | —                    | Folder of photos to compile.                                                |
| `--title`, `-t`       | *(none)*             | Title shown as the H1 heading on page 1. Omitted if not given.              |
| `--filename`, `-f`    | `compiled-photos.pdf`| Output filename. Written into the same folder.                              |
| `--size`, `-sz`       | `A4`                 | Page size: `A4`, `letter`, `legal`, `A3`, `A5`, ... (any reportlab size).   |
| `--orientation`, `-o` | `vertical`           | `v`/`vertical` (portrait) or `h`/`horizontal` (landscape).                  |
| `--quiet`, `-q`       | *(off)*              | Suppress the progress bar and per-page layout logging.                      |
| `--jobs`, `-j`        | *(auto)*             | Parallel worker processes for thumbnails. Default: one per CPU core; `1` = sequential. |
| `--column`, `-c`, `-col` | `5`               | Number of grid columns. `0`, negative, or non-numeric all fall back to `5`. |
| `--col-gap-size`, `-cg` | `default`          | Gap between columns: `default`/`medium` (base) or `small`/`narrow` (half).  |
| `--row-gap-size`, `-rg` | `default`          | Gap between rows: `default`/`medium` (base) or `small`/`narrow` (half).     |
| `--page-margin`, `-pm`  | `default`          | Margin on all four sides: `default`/`medium` (base) or `small`/`narrow` (half). |
| `--dpi`                 | *(built-in cap)*   | Thumbnail resolution relative to the printed square, e.g. `72`, `150`, `300`. Higher = sharper but larger files. |
| `--preview`             | *(off)*            | Quick look: renders the ToC page (when applicable) plus photo page 1. Footer shows an estimated total; output filename gets a `_preview` suffix. |
| `--styles`, `-stl`      | *(auto)*           | Path to a style file (JSONC). If omitted, a `styles.jsonc` in the photo folder is picked up automatically. |
| `--export-styles-template` | *(off)*         | Write a `styles.jsonc` template (current defaults + size flags) into the folder and exit. Prompts before overwriting. |
| `--force`, `-y`         | *(off)*            | Overwrite the exported style template without prompting. |

While running, progress is reported on stderr: a bar for thumbnail
generation (with the current section and file), then a live page counter
during layout. Pass `--quiet` to silence it.

## Styling (style file)

Every visible element can be restyled from an optional **JSONC** file
(JSON + `//` and `/* */` comments). Point at one with `--styles path`, or drop
a `styles.jsonc` in the photo folder and it's used automatically. Sizes are in
**px** (1px = 1pt); colors are **`#RRGGBB`**. Any key or property you omit
falls back to the built-in default (or a CLI size flag).

Generate a fully-commented starting point that reflects the current defaults:

```bash
python pdf-photo-profile ./my-trip --export-styles-template
# edit ./my-trip/styles.jsonc, then just re-run — it's picked up automatically
```

Styleable elements (camelCase, React-Native-ish): `page` / `pageContent` /
`pageToc` (page margins via `padding`; the ToC page can differ from photo
pages), `h1`–`h4` (title + subheaders), `tocSection` / `tocLine` /
`tocLinePage`, `photoRow`, `photoCell`, `photoSquare`, `photoInfo`,
`filename`, `datetime`, and `pagination` (the footer). Supported properties,
where meaningful: `margin`/`padding` (4-side, or `...Horizontal`/`...Vertical`,
or unsuffixed aggregate), `fontSize`, `lineHeight`, `color`, and `fontFamily`.

Notes:

- `fontFamily` accepts the built-in PDF families (`Helvetica`/`Arial`,
  `Times`, `Courier`) or a path to a `.ttf`/`.otf`. A list gives basic
  fallback (`["MyFont", "Helvetica"]`) — the first that loads wins; there's no
  per-glyph mixing within one string.
- `margin` on a page is ignored (nothing lies outside a page edge) — use
  `padding` for the edge-to-content inset.
- Invalid colors/sizes/fonts are warned about and skipped, keeping the default.

## Performance

Thumbnail decoding and resizing is CPU-bound (Pillow / pillow-heif / rawpy —
no GPU) and is the slow part of a large run. It runs in parallel across all
CPU cores by default; for a folder of several thousand photos this is roughly
Nx faster than single-threaded on an N-core machine. Use `-j 1` to force
sequential (e.g. for debugging), or `-j N` to cap the worker count.

Originals are only ever read. Each worker decodes a source image and writes a
resized copy into a temporary directory, which is deleted when the PDF is
done; source files and their EXIF are never modified.

Thumbnails default to a 500 px long-edge cap. On the default A4 / 5-column
layout the printed square is ~32 mm, so that's roughly 400 DPI. `--dpi` sizes
thumbnails to a target resolution relative to the printed square instead
(e.g. `--dpi 150` gives smaller, lighter files; `--dpi 300` gives sharper,
heavier ones). Effective DPI otherwise varies with page size and column count
(fewer columns = larger squares = lower DPI at the same pixel cap).

When iterating on layout, `--preview` renders just page 1 and generates
thumbnails only for the photos on it, so it returns almost instantly even for
huge folders. The total page count in the footer is estimated from page 1, so
it can be off by a page or so when the folder has many subfolder headings.

If the output filename already exists, a suffix is appended: `_001`, then
`_002`, and so on (the existing file is never overwritten).

## How photos are laid out

- **Order:** files are sorted alphabetically by filename. Photos in the root
  folder come first, then subfolders in alphabetical order, recursively.
- **Headings:** each subfolder becomes a heading — an immediate subfolder is
  H2, one level deeper is H3, and so on. The optional `--title` is the H1.
- **Cells:** every photo occupies a square. The image is scaled to fit inside
  it, with the filename(s) below (~12px) and the EXIF capture datetime under
  that (~10px, grey). Photos with no datetime simply omit that line. When the
  squares get small (more than ~6 columns on A4 at default margin/gap, or an
  equivalent square from another page size), the caption fonts drop one level
  (filename ~10px, datetime ~8px) so labels stay proportionate.
- **Page breaks:** a page never splits a photo from its caption, and never
  leaves a heading stranded at the very bottom of a page. Each first-level
  (H2) subfolder starts on a fresh page — except the first one, which may sit
  under the title / root photos — with no blank pages introduced. Deeper
  headings (H3+) don't force a new page; they just avoid being orphaned at the
  bottom. Every heading gets a top margin scaled to its level (largest above
  H2, tapering for H3/H4) and a matching space below (~1 line height under the
  H1 title, ~0.8 under H2, tapering).
- **Footer:** every photo page shows `<page> / <total>` at the bottom-right.

### Bookmarks and table of contents

Every generated PDF carries a **bookmark outline** (the sidebar navigation
tree in PDF viewers) built from the title and folder headings.

When the folder structure warrants it, a **clickable ToC page** is added at
the front: the main title on top (or a "Table of Contents:" heading when no
title is given), followed by one entry per subfolder — indented by nesting
depth, linked to its section, with the photo-page number at the right. The
ToC page itself is unnumbered; photo pages count from 1.

The ToC appears only when it's useful: there must be at least one
photo-bearing subfolder, and it must not be a lone entry — either the root
has photos of its own, or there are two or more subfolders, or the sole
subfolder contains further subfolders inside. A folder with no subfolders,
or exactly one flat subfolder and nothing else, gets no ToC page.

In `--preview` mode the ToC page is included (so a ToC preview is 2 pages),
but entries are unlinked and page numbers show as `x`, since the target
pages aren't generated.

### Photos backed by multiple files

Files that share a basename in the same folder are treated as one photo:

- **RAW + JPG** (e.g. `img_001.ARW` + `img_001.jpg`) — both filenames are
  listed, alphabetically; the JPG is used for the thumbnail.
- **Live Photos** (e.g. `live_01.heic` + `live_01.mov`) — the still image is
  the thumbnail; movie filenames are always listed after image filenames.
- **Exported/derivative folders** — a subfolder whose name matches a photo's
  basename in the same parent (e.g. an `img_001/` folder next to `img_001.jpg`)
  is ignored; the original image is used as the thumbnail.

Non-photo files are ignored, except the movie half of a Live Photo.

## Project layout

```text
pdf-photo-profile/
├── __main__.py      # CLI entry point (argparse, filename handling)
├── constants.py     # extensions, thumbnail + layout base values, tunables
├── paper.py         # page-size / orientation resolution
├── models.py        # PhotoGroup / Section dataclasses
├── scanner.py       # folder scan, grouping, ordering, ignore rules
├── thumbnails.py    # thumbnail generation + EXIF datetime extraction
├── progress.py      # console progress bar
└── render/          # PDF assembly
    ├── theme.py     # JSONC style file: load, resolve, export template
    ├── layout.py    # per-build page geometry (Layout)
    ├── elements.py  # styles, photo cells, grid rows, heading/anchor flowables
    ├── toc.py       # ToC eligibility rule + ToC page
    ├── story.py     # sections -> flowable story
    └── builder.py   # thumbnails, two-pass build, preview, build_pdf()
```

Tunable knobs (fonts, extensions, base margins/gaps, caption-shrink
threshold) live in `constants.py`; page geometry is a plain `Layout` object
threaded through `render/` rather than global state.
