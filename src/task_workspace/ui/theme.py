"""Bảng màu + áp dụng theme ttk."""

from __future__ import annotations

from tkinter import ttk

THEMES: dict[str, dict[str, str]] = {
    "light": {"bg": "#FFFFFF", "fg": "#1F2328", "muted": "#6E7781", "accent": "#0969DA", "panel": "#F6F8FA"},
    "dark": {"bg": "#0D1117", "fg": "#E6EDF3", "muted": "#8B949E", "accent": "#58A6FF", "panel": "#161B22"},
}

# Màu nhãn (Select/Status) — khớp `color` trong `property_definitions.config`
OPTION_COLORS: dict[str, str] = {
    "default": "#E3E2E0", "gray": "#D3D1CB", "brown": "#EEE0DA", "orange": "#FADEC9", "yellow": "#FDECC8",
    "green": "#DBEDDB", "blue": "#D3E5EF", "purple": "#E8DEEE", "pink": "#F5E0E9", "red": "#FFE2DD",
}


def apply_theme(root, name: str = "light") -> None:
    palette = THEMES.get(name, THEMES["light"])
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", background=palette["bg"], foreground=palette["fg"])
    style.configure("Panel.TFrame", background=palette["panel"])
    style.configure("Muted.TLabel", foreground=palette["muted"])
    root.configure(background=palette["bg"])
