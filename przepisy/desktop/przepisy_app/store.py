"""Zapis danych w pliku JSON – domyślnie w iCloud Drive, żeby był na każdym Macu i w kopii zapasowej."""
from __future__ import annotations

import json
import os
from pathlib import Path

from .core import default_state, normalize

ICLOUD = Path.home() / "Library" / "Mobile Documents" / "com~apple~CloudDocs"


def data_path() -> Path:
    """PRZEPISY_DATA (np. w testach) → iCloud Drive/Przepisy → ~/Documents/Przepisy (gdy iCloud wyłączony)."""
    env = os.environ.get("PRZEPISY_DATA")
    if env:
        return Path(env).expanduser()
    base = ICLOUD if ICLOUD.is_dir() else Path.home() / "Documents"
    return base / "Przepisy" / "przepisy.json"


def in_icloud(path: Path) -> bool:
    try:
        path.resolve().relative_to(ICLOUD.resolve())
        return True
    except ValueError:
        return False


def load(path: Path) -> tuple[dict, str | None]:
    """Zwraca (dane, ostrzeżenie). Uszkodzony plik nie jest nadpisywany – zostaje kopia .uszkodzony."""
    if not path.exists():
        return default_state(), None
    try:
        s = normalize(json.loads(path.read_text(encoding="utf-8")))
        if s:
            return s, None
        problem = "Plik danych ma nieznany format."
    except (OSError, ValueError) as e:
        problem = f"Nie udało się odczytać pliku danych ({e})."
    backup = path.with_suffix(".uszkodzony.json")
    try:
        path.replace(backup)
    except OSError:
        pass
    return default_state(), problem + f" Zapisano jego kopię jako {backup.name} i zaczęto od nowa."


def dumps(state: dict) -> str:
    return json.dumps(state, ensure_ascii=False, indent=1)


def save(path: Path, state: dict) -> str:
    """Zapis atomowy (najpierw plik tymczasowy), żeby przerwany zapis nie zepsuł danych. Zwraca zapisany tekst."""
    text = dumps(state)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name("." + path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)
    return text
