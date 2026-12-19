#!/usr/bin/env python3
"""Uruchom: python3 przepisy.py

To jest „starter”. W zbudowanej aplikacji (Przepisy.app) kod programu (folder przepisy_app) nie jest
wkompilowany, tylko leży obok jako zwykłe pliki – dzięki temu „Sprawdź aktualizacje” może podmienić go na
nowszy bez ponownego budowania. Nowy kod trafia do ~/Library/Application Support/Przepisy/kod/<wersja>;
jeśli nie da się go uruchomić, starter wraca do wersji wbudowanej w aplikację.
"""
import importlib
import os
import re
import sys
import traceback
from pathlib import Path

# Moduły, z których korzysta kod programu – zaimportowane tutaj, żeby PyInstaller spakował je do aplikacji
# (sam kod programu nie jest analizowany, bo ma być wymienny).
import datetime, html, itertools, json, math, shlex, shutil, subprocess, tempfile, threading, time, unicodedata, zipfile  # noqa: E401,F401
import PySide6.QtCore, PySide6.QtGui, PySide6.QtWidgets, PySide6.QtPrintSupport  # noqa: E401,F401

SHELL = 1  # wersja tego opakowania; kod programu deklaruje, której potrzebuje (__shell__)
FROZEN = getattr(sys, "frozen", False)


def update_root() -> Path:
    env = os.environ.get("PRZEPISY_UPDATE_DIR")
    return Path(env) if env else Path.home() / "Library" / "Application Support" / "Przepisy" / "kod"


def meta(code_dir: Path) -> tuple[tuple[int, ...], int]:
    """(wersja, potrzebne opakowanie) odczytane z __init__.py bez importowania."""
    t = (code_dir / "przepisy_app" / "__init__.py").read_text(encoding="utf-8")
    v = re.search(r'__version__\s*=\s*"([\d.]+)"', t)
    sh = re.search(r"__shell__\s*=\s*(\d+)", t)
    return tuple(int(x) for x in v[1].split(".")) if v else (0,), int(sh[1]) if sh else 1


def candidates() -> list[Path]:
    bundled = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    if not FROZEN:
        return [bundled]  # uruchomienie z kodu (python3 przepisy.py) – aktualizacja przez git pull
    out = []
    try:
        cur = (update_root() / "aktualna.txt").read_text(encoding="utf-8").strip()
        d = update_root() / cur
        if cur and meta(d)[0] > meta(bundled)[0] and meta(d)[1] <= SHELL:
            out.append(d)
    except (OSError, IndexError, ValueError):
        pass
    return out + [bundled]


def load():
    os.environ["PRZEPISY_SHELL"] = str(SHELL)
    if FROZEN:
        sys.dont_write_bytecode = True  # nie zapisuj .pyc w podpisanej paczce aplikacji
    dirs = candidates()
    for i, d in enumerate(dirs):
        sys.path.insert(0, str(d))
        try:
            mod = importlib.import_module("przepisy_app.app")
            os.environ["PRZEPISY_CODE_DIR"] = str(d)
            return mod
        except Exception:
            if i == len(dirs) - 1:
                raise
            traceback.print_exc()  # zepsuta aktualizacja – wracamy do wersji wbudowanej
            sys.path.remove(str(d))
            for name in [n for n in sys.modules if n == "przepisy_app" or n.startswith("przepisy_app.")]:
                del sys.modules[name]
            try:
                (update_root() / "aktualna.txt").unlink()
            except OSError:
                pass


if __name__ == "__main__":
    sys.exit(load().main())
