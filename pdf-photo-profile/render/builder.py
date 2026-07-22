"""Top-level PDF assembly: thumbnail generation, two-pass build, preview."""

from __future__ import annotations

import math
import os
import shutil
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from typing import Optional

from reportlab.pdfgen import canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
)

from constants import BOTTOM_NUM_Y, DEFAULT_COLS, PARALLEL_MIN, THUMB_MAX_PX
from models import Section
from paper import resolve_page_size
from progress import ProgressBar, ProgressFn
from thumbnails import make_thumbnail
from .elements import PageMarker, stamp_page_number
from .layout import Layout, frame_rect, make_layout
from .story import ThumbInfo, build_story
from .theme import Theme, build_theme
from .toc import should_show_toc, toc_flowables

# One thumbnail job: (index, source_path, output_path).
ThumbJob = tuple[int, str, str]


def _thumb_worker(job: tuple[int, str, str, int]
                  ) -> tuple[int, Optional[str], Optional[tuple[int, int]]]:
    """Process-pool worker: generate one thumbnail, return its index + result.

    Runs in a separate process. Only *reads* the source image and *writes* a
    thumbnail to ``out_path`` (a temp file); the original is never modified.
    """
    idx, src, out_path, max_px = job
    size = make_thumbnail(src, out_path, max_px)
    return idx, (out_path if size else None), size


def _generate_thumbnails(jobs: list[ThumbJob], labels: list[str],
                         workers: int, max_px: int,
                         progress: Optional[ProgressFn]) -> list[ThumbInfo]:
    """Generate all thumbnails (parallel when worthwhile) and return results
    indexed to match ``jobs``. Progress is reported as each one completes."""
    n = len(jobs)
    results: list[ThumbInfo] = [(None, None)] * n

    def report(done: int, idx: int, src: str) -> None:
        if progress is not None:
            progress(done, labels[idx], os.path.basename(src))

    if workers > 1 and n >= PARALLEL_MIN:
        try:
            with ProcessPoolExecutor(max_workers=workers) as pool:
                futures = {
                    pool.submit(_thumb_worker, (idx, src, out, max_px)):
                        (idx, src)
                    for idx, src, out in jobs
                }
                done = 0
                for fut in as_completed(futures):
                    idx0, src0 = futures[fut]
                    try:
                        idx, out_path, size = fut.result()
                    except Exception:
                        idx, out_path, size = idx0, None, None
                    results[idx] = (out_path, size)
                    done += 1
                    report(done, idx0, src0)
            return results
        except Exception:
            # Pool couldn't run (restricted env, etc.) -> sequential fallback.
            pass

    done = 0
    for idx, src, out in jobs:
        size = make_thumbnail(src, out, max_px)
        results[idx] = (out if size else None, size)
        done += 1
        report(done, idx, src)
    return results


def _resolve_max_px(layout: Layout, dpi: Optional[float]) -> int:
    """Thumbnail long-edge pixel cap. Without a DPI, keep the current default;
    with a DPI, size pixels to the printed square (dpi x square-in-inches)."""
    if dpi is None or dpi <= 0:
        return THUMB_MAX_PX
    return max(int(round(dpi * layout.square / 72.0)), 16)


def _truncate_sections(sections: list[Section], n: int) -> list[Section]:
    """Return sections holding at most ``n`` photos total (order preserved),
    keeping section headings so page 1 matches the full document."""
    out: list[Section] = []
    taken = 0
    for sec in sections:
        if taken >= n:
            break
        grp = sec.groups[: max(n - taken, 0)]
        out.append(Section(title=sec.title, level=sec.level, groups=grp))
        taken += len(grp)
    return out


def _thumb_jobs_for(sections: list[Section], title: Optional[str],
                    tmp_dir: str) -> tuple[list[ThumbJob], list[str]]:
    """Flatten groups into (job, label) lists, preserving section order."""
    jobs: list[ThumbJob] = []
    labels: list[str] = []
    idx = 0
    for sec in sections:
        label = (title if sec.level == 0 else sec.title) or "(root)"
        for group in sec.groups:
            out = os.path.join(tmp_dir, f"thumb_{idx}.png")
            jobs.append((idx, group.thumb_source, out))
            labels.append(label)
            idx += 1
    return jobs, labels


def _make_progress(total: int, verbose: bool, prefix: str
                   ) -> tuple[Optional[ProgressFn], Optional[ProgressBar]]:
    if not verbose:
        return None, None
    bar = ProgressBar(total)
    print(prefix, file=sys.stderr)

    def progress(done: int, section: str, name: str) -> None:
        bar.update(done, f"{section}  |  {name}")

    return progress, bar


