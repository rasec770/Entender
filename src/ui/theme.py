"""Visual design tokens shared by the desktop UI.

Keeping the palette and typography here makes the interface consistent and
lets us refresh the look without hunting for hard-coded values in every view.
"""

from __future__ import annotations


C = {
    "app": "#0A0F14",
    "sidebar": "#0D131A",
    "surface": "#111922",
    "surface_alt": "#16202A",
    "card": "#18232E",
    "card_hover": "#1D2A36",
    "canvas": "#080C10",
    "border": "#263442",
    "border_strong": "#354759",
    "text": "#F4F7FA",
    "text_secondary": "#C4CDD6",
    "muted": "#8A98A6",
    "subtle": "#617080",
    "primary": "#14B8A6",
    "primary_hover": "#2DD4BF",
    "primary_soft": "#123B39",
    "success": "#22C55E",
    "success_soft": "#12311F",
    "warning": "#F3B33D",
    "warning_soft": "#382A12",
    "danger": "#F05D68",
    "danger_hover": "#FF7580",
    "danger_soft": "#371B21",
    "info": "#60A5FA",
    "info_soft": "#172D49",
    "purple": "#A78BFA",
    "purple_soft": "#292140",
}

FONT = "Segoe UI"
FONT_DISPLAY = "Segoe UI Semibold"
FONT_MONO = "Cascadia Mono"


def ui_font(size: int, weight: str = "normal") -> tuple[str, int, str]:
    """Return a CustomTkinter-compatible font tuple."""

    return (FONT, size, weight)


def mono_font(size: int, weight: str = "normal") -> tuple[str, int, str]:
    """Return the monospace font used for timers, costs and logs."""

    return (FONT_MONO, size, weight)
