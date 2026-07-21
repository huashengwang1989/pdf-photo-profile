"""Folder scanning: turn a directory tree into ordered sections of photos."""

from __future__ import annotations

import os
from typing import Optional

from constants import IMAGE_EXTS, MOVIE_EXTS, THUMB_PREF as _THUMB_PREF
from models import PhotoGroup, Section
from thumbnails import get_datetime


def _ext(name: str) -> str:
    return os.path.splitext(name)[1].lower().lstrip(".")


def _pick_thumb_source(folder: str, image_files: list[str]) -> str:
    """Choose the best image file in a group to render as the thumbnail."""
    def rank(name: str) -> int:
        e = _ext(name)
        return _THUMB_PREF.index(e) if e in _THUMB_PREF else len(_THUMB_PREF)

    best = min(image_files, key=lambda n: (rank(n), n.lower()))
    return os.path.join(folder, best)


def _group_files(folder: str, files: list[str]) -> list[PhotoGroup]:
    """Group files in a folder by basename into PhotoGroups (alpha sorted)."""
    buckets: dict[str, dict[str, list[str]]] = {}
    for f in files:
        e = _ext(f)
        base = os.path.splitext(f)[0]
        if e in IMAGE_EXTS:
            buckets.setdefault(base, {"img": [], "mov": []})["img"].append(f)
        elif e in MOVIE_EXTS:
            buckets.setdefault(base, {"img": [], "mov": []})["mov"].append(f)
        # everything else is ignored

    groups: list[PhotoGroup] = []
    for base in sorted(buckets.keys(), key=str.lower):
        bucket = buckets[base]
        images = sorted(bucket["img"], key=str.lower)
        movies = sorted(bucket["mov"], key=str.lower)
        if not images:
            # Movie-only entry with no still image -> nothing to render.
            continue
        thumb_source = _pick_thumb_source(folder, images)
        dt = get_datetime(thumb_source)
        if dt is None:
            # Try other images in the group for a datetime.
            for img in images:
                dt = get_datetime(os.path.join(folder, img))
                if dt:
                    break
        groups.append(
            PhotoGroup(
                basename=base,
                image_files=images,
                movie_files=movies,
                thumb_source=thumb_source,
                datetime=dt,
            )
        )
    return groups


def _recurse(path: str, level: int, title: Optional[str], is_root: bool
             ) -> tuple[list[Section], bool]:
    """Depth-first scan.

    Returns (ordered sections for this subtree, whether it contains any photos).
    Order is pre-order: this folder's photos first, then subfolders alpha.
    """
    try:
        entries = os.listdir(path)
    except OSError:
        return [], False

    files = [e for e in entries if os.path.isfile(os.path.join(path, e))]
    subdirs = sorted(
        [e for e in entries if os.path.isdir(os.path.join(path, e))],
        key=str.lower,
    )

    groups = _group_files(path, files)

    # Ignore subfolders whose name matches a photo's basename in this folder
    # (these are exported/derivative folders per the spec).
    basenames = {g.basename.lower() for g in groups}
    kept_subdirs = [d for d in subdirs if d.lower() not in basenames]

    child_sections: list[Section] = []
    child_has_photos = False
    for d in kept_subdirs:
        subsecs, has = _recurse(
            os.path.join(path, d), level + 1, d, is_root=False
        )
        if has:
            child_has_photos = True
            child_sections.extend(subsecs)

    has_photos = bool(groups) or child_has_photos

    out: list[Section] = []
    if is_root or has_photos:
        out.append(Section(title=(None if is_root else title),
                           level=level, groups=groups))
        out.extend(child_sections)
    return out, has_photos


def build_sections(root: str) -> list[Section]:
    """Scan ``root`` and return an ordered, flattened list of sections.

    The first section is always the root (level 0, title=None); the CLI layer
    substitutes the user-supplied PDF title for it.
    """
    root = os.path.abspath(root)
    sections, _ = _recurse(root, level=0, title=None, is_root=True)
    return sections
