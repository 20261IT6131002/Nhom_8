"""Bảng màu + áp dụng theme ttk (Notion / Linear inspired Light & Dark)."""

from __future__ import annotations

from tkinter import ttk

THEMES: dict[str, dict[str, str]] = {
    "light": {
        "bg": "#FFFFFF",
        "fg": "#1F2328",
        "muted": "#656D76",
        "accent": "#2563EB",
        "accent_hover": "#1D4ED8",
        "accent_soft": "#EFF6FF",
        "panel": "#F7F8FA",
        "panel_hover": "#EAEEF2",
        "header_bg": "#F6F8FA",
        "border": "#D8DEE4",
        "row_alt": "#FAFBFC",
        "select_bg": "#DBEAFE",
        "select_fg": "#1E3A8A",
        "danger": "#DC2626",
        "danger_soft": "#FEF2F2",
        "success": "#16A34A",
        "warning": "#D97706",
        "input_bg": "#FFFFFF",
    },
    "dark": {
        "bg": "#0D1117",
        "fg": "#E6EDF3",
        "muted": "#8B949E",
        "accent": "#3B82F6",
        "accent_hover": "#60A5FA",
        "accent_soft": "#172554",
        "panel": "#161B22",
        "panel_hover": "#21262D",
        "header_bg": "#161B22",
        "border": "#30363D",
        "row_alt": "#12171E",
        "select_bg": "#1E3A5F",
        "select_fg": "#EFF6FF",
        "danger": "#F87171",
        "danger_soft": "#3B181C",
        "success": "#4ADE80",
        "warning": "#FBBF24",
        "input_bg": "#0D1117",
    },
}

OPTION_COLORS: dict[str, str] = {
    "default": "#E3E2E0", "gray": "#D3D1CB", "brown": "#EEE0DA", "orange": "#FADEC9", "yellow": "#FDECC8",
    "green": "#DBEDDB", "blue": "#D3E5EF", "purple": "#E8DEEE", "pink": "#F5E0E9", "red": "#FFE2DD",
}


def get_palette(name: str = "light") -> dict[str, str]:
    return THEMES.get(name, THEMES["light"])


