"""Test okna bez ekranu (QT_QPA_PLATFORM=offscreen): przepływ wklej → zapisz → znacznik → łączona lista."""
import json
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
from PySide6.QtCore import Qt  # noqa: E402

from przepisy_app import app as appmod  # noqa: E402

TEXT = "Gulasz (4 porcje)\nSkładniki:\n500 g wołowiny\n2 cebule\nsól, pieprz do smaku"


@pytest.fixture
def win(tmp_path, monkeypatch):
    qapp = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    monkeypatch.setattr(appmod.QInputDialog, "getText", staticmethod(lambda *a, **k: ("Gulasz", True)))
    monkeypatch.setattr(appmod.QMessageBox, "question", staticmethod(lambda *a, **k: appmod.QMessageBox.Yes))
    w = appmod.MainWindow(tmp_path / "przepisy.json")
    w.show()
    yield w, tmp_path / "przepisy.json"
    w.close()
    qapp.processEvents()


def data(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_flow(win, tmp_path):
    w, path = win
    assert data(path)["recipes"][0]["name"] == "Bigos"  # przepis startowy jak w wersji www
    w.show_paste()
    w.paste_edit.setPlainText(TEXT)
    w.parse_and_save()
    d = data(path)
    g = next(r for r in d["recipes"] if r["name"] == "Gulasz")
    assert d["activeId"] == g["id"] and len(g["items"]) >= 3
    assert w.pages.currentIndex() == 1

    # znacznik w archiwum: zostajemy w przepisie, lista się nie przebudowuje
    item = next(w.archive.item(i) for i in range(w.archive.count()) if w.archive.item(i).data(Qt.UserRole) == g["id"])
    item.setCheckState(Qt.Checked)
    assert g["id"] in data(path)["marked"] and w.pages.currentIndex() == 1
    w.mark_all()
    assert len(data(path)["marked"]) == 2

    w.open_combo()
    assert w.pages.currentIndex() == 2
    names = [w.combo_tree.topLevelItem(i).child(j).text(0) for i in range(w.combo_tree.topLevelItemCount())
             for j in range(w.combo_tree.topLevelItem(i).childCount())]
    assert any(n.startswith("Cebula") for n in names)

    # dopisanie, odhaczenie, cofnięcie
    w.extra_name.setText("Papier do pieczenia")
    w.add_extra()
    assert data(path)["combo"]["extras"][0]["name"] == "Papier do pieczenia"
    w.undo()
    assert data(path)["combo"]["extras"] == []
    assert "Łączona lista" in w.print_html() or "<h2>" in w.print_html()
    w.grab().save(str(tmp_path / "combo.png"))


def test_external_change_reloads(win):
    w, path = win
    d = data(path)
    d["recipes"][0]["name"] = "Bigos z innego Maca"
    path.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    w.reload_external()
    assert w.state["recipes"][0]["name"] == "Bigos z innego Maca"


def test_steps_and_themes(win):
    w, path = win
    from PySide6.QtWidgets import QApplication
    from przepisy_app import themes
    w.show_paste()
    w.paste_edit.setPlainText("Placki\nSkładniki:\n1 kg ziemniaków\n1 jajko\nZiemniaki zetrzyj na tarce.\nDodaj jajko i usmaż placki na złoto.")
    w.parse_and_save()
    html = w.rv_steps.toHtml()
    assert "Ziemniaki zetrzyj na tarce." in html and "usmaż placki" in html
    r = w.active()
    assert [i["name"] for i in r["items"]] == ["Ziemniaków", "Jajko"]
    for key in themes.THEMES:
        w.set_theme(key)
        QApplication.processEvents()
    assert QApplication.instance().palette().window().color().name() == themes.THEMES["grafit"]["bg"]
    w.set_theme("system")
    assert QApplication.instance().palette().window().color().name() != themes.THEMES["grafit"]["bg"]
