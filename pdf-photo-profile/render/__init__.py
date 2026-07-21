"""PDF rendering package: builds the photo-grid contact sheet."""

from .builder import build_pdf
from .toc import should_show_toc

__all__ = ["build_pdf", "should_show_toc"]
