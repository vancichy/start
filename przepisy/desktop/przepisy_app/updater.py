"""Aktualizacja programu z GitHuba (przycisk „Sprawdź aktualizacje”).

- Przepisy.app: pobiera paczkę repozytorium, rozpakowuje folder przepisy_app do
  ~/Library/Application Support/Przepisy/kod/<wersja> i ustawia go jako aktualny; starter (przepisy.py)
  uruchamia go przy następnym starcie. Dane (przepisy.json) nie są ruszane.
- Uruchomienie z kodu (python3 przepisy.py w klonie repozytorium): git pull.
Sieć przez systemowy curl – korzysta z certyfikatów macOS, bez dodatkowych bibliotek.
"""
from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from . import __shell__, __version__

REPO = "vancichy/start"
BRANCH = "main"
CODE_PATH = "przepisy/desktop/przepisy_app/"
META_URL = f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/{CODE_PATH}__init__.py"
ZIP_URL = f"https://codeload.github.com/{REPO}/zip/refs/heads/{BRANCH}"


class UpdateError(Exception):
    pass


def vtuple(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", v)) or (0,)


def parse_meta(text: str) -> dict:
    v = re.search(r'__version__\s*=\s*"([\d.]+)"', text)
    if not v:
        raise UpdateError("Na GitHubie nie ma poprawnej wersji programu.")
    sh = re.search(r"__shell__\s*=\s*(\d+)", text)
    ch = re.search(r'__changes__\s*=\s*"""\\?\n?(.*?)"""', text, re.S)
    return {"version": v[1], "shell": int(sh[1]) if sh else 1, "changes": ch[1].strip() if ch else ""}


def shell_version() -> int:
    """Wersja opakowania, w którym działa program (ustawia ją starter)."""
    return int(os.environ.get("PRZEPISY_SHELL", "1"))


def frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def repo_dir() -> Path | None:
    """Klon repozytorium, gdy program uruchomiono z kodu."""
    root = Path(__file__).resolve().parents[3]
    return root if (root / ".git").exists() else None


def update_root() -> Path:
    env = os.environ.get("PRZEPISY_UPDATE_DIR")
    return Path(env) if env else Path.home() / "Library" / "Application Support" / "Przepisy" / "kod"


def _curl(url: str, out: Path | None = None, timeout: int = 60) -> bytes:
    cmd = ["curl", "-fsSL", "--max-time", str(timeout), url] + (["-o", str(out)] if out else [])
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout + 5)
    except FileNotFoundError:  # bez curl (np. Windows) – biblioteka standardowa
        import urllib.request
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            data = resp.read()
        if out:
            out.write_bytes(data)
        return data
    except subprocess.TimeoutExpired as e:
        raise UpdateError("Serwer nie odpowiada – spróbuj później.") from e
    if r.returncode != 0:
        raise UpdateError("Nie udało się połączyć z GitHubem – sprawdź internet. (" + r.stderr.decode(errors="replace").strip()[:200] + ")")
    return r.stdout


def check() -> dict:
    """Najnowsza wersja z GitHuba: {version, shell, changes, newer, needs_rebuild}."""
    m = parse_meta(_curl(META_URL, timeout=20).decode("utf-8", errors="replace"))
    m["newer"] = vtuple(m["version"]) > vtuple(__version__)
    m["needs_rebuild"] = frozen() and m["shell"] > shell_version()
    return m


def install(m: dict) -> str:
    """Instaluje wersję m. Zwraca opis, co się stało."""
    if not frozen():
        repo = repo_dir()
        if not repo:
            raise UpdateError("Program nie jest uruchomiony z repozytorium ani z Przepisy.app – zaktualizuj go ręcznie.")
        r = subprocess.run(["git", "-C", str(repo), "pull", "--ff-only"], capture_output=True, text=True, timeout=120)
        if r.returncode != 0:
            raise UpdateError("git pull się nie udał:\n" + (r.stderr or r.stdout).strip()[:400])
        return "Pobrano zmiany (git pull)."

    root = update_root()
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        zpath = Path(tmp) / "repo.zip"
        _curl(ZIP_URL, zpath, timeout=120)
        stage = Path(tmp) / "kod" / "przepisy_app"
        stage.mkdir(parents=True)
        try:
            with zipfile.ZipFile(zpath) as z:
                for info in z.infolist():
                    # „start-main/przepisy/desktop/przepisy_app/core.py” → „core.py”
                    parts = info.filename.split("/", 1)
                    if len(parts) < 2 or not parts[1].startswith(CODE_PATH) or info.is_dir():
                        continue
                    rel = parts[1][len(CODE_PATH):]
                    if "/" in rel or not rel.endswith(".py"):
                        continue  # tylko pliki .py z tego folderu (bez __pycache__ itp.)
                    (stage / rel).write_bytes(z.read(info))
        except zipfile.BadZipFile as e:
            raise UpdateError("Pobrana paczka jest uszkodzona – spróbuj jeszcze raz.") from e
        # sprawdzenie: wszystkie pliki muszą się dać skompilować, a wersja zgadzać z zapowiedzianą
        for f in stage.glob("*.py"):
            try:
                compile(f.read_text(encoding="utf-8"), str(f), "exec")
            except SyntaxError as e:
                raise UpdateError(f"Nowa wersja ma błąd w pliku {f.name} – nie instaluję jej.") from e
        if not (stage / "app.py").exists() or parse_meta((stage / "__init__.py").read_text(encoding="utf-8"))["version"] != m["version"]:
            raise UpdateError("Pobrana wersja nie zgadza się z zapowiedzianą – spróbuj za chwilę.")
        dest = root / m["version"]
        if dest.exists():
            shutil.rmtree(dest)
        shutil.move(str(stage.parent), str(dest))
    cur = root / "aktualna.txt"
    tmpf = root / ".aktualna.tmp"
    tmpf.write_text(m["version"], encoding="utf-8")
    os.replace(tmpf, cur)
    # sprzątanie: zostaw nową i jedną poprzednią wersję
    olds = sorted((d for d in root.iterdir() if d.is_dir() and d.name != m["version"]), key=lambda d: vtuple(d.name))
    for d in olds[:-1]:
        shutil.rmtree(d, ignore_errors=True)
    return f"Zainstalowano wersję {m['version']}."


def restart() -> None:
    """Uruchamia program ponownie (wywołać tuż przed zamknięciem bieżącego okna)."""
    if frozen() and sys.platform == "darwin":
        app = Path(sys.executable).resolve().parents[2]  # …/Przepisy.app/Contents/MacOS/Przepisy
        subprocess.Popen(["/bin/sh", "-c", f"sleep 1; open {shlex.quote(str(app))}"], start_new_session=True)
    else:
        subprocess.Popen([sys.executable] + ([] if frozen() else [sys.argv[0]]), start_new_session=True)


def rebuild_commands() -> str:
    return "cd ~/Documents/start && git pull\ncd przepisy/desktop && bash build_mac.sh\nrm -rf /Applications/Przepisy.app && mv dist/Przepisy.app /Applications/"


__all__ = ["UpdateError", "check", "install", "restart", "rebuild_commands", "frozen", "__shell__"]