def build_pdf(sections: list[Section], out_path: str,
              title: Optional[str],
              page_size: str = "A4",
              orientation: str = "vertical",
              verbose: bool = True,
              jobs: Optional[int] = None,
              columns: int = DEFAULT_COLS,
              dpi: Optional[float] = None,
              preview: bool = False,
              theme: Optional[Theme] = None) -> None:
    """Render ``sections`` to a PDF at ``out_path``.

    ``theme`` carries all styling (built from defaults + CLI size flags + an
    optional style file); if None, built-in defaults are used. ``page_size``,
    ``orientation``, and ``columns`` control page structure; ``dpi`` sets
    thumbnail resolution; ``preview`` renders only page 1 (plus a ToC page when
    applicable) with an estimated total page count.
    """
    resolved = resolve_page_size(page_size, orientation)
    if theme is None:
        theme = build_theme(None)
    cols = columns if isinstance(columns, int) and columns > 0 else DEFAULT_COLS
    layout = make_layout(resolved, cols=cols, margins=theme.content_padding,
                         col_gap=theme.col_gap, row_gap=theme.row_gap)

    workers = (os.cpu_count() or 1) if (jobs is None or jobs <= 0) else jobs
    max_px = _resolve_max_px(layout, dpi)
    total_photos = sum(len(s.groups) for s in sections)

    tmp_dir = tempfile.mkdtemp(prefix="photo-thumbs-")
    try:
        if preview:
            _render_preview(theme, layout, sections, out_path, title, resolved,
                            total_photos, tmp_dir, workers, max_px, verbose)
        else:
            _render_full(theme, layout, sections, out_path, title, resolved,
                         total_photos, tmp_dir, workers, max_px, verbose)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def _render_full(theme: Theme, layout: Layout, sections: list[Section],
                 out_path: str, title: Optional[str],
                 resolved: tuple[float, float], total_photos: int,
                 tmp_dir: str, workers: int, max_px: int,
                 verbose: bool) -> None:
    jobs, labels = _thumb_jobs_for(sections, title, tmp_dir)

    parallel = workers > 1 and total_photos >= PARALLEL_MIN
    mode = f"{workers} workers" if parallel else "1 worker"
    progress, bar = _make_progress(
        total_photos, verbose,
        f"Generating {total_photos} thumbnail(s) [{mode}] ...")
    thumb_info = _generate_thumbnails(jobs, labels, workers, max_px, progress)
    if bar is not None:
        bar.finish()

    show_toc = should_show_toc(sections)
    outline_offset = 0 if title else -1
    photo_title = None if show_toc else title  # ToC page owns the title

    content_frame = Frame(*frame_rect(resolved, theme.content_padding),
                          id="content", leftPadding=0, rightPadding=0,
                          topPadding=0, bottomPadding=0)
    toc_frame = Frame(*frame_rect(resolved, theme.toc_padding),
                      id="toc", leftPadding=0, rightPadding=0,
                      topPadding=0, bottomPadding=0)

    def make_doc(path: str, first: str, on_page_end=None) -> BaseDocTemplate:
        # Page 1 uses whichever template is listed first.
        toc_tpl = PageTemplate(id="toc", frames=[toc_frame])
        kw = {"onPageEnd": on_page_end} if on_page_end else {}
        content_tpl = PageTemplate(id="content", frames=[content_frame], **kw)
        order = [toc_tpl, content_tpl] if first == "toc" \
            else [content_tpl, toc_tpl]
        doc = BaseDocTemplate(
            path, pagesize=resolved,
            leftMargin=theme.content_padding.left,
            rightMargin=theme.content_padding.right,
            topMargin=theme.content_padding.top,
            bottomMargin=theme.content_padding.bottom,
            title=title or "Compiled Photos",
        )
        doc.addPageTemplates(order)
        return doc

    # Two-pass build: pass 1 lays out the photo story alone (content template
    # for every page) to learn the total page count and heading page numbers.
    if verbose:
        print("Laying out pages (pass 1/2) ...", file=sys.stderr)
    registry: dict = {}
    story1, _ = build_story(theme, layout, sections, photo_title, thumb_info,
                            registry=registry, outline_offset=outline_offset)
    pass1_doc = make_doc(os.path.join(tmp_dir, "_pass1.pdf"), first="content")
    pass1_doc.build(story1)
    photo_pages = pass1_doc.page

    story2, _ = build_story(theme, layout, sections, photo_title, thumb_info,
                            outline=True, outline_offset=outline_offset)
    page_info: dict = {}
    if show_toc:
        # Page 1 = ToC (toc template/margins). Switch to 'content' *before* the
        # page break so the first photo page uses the content template; a
        # PageMarker then records where numbered photo pages start.
        first_tpl = "toc"
        story = (toc_flowables(theme, layout, sections, title, registry)
                 + [NextPageTemplate("content"), PageBreak(),
                    PageMarker(page_info)]
                 + story2)
    else:
        first_tpl = "content"
        page_info["first"] = 1
        story = story2

    page_tty = verbose and bool(getattr(sys.stderr, "isatty", lambda: False)())

    def on_page_end(cnv, dc) -> None:
        first = page_info.get("first")
        if first is not None:
            shown = dc.page - (first - 1)
            if shown >= 1:
                stamp_page_number(theme, layout, cnv, shown, photo_pages)
        if not verbose:
            return
        if page_tty:
            sys.stderr.write(
                f"\rLaying out pages (pass 2/2) ... page {dc.page}\033[K")
            sys.stderr.flush()
        elif dc.page == 1 or dc.page % 25 == 0:
            sys.stderr.write(
                f"Laying out pages (pass 2/2) ... page {dc.page}\n")
            sys.stderr.flush()

    if verbose:
        print("Laying out pages (pass 2/2) ...", file=sys.stderr)
    make_doc(out_path, first=first_tpl, on_page_end=on_page_end).build(story)
    if verbose and page_tty:
        sys.stderr.write("\n")
        sys.stderr.flush()


