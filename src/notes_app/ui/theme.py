"""Bảng màu + áp dụng theme ttk — chủ sở hữu: TV-05 (nhiệm vụ APP-02)."""

from __future__ import annotations

from tkinter import ttk

THEMES: dict[str, dict[str, str]] = {
    "light": {"bg": "#FFFFFF", "fg": "#1F2328", "muted": "#6E7781", "accent": "#0969DA", "panel": "#F6F8FA"},
    "dark": {"bg": "#0D1117", "fg": "#E6EDF3", "muted": "#8B949E", "accent": "#58A6FF", "panel": "#161B22"},
}

NOTE_COLORS: tuple[str, ...] = ("#FFF8C5", "#DDF4FF", "#DAFBE1", "#FFEBE9", "#FBEFFF", "#FFFFFF")


def apply_theme(root, name: str = "light") -> None:
    """Áp dụng theme cho toàn bộ ttk widget. TODO(APP-02): hoàn thiện cho mọi widget + tk.Text."""
    palette = THEMES.get(name, THEMES["light"])
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", background=palette["bg"], foreground=palette["fg"])
    style.configure("Panel.TFrame", background=palette["panel"])
    root.configure(background=palette["bg"])
