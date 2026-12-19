"""Zestawy kolorów (Widok → Wygląd). Wybór zapamiętuje QSettings – osobno na każdym komputerze."""
from __future__ import annotations

import sys

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

# bg: tło okna, base: pola i listy, text: tekst, muted: tekst pomocniczy, accent: przyciski główne i nagłówki działów
THEMES: dict[str, dict] = {
    "system": {"name": "Systemowy (jak macOS)", "accent": "#8a4b1f", "head": "#b06a35"},
    "szalwia": {"name": "Szałwia", "dark": False, "bg": "#eef2ea", "base": "#fbfcf9", "text": "#1d2a1f", "muted": "#66735f",
                "line": "#cdd6c6", "accent": "#4b7653", "head": "#4b7653"},
    "morski": {"name": "Morski", "dark": False, "bg": "#e8f0f5", "base": "#fafcfd", "text": "#132433", "muted": "#5b6d7b",
               "line": "#c6d5e0", "accent": "#1e6390", "head": "#1e6390"},
    "malina": {"name": "Malina", "dark": False, "bg": "#f7ecef", "base": "#fffafb", "text": "#2c1820", "muted": "#7d6069",
               "line": "#e5cbd3", "accent": "#a3304f", "head": "#a3304f"},
    "grafit": {"name": "Grafit (ciemny)", "dark": True, "bg": "#202327", "base": "#17191c", "text": "#e7e9ec", "muted": "#9aa1a9",
               "line": "#353a40", "accent": "#2f9c8f", "head": "#4cc2b2"},
}
DEFAULT = "system"
_native_style: str | None = None


def current(key: str) -> dict:
    return THEMES.get(key) or THEMES[DEFAULT]


def stylesheet(t: dict) -> str:
    a = QColor(t["accent"])
    hover, pressed = a.lighter(115).name(), a.darker(125).name()
    ok, warn = ("#7ccf86", "#ff8a80") if t.get("dark") else ("#2e7d32", "#b3261e")
    return f"""
QPushButton[primary="true"] {{ background: {a.name()}; color: white; border: 1px solid {a.name()}; border-radius: 6px; padding: 6px 14px; font-weight: 600; }}
QPushButton[primary="true"]:hover {{ background: {hover}; }}
QPushButton[primary="true"]:checked, QPushButton[primary="true"]:pressed {{ background: {pressed}; }}
QLabel[role="title"] {{ font-size: 20px; font-weight: 700; }}
QLabel[role="muted"] {{ color: palette(placeholder-text); }}
QLabel[role="ok"] {{ color: {ok}; }}
QLabel[role="warn"] {{ color: {warn}; }}
QListWidget#archive::item {{ padding: 5px 2px; }}
"""


def palette(t: dict) -> QPalette:
    p = QPalette()
    c = {k: QColor(v) for k, v in t.items() if isinstance(v, str) and v.startswith("#")}
    button = c["bg"].lighter(108) if t["dark"] else c["bg"].darker(104)
    alt = c["base"].lighter(112) if t["dark"] else c["base"].darker(103)
    for group in (QPalette.Active, QPalette.Inactive):
        p.setColor(group, QPalette.Window, c["bg"])
        p.setColor(group, QPalette.WindowText, c["text"])
        p.setColor(group, QPalette.Base, c["base"])
        p.setColor(group, QPalette.AlternateBase, alt)
        p.setColor(group, QPalette.Text, c["text"])
        p.setColor(group, QPalette.Button, button)
        p.setColor(group, QPalette.ButtonText, c["text"])
        p.setColor(group, QPalette.BrightText, QColor("#ffffff"))
        p.setColor(group, QPalette.Highlight, c["accent"])
        p.setColor(group, QPalette.HighlightedText, QColor("#ffffff"))
        p.setColor(group, QPalette.ToolTipBase, c["base"])
        p.setColor(group, QPalette.ToolTipText, c["text"])
        p.setColor(group, QPalette.PlaceholderText, c["muted"])
        p.setColor(group, QPalette.Link, c["head"])
        p.setColor(group, QPalette.Light, c["line"].lighter(120))
        p.setColor(group, QPalette.Midlight, c["line"])
        p.setColor(group, QPalette.Mid, c["line"].darker(115))
        p.setColor(group, QPalette.Dark, c["line"].darker(140))
        p.setColor(group, QPalette.Shadow, QColor(0, 0, 0, 120))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, role, c["muted"])
    p.setColor(QPalette.Disabled, QPalette.Window, c["bg"])
    p.setColor(QPalette.Disabled, QPalette.Base, c["bg"])
    p.setColor(QPalette.Disabled, QPalette.Button, button)
    return p


def apply(app: QApplication, key: str) -> dict:
    """Ustawia zestaw kolorów w całym programie. Systemowy = wygląd macOS (jasny/ciemny jak system)."""
    global _native_style
    if _native_style is None:  # zapamiętaj styl systemu przed pierwszą zmianą (później app.style() to nakładka arkusza stylów)
        _native_style = app.style().name() or ("macos" if sys.platform == "darwin" else "Fusion")
    t = current(key)
    if key == DEFAULT or key not in THEMES:
        app.setStyle(_native_style)
        app.setPalette(app.style().standardPalette())
    else:
        app.setStyle("Fusion")  # styl macOS nie pozwala zmienić kolorów; Fusion słucha palety
        app.setPalette(palette(t))
    app.setStyleSheet(stylesheet(t))
    return t
