import zipfile

import pytest

from przepisy_app import updater


def test_parse_meta():
    m = updater.parse_meta('__version__ = "1.2"\n__shell__ = 2\n__changes__ = """\\\n• A\n• B"""\n')
    assert m == {"version": "1.2", "shell": 2, "changes": "• A\n• B"}
    assert updater.vtuple("1.10") > updater.vtuple("1.9")


def fake_zip(path, version, broken=False):
    with zipfile.ZipFile(path, "w") as z:
        base = "start-main/przepisy/desktop/przepisy_app/"
        z.writestr(base + "__init__.py", f'__version__ = "{version}"\n__shell__ = 1\n')
        z.writestr(base + "app.py", "def main(:\n" if broken else "def main():\n    return 0\n")
        z.writestr(base + "__pycache__/x.pyc", b"x")
        z.writestr("start-main/README.md", "x")


@pytest.fixture
def frozen_env(tmp_path, monkeypatch):
    monkeypatch.setenv("PRZEPISY_UPDATE_DIR", str(tmp_path / "kod"))
    monkeypatch.setattr(updater, "frozen", lambda: True)
    return tmp_path


def test_install_and_reject_broken(frozen_env, monkeypatch):
    def curl_ok(url, out=None, timeout=60):
        fake_zip(out, "9.9")
        return b""
    monkeypatch.setattr(updater, "_curl", curl_ok)
    updater.install({"version": "9.9"})
    root = frozen_env / "kod"
    assert (root / "aktualna.txt").read_text() == "9.9"
    assert sorted(p.name for p in (root / "9.9" / "przepisy_app").iterdir()) == ["__init__.py", "app.py"]

    def curl_broken(url, out=None, timeout=60):
        fake_zip(out, "10.0", broken=True)
        return b""
    monkeypatch.setattr(updater, "_curl", curl_broken)
    with pytest.raises(updater.UpdateError):
        updater.install({"version": "10.0"})
    assert (root / "aktualna.txt").read_text() == "9.9"  # zepsuta wersja nie została włączona
    assert not (root / "10.0").exists()
