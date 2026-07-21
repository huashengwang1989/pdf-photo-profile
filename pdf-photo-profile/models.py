"""Data models for the photo-profile PDF generator."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class PhotoGroup:
    """A single logical photo that may be backed by several files.

    Examples: RAW + JPG pair, or a Live Photo (HEIF image + MOV movie).
    """

    basename: str                 # filename without extension
    image_files: list[str]        # image filenames (with ext), alpha sorted
    movie_files: list[str]        # movie filenames (with ext), alpha sorted
    thumb_source: str             # absolute path to the file used for the thumbnail
    datetime: Optional[str] = None  # formatted capture datetime, or None

    @property
    def filenames(self) -> list[str]:
        """Filenames to display: images first, then movies (spec order)."""
        return self.image_files + self.movie_files


@dataclass
class Section:
    """A contiguous run of photos under one heading.

    ``level`` 0 is the root (rendered with the optional PDF title as H1);
    level 1 is an immediate subfolder (H2), level 2 (H3), and so on.
    """

    title: Optional[str]          # heading text; None for an untitled root
    level: int
    groups: list[PhotoGroup] = field(default_factory=list)