def apply_theme(root, name: str = "light") -> dict[str, str]:
    palette = get_palette(name)
    style = ttk.Style(root)
    style.theme_use("clam")

    style.configure(".", background=palette["bg"], foreground=palette["fg"], font=("Segoe UI", 10))
    style.configure("TFrame", background=palette["bg"])
    style.configure("TLabel", background=palette["bg"], foreground=palette["fg"])
    style.configure("Muted.TLabel", background=palette["bg"], foreground=palette["muted"], font=("Segoe UI", 9))
    style.configure("Title.TLabel", background=palette["bg"], foreground=palette["fg"], font=("Segoe UI", 13, "bold"))

    style.configure("Panel.TFrame", background=palette["panel"])
    style.configure("Panel.TLabel", background=palette["panel"], foreground=palette["fg"])
    style.configure("PanelMuted.TLabel", background=palette["panel"], foreground=palette["muted"], font=("Segoe UI", 9))
    style.configure("PanelHeader.TLabel", background=palette["panel"], foreground=palette["muted"],
                    font=("Segoe UI", 8, "bold"))

    style.configure("StatusBar.TFrame", background=palette["panel"])
    style.configure("StatusBar.TLabel", background=palette["panel"], foreground=palette["muted"], font=("Segoe UI", 9))

    style.configure(
        "TButton",
        background=palette["panel"],
        foreground=palette["fg"],
        bordercolor=palette["border"],
        lightcolor=palette["panel"],
        darkcolor=palette["panel"],
        relief="flat",
        borderwidth=1,
        padding=(10, 5),
        font=("Segoe UI", 9),
    )
    style.map(
        "TButton",
        background=[("active", palette["panel_hover"]), ("pressed", palette["border"])],
        bordercolor=[("active", palette["muted"])],
    )

    style.configure(
        "Toolbar.TButton",
        background=palette["bg"],
        foreground=palette["muted"],
        bordercolor=palette["bg"],
        relief="flat",
        borderwidth=1,
        padding=(9, 4),
        font=("Segoe UI", 9),
    )
    style.map(
        "Toolbar.TButton",
        background=[("active", palette["panel"]), ("pressed", palette["panel_hover"])],
        foreground=[("active", palette["fg"])],
        bordercolor=[("active", palette["border"])],
    )

    style.configure(
        "ActiveFilter.TButton",
        background=palette["accent_soft"],
        foreground=palette["accent"],
        bordercolor=palette["accent"],
        relief="flat",
        borderwidth=1,
        padding=(9, 4),
        font=("Segoe UI", 9, "bold"),
    )
    style.map(
        "ActiveFilter.TButton",
        background=[("active", palette["select_bg"])],
    )

    style.configure(
        "Accent.TButton",
        background=palette["accent"],
        foreground="#FFFFFF",
        bordercolor=palette["accent"],
        lightcolor=palette["accent"],
        darkcolor=palette["accent"],
        relief="flat",
        borderwidth=1,
        padding=(12, 5),
        font=("Segoe UI", 9, "bold"),
    )
    style.map(
        "Accent.TButton",
        background=[("active", palette["accent_hover"]), ("pressed", palette["accent_hover"])],
        foreground=[("disabled", "#CBD5E1")],
    )

    style.configure(
        "Danger.TButton",
        background=palette["bg"],
        foreground=palette["danger"],
        bordercolor=palette["border"],
        relief="flat",
        borderwidth=1,
        padding=(10, 5),
        font=("Segoe UI", 9),
    )
    style.map(
        "Danger.TButton",
        background=[("active", palette["danger_soft"])],
        bordercolor=[("active", palette["danger"])],
    )

    style.configure(
        "Nav.TButton",
        background=palette["panel"],
        foreground=palette["fg"],
        bordercolor=palette["panel"],
        relief="flat",
        borderwidth=0,
        padding=(10, 6),
        anchor="w",
        font=("Segoe UI", 9),
    )
    style.map(
        "Nav.TButton",
        background=[("active", palette["panel_hover"]), ("pressed", palette["border"])],
    )

    style.configure(
        "TEntry",
        fieldbackground=palette["input_bg"],
        foreground=palette["fg"],
        bordercolor=palette["border"],
        insertcolor=palette["fg"],
        padding=(6, 4),
    )
    style.map("TEntry", bordercolor=[("focus", palette["accent"])])
    style.configure(
        "TCombobox",
        fieldbackground=palette["input_bg"],
        background=palette["panel"],
        foreground=palette["fg"],
        bordercolor=palette["border"],
        arrowcolor=palette["muted"],
        padding=(5, 3),
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", palette["input_bg"])],
        bordercolor=[("focus", palette["accent"])],
    )

    style.configure(
        "Treeview",
        background=palette["bg"],
        fieldbackground=palette["bg"],
        foreground=palette["fg"],
        bordercolor=palette["border"],
        borderwidth=0,
        rowheight=32,
        font=("Segoe UI", 10),
    )
    style.map(
        "Treeview",
        background=[("selected", palette["select_bg"])],
        foreground=[("selected", palette["select_fg"])],
    )
    style.configure(
        "Treeview.Heading",
        background=palette["header_bg"],
        foreground=palette["muted"],
        bordercolor=palette["border"],
        relief="flat",
        padding=(8, 6),
        font=("Segoe UI", 9, "bold"),
    )
    style.map(
        "Treeview.Heading",
        background=[("active", palette["panel_hover"])],
        foreground=[("active", palette["fg"])],
    )

    style.configure("TLabelframe", background=palette["bg"], bordercolor=palette["border"])
    style.configure("TLabelframe.Label", background=palette["bg"], foreground=palette["fg"],
                    font=("Segoe UI", 9, "bold"))
    style.configure("TNotebook", background=palette["bg"], bordercolor=palette["border"])
    style.configure("TNotebook.Tab", background=palette["panel"], foreground=palette["muted"],
                    padding=(12, 6), font=("Segoe UI", 9))
    style.map(
        "TNotebook.Tab",
        background=[("selected", palette["bg"])],
        foreground=[("selected", palette["accent"])],
    )
    style.configure("TSeparator", background=palette["border"])
    style.configure("TPanedwindow", background=palette["border"])
    style.configure("TScrollbar", background=palette["panel"], troughcolor=palette["bg"],
                    bordercolor=palette["bg"], arrowcolor=palette["muted"])
    style.map("TScrollbar", background=[("active", palette["border"])])

    root.configure(background=palette["bg"])
    return palette