def _render_preview(theme: Theme, layout: Layout, sections: list[Section],
                    out_path: str, title: Optional[str],
                    resolved: tuple[float, float], total_photos: int,
                    tmp_dir: str, workers: int, max_px: int,
                    verbose: bool) -> None:
    """Render the ToC page (when applicable) plus photo page 1, and stamp an
    estimated total page count."""
    min_row_h = layout.square + layout.row_gap + 8.0   # + one short caption line
    rows_upper = max(int(layout.usable_h // max(min_row_h, 1.0)) + 2, 1)
    render_count = min(total_photos, layout.cols * rows_upper)
    subset = _truncate_sections(sections, render_count)

    jobs, labels = _thumb_jobs_for(subset, title, tmp_dir)
    progress, bar = _make_progress(
        len(jobs), verbose,
        f"[preview] generating {len(jobs)} thumbnail(s) for page 1 ...")
    thumb_info = _generate_thumbnails(jobs, labels, workers, max_px, progress)
    if bar is not None:
        bar.finish()

    show_toc = should_show_toc(sections)
    photo_title = None if show_toc else title  # ToC page owns the title
    story, counts = build_story(theme, layout, subset, photo_title, thumb_info,
                                keep_together=False)

    cnv = canvas.Canvas(out_path, pagesize=resolved)
    if title:
        cnv.setTitle(title)

    if show_toc:
        # Unnumbered ToC page first (its own margins). Entries unlinked and
        # page numbers show as 'x': the target pages aren't generated here.
        toc = toc_flowables(theme, layout, sections, title, {}, linked=False,
                            page_placeholder="x")
        Frame(*frame_rect(resolved, theme.toc_padding), id="toc",
              leftPadding=0, rightPadding=0, topPadding=0,
              bottomPadding=0).addFromList(toc, cnv)
        cnv.showPage()

    # Fill exactly one content frame -> exactly the first photo page.
    drawlist = list(story)
    Frame(*frame_rect(resolved, theme.content_padding), id="content",
          leftPadding=0, rightPadding=0, topPadding=0,
          bottomPadding=0).addFromList(drawlist, cnv)
    consumed = len(story) - len(drawlist)
    photos_on_page1 = sum(counts[:consumed]) or total_photos or 1
    est_pages = max(1, math.ceil(total_photos / photos_on_page1))

    # Footer estimate (target pages aren't generated in a preview).
    t = theme.pagination
    cnv.setFont(t.font, t.size)
    cnv.setFillColor(t.color)
    cnv.drawRightString(layout.page_w - theme.content_padding.right,
                        BOTTOM_NUM_Y, f"1 / {est_pages} (estimated)")
    cnv.showPage()
    cnv.save()

    if verbose:
        toc_note = " (+ ToC page)" if show_toc else ""
        print(f"[preview] page 1{toc_note} of ~{est_pages} (estimated) — "
              f"{photos_on_page1} photo(s) on page 1", file=sys.stderr)
