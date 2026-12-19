"""Okno programu „Przepisy – łączona lista zakupów” (PySide6 / Qt)."""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime
from html import escape
from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QObject, QSettings, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QActionGroup, QDesktopServices, QFont, QGuiApplication, QKeySequence, QShortcut, QTextDocument, QBrush, QColor
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QFrame, QGridLayout,
    QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox,
    QPlainTextEdit, QProgressBar, QPushButton, QSizePolicy, QSpinBox, QSplitter, QStackedWidget, QTextBrowser, QToolButton, QTreeWidget,
    QTreeWidgetItem, QVBoxLayout, QWidget,
)

from . import __version__, store, themes, updater
from .core import (
    build_combo, combo_recipes, combo_text, factor_of, fmt_date, hide_line, merge_import, mk_item, new_id, norm_txt, normalize,
    now_iso, qty_text, recipe_text, recipe_word, rename_line, set_line_checked, sorted_lines, source_text,
)
from .icon import app_icon, icon_pixmap
from .parser import capitalize, fmt_num, format_q, parse_qty, parse_recipe, plural

ROLE = Qt.UserRole
HEAD_COLOR = ["#b06a35"]  # kolor nagłówków działów – zależy od zestawu kolorów


def steps_html(steps: list[str]) -> str:
    """Kroki jako lista numerowana; linia zakończona dwukropkiem („Sos:”) to śródtytuł."""
    out, items = [], []
    for t in steps:
        if t.endswith(":"):
            if items:
                out.append("<ol>" + "".join(items) + "</ol>")
                items = []
            out.append(f"<p><b>{escape(t)}</b></p>")
        else:
            items.append(f"<li style='margin-bottom:6px'>{escape(t)}</li>")
    if items:
        out.append("<ol>" + "".join(items) + "</ol>")
    return "".join(out)


def button(text: str, primary: bool = False, tip: str = "") -> QPushButton:
    b = QPushButton(text)
    if primary:
        b.setProperty("primary", True)
    if tip:
        b.setToolTip(tip)
    return b


def label(text: str = "", role: str = "", wrap: bool = True) -> QLabel:
    l = QLabel(text)
    if role:
        l.setProperty("role", role)
    l.setWordWrap(wrap)
    return l


def hbox(*widgets, stretch_first: bool = False) -> QHBoxLayout:
    h = QHBoxLayout()
    h.setContentsMargins(0, 0, 0, 0)
    for i, w in enumerate(widgets):
        if w is None:
            h.addStretch(1)
        elif isinstance(w, QHBoxLayout):
            h.addLayout(w)
        else:
            h.addWidget(w, 1 if (stretch_first and i == 0) else 0)
    return h


class ItemDialog(QDialog):
    """Okno edycji pozycji: nazwa + ilość."""

    def __init__(self, parent, title: str, name: str, qty: str, name_hint: str = "", qty_hint: str = ""):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.name, self.qty = QLineEdit(name), QLineEdit(qty)
        form = QFormLayout(self)
        form.addRow("Nazwa", self.name)
        if name_hint:
            form.addRow("", label(name_hint, "muted"))
        form.addRow("Ilość", self.qty)
        if qty_hint:
            form.addRow("", label(qty_hint, "muted"))
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Save).setText("Zapisz")
        bb.button(QDialogButtonBox.Cancel).setText("Anuluj")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        form.addRow(bb)
        self.resize(460, self.sizeHint().height())
        self.name.selectAll()


class TextDialog(QDialog):
    """Okno z dużym polem tekstowym (eksport / import kopii danych)."""

    def __init__(self, parent, title: str, intro: str, text: str = "", read_only: bool = False):
        super().__init__(parent)
        self.setWindowTitle(title)
        v = QVBoxLayout(self)
        v.addWidget(label(intro))
        self.edit = QPlainTextEdit(text)
        self.edit.setReadOnly(read_only)
        self.edit.setFont(QFont("Menlo", 11))
        v.addWidget(self.edit, 1)
        self.buttons = QHBoxLayout()
        v.addLayout(self.buttons)
        self.resize(640, 460)


class UpdateChecker(QObject):
    """Sprawdza GitHuba w tle, żeby okno nie zamarzało."""
    done = Signal(object)

    def start(self):
        import threading

        def run():
            try:
                self.done.emit(updater.check())
            except Exception as e:  # brak internetu itp.
                self.done.emit(e)
        threading.Thread(target=run, daemon=True).start()


class MainWindow(QMainWindow):
    def __init__(self, path: Path):
        super().__init__()
        self.path = path
        self.state, warning = store.load(path)
        self.last_saved: str | None = None
        self.undo_stack: list[str] = []
        self.paste_open = False
        self._toggled_marker = False
        self._building = False

        self.setWindowTitle("Przepisy – łączona lista zakupów")
        self.resize(1100, 780)
        self._build_ui()
        self._build_menu()

        self.watcher = QFileSystemWatcher(self)
        self.watcher.fileChanged.connect(lambda _: QTimer.singleShot(400, self.reload_external))
        self.save_now()
        self.refresh_all()
        if warning:
            QMessageBox.warning(self, "Plik danych", warning)

    # ------------------------------------------------------------ budowa okna
    def _build_ui(self):
        split = QSplitter()
        self.setCentralWidget(split)

        # lewa kolumna: nowy przepis, łączona lista, archiwum ze znacznikami
        left = QWidget()
        lv = QVBoxLayout(left)
        self.btn_new = button("+ Nowy przepis", True)
        self.btn_new.clicked.connect(self.show_paste)
        self.btn_combo = button("Łączona lista zakupów")
        self.btn_combo.clicked.connect(self.open_combo)
        lv.addWidget(self.btn_new)
        lv.addWidget(self.btn_combo)
        lv.addSpacing(8)
        lv.addWidget(label("<b>Zapisane przepisy</b>"))
        self.search = QLineEdit()
        self.search.setPlaceholderText("Szukaj przepisu")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.refresh_archive)
        lv.addWidget(self.search)
        self.archive = QListWidget()
        self.archive.setObjectName("archive")
        self.archive.setWordWrap(True)
        self.archive.itemChanged.connect(self.on_marker_changed)
        self.archive.itemClicked.connect(self.on_archive_clicked)
        self.archive.setContextMenuPolicy(Qt.CustomContextMenu)
        self.archive.customContextMenuRequested.connect(self.archive_menu)
        QShortcut(QKeySequence.Delete, self.archive, self.delete_selected_recipe, context=Qt.WidgetShortcut)
        QShortcut(QKeySequence(Qt.Key_Backspace), self.archive, self.delete_selected_recipe, context=Qt.WidgetShortcut)
        lv.addWidget(self.archive, 1)
        self.btn_mark_all = button("Zaznacz wszystkie")
        self.btn_mark_all.clicked.connect(self.mark_all)
        lv.addWidget(self.btn_mark_all)
        lv.addWidget(label("Pole wyboru przy przepisie = przepis trafia na łączoną listę zakupów.", "muted"))
        self.btn_update = button("Sprawdź aktualizacje", tip=f"Wersja programu: {__version__}")
        self.btn_update.clicked.connect(self.check_updates)
        lv.addWidget(self.btn_update)
        left.setMinimumWidth(260)
        split.addWidget(left)

        self.pages = QStackedWidget()
        self.pages.addWidget(self._page_paste())
        self.pages.addWidget(self._page_recipe())
        self.pages.addWidget(self._page_combo())
        split.addWidget(self.pages)
        split.setStretchFactor(1, 1)
        split.setSizes([300, 800])

        sb = self.statusBar()
        self.progress = QProgressBar()
        self.progress.setMaximumWidth(180)
        self.progress.setTextVisible(False)
        self.counter = QLabel()
        self.save_label = QLabel()
        sb.addWidget(self.progress)
        sb.addWidget(self.counter)
        sb.addPermanentWidget(self.save_label)

    def _page_paste(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(label("Wklej przepis", "title"))
        self.paste_edit = QPlainTextEdit()
        self.paste_edit.setPlaceholderText("Wklej cały przepis albo samą listę składników, np.\nGulasz (4 porcje)\nSkładniki:\n500 g mięsa\n2 cebule\nsól, pieprz do smaku")
        v.addWidget(self.paste_edit, 1)
        self.btn_parse = button("Rozpoznaj składniki i zapisz…", True)
        self.btn_parse.clicked.connect(self.parse_and_save)
        self.btn_paste_cancel = button("Anuluj")
        self.btn_paste_cancel.clicked.connect(self.cancel_paste)
        v.addLayout(hbox(self.btn_parse, self.btn_paste_cancel, stretch_first=True))
        self.paste_msg = label("", "muted")
        v.addWidget(self.paste_msg)
        return w

    def _page_recipe(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        self.rv_title = label("", "title")
        self.btn_rename = QToolButton()
        self.btn_rename.setText("Zmień nazwę")
        self.btn_rename.clicked.connect(self.rename_recipe)
        # nagłówek: po lewej opis i przyciski, po prawej „Zmień nazwę”, a pod nim ikona programu na środku wolnego miejsca
        head = QGridLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setColumnStretch(1, 1)
        head.addWidget(self.rv_title, 0, 0)
        head.addWidget(self.btn_rename, 0, 1, Qt.AlignRight | Qt.AlignTop)
        self.rv_meta = label("", "muted", wrap=False)
        head.addWidget(self.rv_meta, 1, 0)
        head.addWidget(label("✓ Zapisany w archiwum – każda zmiana (ilości, odhaczenia, nazwy) zapisuje się sama.", "ok", wrap=False), 2, 0)
        self.rv_icon = QLabel()
        self.rv_icon.setAlignment(Qt.AlignCenter)
        self.rv_icon.setMinimumSize(96, 96)
        dpr = max(2.0, QGuiApplication.primaryScreen().devicePixelRatio() if QGuiApplication.primaryScreen() else 2.0)
        pm = icon_pixmap(int(96 * dpr))
        pm.setDevicePixelRatio(dpr)
        self.rv_icon.setPixmap(pm)
        v.addLayout(head)

        self.sp_servings, self.sp_people = QSpinBox(), QSpinBox()
        for sp in (self.sp_servings, self.sp_people):
            sp.setRange(1, 500)
        self.sp_servings.valueChanged.connect(self.on_servings)
        self.sp_people.valueChanged.connect(self.on_people)
        grid = QHBoxLayout()
        grid.addWidget(QLabel("Przepis jest na (osób)"))
        grid.addWidget(self.sp_servings)
        grid.addSpacing(16)
        grid.addWidget(QLabel("Przelicz na (osób)"))
        grid.addWidget(self.sp_people)
        grid.addStretch(1)
        head.addLayout(grid, 3, 0)
        self.rv_warn = label("Przepis nie podaje liczby porcji — wpisz, na ile osób jest, żeby ilości przeliczyły się poprawnie.", "warn")

        self.btn_mark = button("+ Do łączonej listy", True)
        self.btn_mark.setCheckable(True)
        self.btn_mark.clicked.connect(self.toggle_mark_active)
        b_copy, b_clear, b_print = button("Kopiuj listę"), button("Wyczyść zaznaczenia"), button("Drukuj…")
        b_copy.clicked.connect(self.copy_list)
        b_clear.clicked.connect(self.clear_recipe_checks)
        b_print.clicked.connect(self.print_list)
        head.addLayout(hbox(self.btn_mark, b_copy, b_clear, b_print, None), 4, 0)
        head.addWidget(self.rv_icon, 1, 1, 4, 1, Qt.AlignCenter)  # ikona obejmuje wiersze od opisu do przycisków
        v.addWidget(self.rv_warn)

        self.items_tree = QTreeWidget()
        self.items_tree.setHeaderLabels(["Składnik", "Ilość"])
        self.items_tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.items_tree.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.items_tree.setRootIsDecorated(False)
        self.items_tree.itemChanged.connect(self.on_item_checked)
        self.items_tree.itemDoubleClicked.connect(lambda *_: self.edit_item())
        self._tree_shortcuts(self.items_tree, self.edit_item, self.delete_item)
        v.addWidget(self.items_tree, 1)
        b_edit, b_del = button("Edytuj"), button("Usuń")
        b_edit.clicked.connect(self.edit_item)
        b_del.clicked.connect(self.delete_item)
        v.addLayout(hbox(b_edit, b_del, None))

        self.custom_name, self.custom_qty = QLineEdit(), QLineEdit()
        self.custom_name.setPlaceholderText("Własna pozycja, np. ogórki kiszone")
        self.custom_qty.setPlaceholderText("Ilość, np. 1 kg")
        self.custom_qty.setMaximumWidth(160)
        b_add = button("Dodaj", True)
        for x in (self.custom_name, self.custom_qty):
            x.returnPressed.connect(self.add_custom_item)
        b_add.clicked.connect(self.add_custom_item)
        v.addLayout(hbox(self.custom_name, self.custom_qty, b_add, stretch_first=True))

        v.addWidget(label("<b>Sposób przygotowania</b>"))
        self.rv_steps = QTextBrowser()
        self.rv_steps.setOpenLinks(False)
        self.rv_steps.setMinimumHeight(120)
        v.addWidget(self.rv_steps, 1)
        self.btn_text = QToolButton()
        self.btn_text.setText("Pokaż cały wklejony tekst")
        self.btn_text.setCheckable(True)
        self.rv_text = QPlainTextEdit()
        self.rv_text.setReadOnly(True)
        self.rv_text.setVisible(False)
        self.rv_text.setMaximumHeight(220)
        self.btn_text.toggled.connect(lambda on: (self.rv_text.setVisible(on), self.btn_text.setText("Ukryj wklejony tekst" if on else "Pokaż cały wklejony tekst")))
        v.addWidget(self.btn_text, 0, Qt.AlignLeft)
        v.addWidget(self.rv_text)
        return w

    def _page_combo(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(label("Łączona lista zakupów", "title"))
        self.cv_meta = label("", "muted")
        v.addWidget(self.cv_meta)
        self.cv_recipes = QFrame()
        self.cv_grid = QGridLayout(self.cv_recipes)
        self.cv_grid.setContentsMargins(0, 0, 0, 0)
        v.addWidget(self.cv_recipes)

        self.cb_group, self.cb_done_last = QCheckBox("Działy sklepu"), QCheckBox("Kupione na dół")
        self.cb_group.toggled.connect(lambda on: self._combo_option("group", on))
        self.cb_done_last.toggled.connect(lambda on: self._combo_option("doneLast", on))
        b_copy, b_clear, b_print, b_reset = button("Kopiuj listę", True), button("Wyczyść zaznaczenia"), button("Drukuj…"), button("Zacznij nową listę…")
        b_copy.clicked.connect(self.copy_list)
        b_clear.clicked.connect(self.clear_combo_checks)
        b_print.clicked.connect(self.print_list)
        b_reset.clicked.connect(self.reset_combo)
        v.addLayout(hbox(b_copy, b_clear, b_print, b_reset, None))
        v.addLayout(hbox(self.cb_group, self.cb_done_last, None))

        self.combo_tree = QTreeWidget()
        self.combo_tree.setHeaderLabels(["Produkt", "Ilość", "Skąd"])
        hdr = self.combo_tree.header()
        hdr.setSectionResizeMode(0, QHeaderView.Interactive)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.Stretch)
        self.combo_tree.setColumnWidth(0, 230)
        self.combo_tree.itemChanged.connect(self.on_line_checked)
        self.combo_tree.itemDoubleClicked.connect(lambda it, _c: self.edit_line() if it.data(0, ROLE) else None)
        self._tree_shortcuts(self.combo_tree, self.edit_line, self.hide_selected_line)
        v.addWidget(self.combo_tree, 1)
        b_edit, b_hide = button("Edytuj…", tip="Zmień nazwę lub ilość. Wpisz nazwę innej pozycji, aby je połączyć."), button("Usuń z listy")
        b_edit.clicked.connect(self.edit_line)
        b_hide.clicked.connect(self.hide_selected_line)
        v.addLayout(hbox(b_edit, b_hide, None))

        self.hidden_box = QWidget()
        hv = QVBoxLayout(self.hidden_box)
        hv.setContentsMargins(0, 0, 0, 0)
        self.hidden_label = label("", "muted")
        self.hidden_list = QListWidget()
        self.hidden_list.setMaximumHeight(90)
        b_restore = button("Przywróć zaznaczoną")
        b_restore.clicked.connect(self.restore_line)
        hv.addWidget(self.hidden_label)
        hv.addLayout(hbox(self.hidden_list, b_restore, stretch_first=True))
        v.addWidget(self.hidden_box)

        self.extra_name, self.extra_qty = QLineEdit(), QLineEdit()
        self.extra_name.setPlaceholderText("Dopisz do listy, np. papier do pieczenia")
        self.extra_qty.setPlaceholderText("Ilość, np. 2 szt.")
        self.extra_qty.setMaximumWidth(160)
        b_add = button("Dodaj", True)
        for x in (self.extra_name, self.extra_qty):
            x.returnPressed.connect(self.add_extra)
        b_add.clicked.connect(self.add_extra)
        v.addLayout(hbox(self.extra_name, self.extra_qty, b_add, stretch_first=True))
        return w

    def _tree_shortcuts(self, tree: QTreeWidget, edit, delete):
        tree.setSelectionMode(QAbstractItemView.SingleSelection)
        for key, fn in ((QKeySequence.Delete, delete), (QKeySequence(Qt.Key_Backspace), delete), (QKeySequence(Qt.Key_Return), edit)):
            QShortcut(key, tree, fn, context=Qt.WidgetShortcut)

    def _build_menu(self):
        mb = self.menuBar()

        def act(menu, text, fn, shortcut=None):
            a = QAction(text, self)
            if shortcut:
                a.setShortcut(QKeySequence(shortcut))
            a.triggered.connect(fn)
            menu.addAction(a)
            return a

        m = mb.addMenu("Plik")
        act(m, "Wklej nowy przepis", self.show_paste, "Ctrl+N")
        m.addSeparator()
        act(m, "Kopiuj listę zakupów", self.copy_list, "Ctrl+Shift+C")
        act(m, "Drukuj listę zakupów…", self.print_list, QKeySequence.Print)
        m.addSeparator()
        act(m, "Eksportuj dane (do claude.ai)…", self.export_data)
        act(m, "Importuj dane (z claude.ai)…", self.import_data)
        act(m, "Pokaż plik danych w Finderze", self.reveal_data)
        m = mb.addMenu("Edycja")
        self.act_undo = act(m, "Cofnij", self.undo, QKeySequence.Undo)
        m = mb.addMenu("Widok")
        act(m, "Łączona lista zakupów", self.open_combo, "Ctrl+L")
        act(m, "Szukaj przepisu", lambda: (self.search.setFocus(), self.search.selectAll()), QKeySequence.Find)
        m.addSeparator()
        look = m.addMenu("Wygląd")
        self.theme_group = QActionGroup(self)
        current = QSettings().value("theme", themes.DEFAULT)
        for key, t in themes.THEMES.items():
            a = QAction(t["name"], self, checkable=True)
            a.setChecked(key == current)
            a.triggered.connect(lambda _=False, k=key: self.set_theme(k))
            self.theme_group.addAction(a)
            look.addAction(a)
        m = mb.addMenu("Pomoc")
        act(m, "Sprawdź aktualizacje…", self.check_updates)
        act(m, "O programie Przepisy", lambda: QMessageBox.about(self, "Przepisy", f"<b>Przepisy – łączona lista zakupów</b><br>Wersja {__version__}<br><br>Dane: {escape(str(self.path))}"))

    # ------------------------------------------------------------ dane: zapis, cofanie, zmiany z zewnątrz
    def active(self) -> dict | None:
        return next((r for r in self.state["recipes"] if r["id"] == self.state.get("activeId")), None)

    def recipe(self, rid: str) -> dict | None:
        return next((r for r in self.state["recipes"] if r["id"] == rid), None)

    def push_undo(self):
        self.undo_stack.append(json.dumps(self.state))
        del self.undo_stack[:-50]
        self.act_undo.setEnabled(True)

    def undo(self):
        if not self.undo_stack:
            return
        s = normalize(json.loads(self.undo_stack.pop()))
        s["activeId"] = self.state["activeId"] if any(r["id"] == self.state["activeId"] for r in s["recipes"]) else s["activeId"]
        s["comboOpen"] = self.state["comboOpen"]
        self.state = s
        self.act_undo.setEnabled(bool(self.undo_stack))
        self.changed()
        self.statusBar().showMessage("Cofnięto ostatnią zmianę", 3000)

    def save_now(self):
        try:
            self.last_saved = store.save(self.path, self.state)
            where = "iCloud Drive" if store.in_icloud(self.path) else str(self.path.parent)
            self.save_label.setText(f"✓ Zapisano {datetime.now():%H:%M} · {where}")
            self.save_label.setToolTip(str(self.path))
        except OSError as e:
            self.save_label.setText("⚠ Nie zapisano – " + str(e))
        if str(self.path) not in self.watcher.files() and self.path.exists():
            self.watcher.addPath(str(self.path))

    def changed(self, full: bool = True):
        self.save_now()
        if full:
            self.refresh_all()

    def reload_external(self):
        """Plik zmieniony poza programem (np. przez iCloud z innego Maca) – wczytaj go."""
        if self.path.exists() and str(self.path) not in self.watcher.files():
            self.watcher.addPath(str(self.path))
        try:
            text = self.path.read_text(encoding="utf-8")
        except OSError:
            return
        if text == self.last_saved:
            return
        s = normalize(json.loads(text)) if text.strip() else None
        if not s:
            return
        s["activeId"] = self.state["activeId"] if any(r["id"] == self.state["activeId"] for r in s["recipes"]) else None
        s["comboOpen"] = self.state["comboOpen"]
        self.state, self.last_saved = s, text
        self.refresh_all()
        self.statusBar().showMessage("Wczytano zmiany zapisane na innym urządzeniu", 4000)

    # ------------------------------------------------------------ odświeżanie widoków
    def refresh_all(self):
        self._building = True
        try:
            if self.state["comboOpen"]:
                self.pages.setCurrentIndex(2)
                self.refresh_combo()
            elif self.active() and not self.paste_open:
                self.pages.setCurrentIndex(1)
                self.refresh_recipe()
            else:
                self.pages.setCurrentIndex(0)
                self.btn_paste_cancel.setVisible(bool(self.active()))
            self.refresh_archive()
            self.refresh_marks()
            self.update_progress()
        finally:
            self._building = False

    def refresh_marks(self):
        n = len(combo_recipes(self.state))
        self.btn_combo.setText(f"Łączona lista zakupów ({n})" if n else "Łączona lista zakupów")
        self.btn_combo.setProperty("primary", self.state["comboOpen"])
        self.btn_combo.style().polish(self.btn_combo)
        all_marked = bool(self.state["recipes"]) and all(r["id"] in self.state["marked"] for r in self.state["recipes"])
        self.btn_mark_all.setText("Odznacz wszystkie" if all_marked else "Zaznacz wszystkie")
        r = self.active()
        if r:
            on = r["id"] in self.state["marked"]
            self.btn_mark.setChecked(on)
            self.btn_mark.setText("✓ Na łączonej liście" if on else "+ Do łączonej listy")

    def refresh_archive(self):
        self.archive.blockSignals(True)
        self.archive.clear()
        q = norm_txt(self.search.text().strip())
        for r in sorted(self.state["recipes"], key=lambda r: r.get("created") or "", reverse=True):
            if q and q not in norm_txt(r["name"]):
                continue
            done = sum(1 for i in r["items"] if i["checked"])
            it = QListWidgetItem(f"{r['name']}\n{fmt_date(r.get('created'))} · {done} / {len(r['items'])} odhaczone · na {r['people']} os.")
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if r["id"] in self.state["marked"] else Qt.Unchecked)
            it.setData(ROLE, r["id"])
            it.setToolTip("Pole wyboru: na łączoną listę zakupów. Kliknij nazwę, aby otworzyć.")
            self.archive.addItem(it)
            if r["id"] == self.state.get("activeId") and not self.state["comboOpen"] and not self.paste_open:
                it.setSelected(True)
                self.archive.setCurrentItem(it)
        self.archive.blockSignals(False)

    def refresh_recipe(self):
        r = self.active()
        self.rv_title.setText(r["name"])
        f = factor_of(r)
        self.rv_meta.setText(f"Dodany {fmt_date(r.get('created'))} · {len(r['items'])} poz." + (f" · ilości przeliczone ×{fmt_num(f)}" if r["servings"] != r["people"] else ""))
        for sp, v in ((self.sp_servings, r["servings"]), (self.sp_people, r["people"])):
            if not sp.hasFocus():
                sp.blockSignals(True)
                sp.setValue(int(v))
                sp.blockSignals(False)
        self.rv_warn.setVisible(not r.get("servingsKnown", True))
        self.rv_text.setPlainText(r.get("text") or "(brak zapisanej treści — pozycje dodane ręcznie)")
        self.btn_text.setVisible(bool(r.get("text")))
        # kroki liczone z zapisanego tekstu – działa też dla przepisów zapisanych wcześniej
        steps = parse_recipe(r["text"])["steps"] if r.get("text") else []
        self.rv_steps.setHtml(steps_html(steps) if steps else
                              "<p style='color:gray'>W zapisanym tekście nie ma opisu przygotowania – są tylko składniki.</p>")

        tree = self.items_tree
        tree.blockSignals(True)
        tree.clear()
        groups: dict[str, list] = {}
        for it in r["items"]:
            groups.setdefault(it.get("group") or "", []).append(it)
        show_groups = len(groups) > 1 or any(groups)
        tree.setRootIsDecorated(False)
        for g, items in groups.items():
            parent = tree.invisibleRootItem()
            if show_groups:
                head = QTreeWidgetItem([g or "Składniki"])
                head.setFlags(Qt.ItemIsEnabled)
                self._bold(head)
                tree.addTopLevelItem(head)
                parent = head
            for it in items:
                ti = QTreeWidgetItem([it["name"], qty_text(it, r)])
                ti.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsUserCheckable)
                ti.setCheckState(0, Qt.Checked if it["checked"] else Qt.Unchecked)
                ti.setData(0, ROLE, it["id"])
                ti.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
                self._strike(ti, it["checked"])
                parent.addChild(ti)
        tree.expandAll()
        tree.blockSignals(False)

    def refresh_combo(self, recipes_too: bool = True):
        rs = combo_recipes(self.state)
        self.cv_meta.setText(
            f"Składniki z {len(rs)} {'przepisu' if len(rs) == 1 else 'przepisów'} – takie same produkty są zsumowane. Liczbę osób zmienisz przy każdym przepisie."
            if rs else "Nie zaznaczono żadnego przepisu. Zaznacz je na liście „Zapisane przepisy” po lewej albo przyciskiem „Do łączonej listy” w otwartym przepisie.")
        for cb, k in ((self.cb_group, "group"), (self.cb_done_last, "doneLast")):
            cb.blockSignals(True)
            cb.setChecked(bool(self.state["combo"].get(k)))
            cb.blockSignals(False)
        if recipes_too:
            self._refresh_combo_recipes(rs)
        self._refresh_combo_tree()

    def _refresh_combo_recipes(self, rs):
        while self.cv_grid.count():
            w = self.cv_grid.takeAt(0).widget()
            if w:
                w.deleteLater()
        for row, r in enumerate(rs):
            name = QPushButton(r["name"])
            name.setFlat(True)
            name.setStyleSheet("text-align: left; font-weight: 600;")
            name.setToolTip("Otwórz przepis")
            name.clicked.connect(lambda _=False, rid=r["id"]: self.open_recipe(rid))
            info = label(f"przepis na {r['servings']} os." + (f" · przeliczony ×{fmt_num(factor_of(r))}" if r["servings"] != r["people"] else ""), "muted", wrap=False)
            sp = QSpinBox()
            sp.setRange(1, 500)
            sp.setValue(int(r["people"]))
            sp.valueChanged.connect(lambda v, rid=r["id"]: self.on_combo_people(rid, v))
            rm = QToolButton()
            rm.setText("✕")
            rm.setToolTip("Zdejmij z łączonej listy")
            rm.clicked.connect(lambda _=False, rid=r["id"]: self.set_marked(rid, False))
            for col, wdg in enumerate((name, info, QLabel("na"), sp, QLabel("os."), rm)):
                self.cv_grid.addWidget(wdg, row, col)
        self.cv_grid.setColumnStretch(1, 1)
        self.cv_recipes.setVisible(bool(rs))

    def _refresh_combo_tree(self):
        tree = self.combo_tree
        tree.blockSignals(True)
        tree.clear()
        lines = build_combo(self.state)
        visible = [l for l in lines if not l["hidden"]]
        for g, ls in sorted_lines(self.state, visible):
            parent = tree.invisibleRootItem()
            if g:
                head = QTreeWidgetItem([f"{g} ({len(ls)})"])
                head.setFlags(Qt.ItemIsEnabled)
                self._bold(head)
                tree.addTopLevelItem(head)
                parent = head
            for l in ls:
                name = l["name"] + (f"  ×{len(l['sources'])}" if len(l["sources"]) > 1 else "")
                ti = QTreeWidgetItem([name, l["qty"] + (" (ręcznie)" if l["manual"] else ""), source_text(l)])
                ti.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsUserCheckable)
                ti.setCheckState(0, Qt.Checked if l["checked"] else Qt.Unchecked)
                ti.setData(0, ROLE, l["key"])
                ti.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
                ti.setToolTip(2, source_text(l))
                ti.setForeground(2, QBrush(QColor(128, 128, 128)))
                self._strike(ti, l["checked"])
                parent.addChild(ti)
        tree.setRootIsDecorated(False)
        tree.expandAll()
        if not visible:
            empty = QTreeWidgetItem(["Lista jest pusta — zaznacz przepisy albo dopisz pozycje poniżej."])
            empty.setFlags(Qt.ItemIsEnabled)
            tree.addTopLevelItem(empty)
        tree.blockSignals(False)

        hidden = [l for l in lines if l["hidden"]]
        self.hidden_box.setVisible(bool(hidden))
        self.hidden_label.setText(f"Usunięte z listy ({len(hidden)})")
        self.hidden_list.clear()
        for l in hidden:
            it = QListWidgetItem(l["name"] + (" — " + l["qty"] if l["qty"] else ""))
            it.setData(ROLE, l["key"])
            self.hidden_list.addItem(it)

    @staticmethod
    def _bold(item: QTreeWidgetItem):
        f = item.font(0)
        f.setBold(True)
        item.setFont(0, f)
        item.setForeground(0, QBrush(QColor(HEAD_COLOR[0])))

    @staticmethod
    def _strike(item: QTreeWidgetItem, on: bool):
        for c in range(item.columnCount()):
            f = item.font(c)
            f.setStrikeOut(on)
            item.setFont(c, f)
        item.setForeground(0, QBrush(QColor(140, 140, 140)) if on else QBrush())
        item.setForeground(1, QBrush(QColor(140, 140, 140)) if on else QBrush())

    def update_progress(self):
        if self.state["comboOpen"]:
            lines = [l for l in build_combo(self.state) if not l["hidden"]]
            done, total, name = sum(1 for l in lines if l["checked"]), len(lines), "Łączona lista"
        elif self.active():
            r = self.active()
            done, total, name = sum(1 for i in r["items"] if i["checked"]), len(r["items"]), r["name"]
        else:
            done = total = 0
            name = ""
        self.progress.setMaximum(max(total, 1))
        self.progress.setValue(done)
        self.counter.setText(f"{name}: {done} / {total} odhaczone" if name else "Wklej przepis albo otwórz zapisany")
        app = QGuiApplication.instance()
        if hasattr(app, "setBadgeNumber"):  # licznik na ikonie w Docku
            app.setBadgeNumber(total - done if name else 0)

    # ------------------------------------------------------------ nawigacja
    def show_paste(self):
        self.paste_open = True
        self.state["comboOpen"] = False
        self.paste_msg.setText("")
        self.refresh_all()
        self.paste_edit.setFocus()

    def cancel_paste(self):
        self.paste_open = False
        self.refresh_all()

    def open_recipe(self, rid: str):
        self.state["activeId"], self.state["comboOpen"], self.paste_open = rid, False, False
        self.btn_text.setChecked(False)
        self.changed()

    def open_combo(self):
        self.state["comboOpen"], self.paste_open = True, False
        self.changed()

    # ------------------------------------------------------------ archiwum i znaczniki
    def on_archive_clicked(self, item: QListWidgetItem):
        if self._toggled_marker:  # kliknięcie w pole wyboru – zostajemy na liście
            return
        self.open_recipe(item.data(ROLE))

    def on_marker_changed(self, item: QListWidgetItem):
        self._toggled_marker = True
        QTimer.singleShot(0, lambda: setattr(self, "_toggled_marker", False))
        rid, on = item.data(ROLE), item.checkState() == Qt.Checked
        self.push_undo()
        self.state["marked"] = [i for i in self.state["marked"] if i != rid] + ([rid] if on else [])
        self.save_now()
        self.refresh_marks()  # bez przebudowy archiwum – nic nie przeskakuje
        if self.state["comboOpen"]:
            self.refresh_combo()
        self.update_progress()
        r = self.recipe(rid)
        self.statusBar().showMessage(("Dodano do łączonej listy: " if on else "Zdjęto z łączonej listy: ") + r["name"], 3000)

    def set_marked(self, rid: str, on: bool):
        self.push_undo()
        self.state["marked"] = [i for i in self.state["marked"] if i != rid] + ([rid] if on else [])
        self.changed()

    def toggle_mark_active(self):
        r = self.active()
        if r:
            self.set_marked(r["id"], r["id"] not in self.state["marked"])

    def mark_all(self):
        self.push_undo()
        all_marked = all(r["id"] in self.state["marked"] for r in self.state["recipes"])
        self.state["marked"] = [] if all_marked else [r["id"] for r in self.state["recipes"]]
        self.changed()

    def archive_menu(self, pos):
        item = self.archive.itemAt(pos)
        if not item:
            return
        m = QMenu(self)
        m.addAction("Otwórz", lambda: self.open_recipe(item.data(ROLE)))
        m.addAction("Usuń przepis…", lambda: self.delete_recipe(item.data(ROLE)))
        m.exec(self.archive.mapToGlobal(pos))

    def delete_selected_recipe(self):
        item = self.archive.currentItem()
        if item:
            self.delete_recipe(item.data(ROLE))

    def delete_recipe(self, rid: str):
        r = self.recipe(rid)
        if not r or QMessageBox.question(self, "Usuń przepis", f"Usunąć przepis „{r['name']}” razem z jego listą zakupów?\n(Możesz to cofnąć: Edycja → Cofnij)") != QMessageBox.Yes:
            return
        self.push_undo()
        self.state["recipes"] = [x for x in self.state["recipes"] if x["id"] != rid]
        self.state["marked"] = [i for i in self.state["marked"] if i != rid]
        if self.state["activeId"] == rid:
            self.state["activeId"] = None
        self.changed()

    # ------------------------------------------------------------ wklejanie przepisu
    def parse_and_save(self):
        text = self.paste_edit.toPlainText()
        if not text.strip():
            self.paste_msg.setText("Najpierw wklej przepis lub listę składników.")
            return
        p = parse_recipe(text)
        if p["onlyUrl"]:
            self.paste_msg.setText("Nie mogę pobrać przepisu z linku. Otwórz stronę z przepisem, skopiuj jego treść (przynajmniej listę składników) i wklej ją tutaj.")
            return
        if not p["items"]:
            self.paste_msg.setText("Nie rozpoznano żadnych składników. Upewnij się, że każdy składnik jest w osobnej linii (np. „500 g mięsa”).")
            return
        n = len(p["items"])
        info = f"Rozpoznano {n} {plural(n, ['składnik', 'składniki', 'składników', 'składnika'])}" + (f" (przepis na {p['servings']} os.)" if p["servings"] else "")
        name, ok = QInputDialog.getText(self, "Zapisz przepis", info + ".\nJak nazwać przepis w archiwum?", QLineEdit.Normal, p["title"])
        if not ok:
            self.paste_msg.setText("Nie zapisano – tekst przepisu został w polu, możesz go poprawić i spróbować jeszcze raz.")
            return
        people = self.state.get("lastPeople") or 4
        r = {
            "id": new_id(), "name": capitalize(name.strip()) or p["title"] or "Przepis z " + datetime.now().strftime("%d.%m.%Y"),
            "servings": p["servings"] or people, "servingsKnown": bool(p["servings"]), "people": people,
            "text": text.strip(), "created": now_iso(),
            "items": [{"id": new_id(), "name": it["name"], "q": it["q"], "raw": it["raw"], "group": it.get("group") or "", "checked": False} for it in p["items"]],
        }
        self.push_undo()
        self.state["recipes"].append(r)
        self.paste_edit.clear()
        self.open_recipe(r["id"])
        self.statusBar().showMessage(f"✓ Zapisano „{r['name']}” w archiwum ({n} poz.)" + ("" if p["servings"] else " – uzupełnij, na ile osób jest przepis"), 6000)

    # ------------------------------------------------------------ przepis
    def rename_recipe(self):
        r = self.active()
        name, ok = QInputDialog.getText(self, "Nazwa przepisu", "Nazwa:", QLineEdit.Normal, r["name"])
        if ok and name.strip():
            self.push_undo()
            r["name"] = name.strip()
            self.changed()

    def on_servings(self, v: int):
        r = self.active()
        if r and not self._building:
            r["servings"], r["servingsKnown"] = v, True
            self.changed()

    def on_people(self, v: int):
        r = self.active()
        if r and not self._building:
            r["people"] = self.state["lastPeople"] = v
            self.changed()

    def _selected_item(self) -> dict | None:
        ti = self.items_tree.currentItem()
        rid = ti.data(0, ROLE) if ti else None
        r = self.active()
        return next((i for i in r["items"] if i["id"] == rid), None) if r and rid else None

    def on_item_checked(self, ti: QTreeWidgetItem, col: int):
        r, iid = self.active(), ti.data(0, ROLE)
        it = next((i for i in r["items"] if i["id"] == iid), None) if r else None
        if not it:
            return
        it["checked"] = ti.checkState(0) == Qt.Checked
        self.items_tree.blockSignals(True)
        self._strike(ti, it["checked"])
        self.items_tree.blockSignals(False)
        self.save_now()
        self.update_progress()
        self.refresh_archive()

    def edit_item(self):
        r, it = self.active(), self._selected_item()
        if not it:
            return
        d = ItemDialog(self, "Edytuj pozycję", it["name"], format_q(it["q"], 1) if it.get("q") else it.get("raw", ""),
                       qty_hint=f"Ilość z przepisu (na {r['servings']} os.) – przeliczy się sama.")
        if d.exec() != QDialog.Accepted or not d.name.text().strip():
            return
        self.push_undo()
        q = parse_qty(d.qty.text())
        it.update({"name": capitalize(d.name.text()), "q": q, "raw": "" if q else d.qty.text().strip()})
        self.changed()

    def delete_item(self):
        r, it = self.active(), self._selected_item()
        if not it:
            return
        self.push_undo()
        r["items"].remove(it)
        self.changed()
        self.statusBar().showMessage(f"Usunięto: {it['name']} (Edycja → Cofnij przywraca)", 4000)

    def add_custom_item(self):
        r = self.active()
        name = self.custom_name.text().strip()
        if not r or not name:
            self.custom_name.setFocus()
            return
        self.push_undo()
        r["items"].append(mk_item(capitalize(name), self.custom_qty.text().strip(), "Własne"))
        self.custom_name.clear()
        self.custom_qty.clear()
        self.changed()
        self.custom_name.setFocus()

    def clear_recipe_checks(self):
        r = self.active()
        if not r or not any(i["checked"] for i in r["items"]):
            return
        if QMessageBox.question(self, "Wyczyść zaznaczenia", f"Wyczyścić wszystkie zaznaczenia w przepisie „{r['name']}”?") == QMessageBox.Yes:
            self.push_undo()
            for i in r["items"]:
                i["checked"] = False
            self.changed()

    # ------------------------------------------------------------ łączona lista
    def _combo_option(self, key: str, on: bool):
        self.state["combo"][key] = on
        self.save_now()
        self.refresh_combo(recipes_too=False)

    def on_combo_people(self, rid: str, v: int):
        r = self.recipe(rid)
        r["people"] = self.state["lastPeople"] = v
        self.save_now()
        self.refresh_combo(recipes_too=False)  # pole liczby osób zostaje, nie traci fokusu
        self.update_progress()

    def _line(self, key: str) -> dict | None:
        return next((l for l in build_combo(self.state) if l["key"] == key), None)

    def _selected_line(self) -> dict | None:
        ti = self.combo_tree.currentItem()
        key = ti.data(0, ROLE) if ti else None
        return self._line(key) if key else None

    def on_line_checked(self, ti: QTreeWidgetItem, col: int):
        L = self._line(ti.data(0, ROLE)) if ti.data(0, ROLE) else None
        if not L:
            return
        on = ti.checkState(0) == Qt.Checked
        set_line_checked(L, on)
        self.save_now()
        if self.state["combo"].get("doneLast"):
            QTimer.singleShot(0, lambda: self.refresh_combo(recipes_too=False))
        else:
            self.combo_tree.blockSignals(True)
            self._strike(ti, on)
            self.combo_tree.blockSignals(False)
        self.update_progress()

    def edit_line(self):
        L = self._selected_line()
        if not L:
            return
        d = ItemDialog(self, "Edytuj dopisaną pozycję" if L["extra"] else "Edytuj pozycję łączonej listy", L["name"], L["qty"],
                       name_hint="" if L["extra"] else "Wpisz nazwę innej pozycji z listy, aby je połączyć (zapamiętam to).",
                       qty_hint="" if L["extra"] else f"Wyczyść, aby wrócić do wyliczonej: {L['auto'] or 'brak'}")
        if d.exec() != QDialog.Accepted:
            return
        if not d.name.text().strip():
            QMessageBox.information(self, "Edycja", "Nazwa nie może być pusta.")
            return
        self.push_undo()
        merged = rename_line(self.state, L, d.name.text(), d.qty.text())
        self.changed()
        if merged:
            self.statusBar().showMessage(f"Połączono z: {capitalize(d.name.text().strip())} – zapamiętam to przy kolejnych listach", 5000)

    def hide_selected_line(self):
        L = self._selected_line()
        if not L:
            return
        self.push_undo()
        if L["extra"]:
            self.state["combo"]["extras"].remove(L["extra"])
        else:
            hide_line(self.state, L["key"], True)
        self.changed()
        self.statusBar().showMessage(f"Usunięto z łączonej listy: {L['name']}", 4000)

    def restore_line(self):
        it = self.hidden_list.currentItem() or self.hidden_list.item(0)
        if it:
            self.push_undo()
            hide_line(self.state, it.data(ROLE), False)
            self.changed()

    def add_extra(self):
        name = self.extra_name.text().strip()
        if not name:
            self.extra_name.setFocus()
            return
        self.push_undo()
        self.state["combo"]["extras"].append(mk_item(capitalize(name), self.extra_qty.text().strip(), "Dopisane"))
        self.extra_name.clear()
        self.extra_qty.clear()
        self.changed()
        self.extra_name.setFocus()

    def clear_combo_checks(self):
        lines = [l for l in build_combo(self.state) if not l["hidden"] and l["checked"]]
        if lines and QMessageBox.question(self, "Wyczyść zaznaczenia", "Wyczyścić zaznaczenia na łączonej liście? Odznaczy to te pozycje także w przepisach.") == QMessageBox.Yes:
            self.push_undo()
            for l in lines:
                set_line_checked(l, False)
            self.changed()

    def reset_combo(self):
        if QMessageBox.question(self, "Nowa łączona lista", "Zacząć nową łączoną listę? Przepisy zostaną odznaczone, a dopisane pozycje i ręczne zmiany ilości usunięte. "
                                "Zapamiętane połączenia nazw zostają. (Możesz to cofnąć: Edycja → Cofnij)") != QMessageBox.Yes:
            return
        self.push_undo()
        self.state["marked"] = []
        self.state["combo"]["extras"], self.state["combo"]["edits"] = [], {}
        self.changed()

    # ------------------------------------------------------------ kopiowanie, drukowanie
    def copy_list(self):
        if self.state["comboOpen"]:
            text = combo_text(self.state)
        elif self.active():
            text = recipe_text(self.active())
        else:
            return
        QApplication.clipboard().setText(text)
        self.statusBar().showMessage("Skopiowano listę do schowka", 3000)

    def print_html(self) -> str | None:
        rows = []
        if self.state["comboOpen"]:
            title = "Łączona lista zakupów"
            sub = ", ".join(f"{r['name']} ({r['people']} os.)" for r in combo_recipes(self.state))
            todo = [l for l in build_combo(self.state) if not l["hidden"] and not l["checked"]]
            for g, ls in sorted_lines(self.state, todo):
                if g:
                    rows.append(f"<tr><td colspan=3><h3>{escape(g)}</h3></td></tr>")
                rows += [f"<tr><td>☐</td><td>{escape(l['name'])}</td><td align=right>{escape(l['qty'])}</td></tr>" for l in ls]
        elif self.active():
            r = self.active()
            title, sub = r["name"], f"na {r['people']} os."
            rows += [f"<tr><td>☐</td><td>{escape(i['name'])}</td><td align=right>{escape(qty_text(i, r))}</td></tr>" for i in r["items"] if not i["checked"]]
        else:
            return None
        return (f"<h2>{escape(title)}</h2><p>{escape(sub)}</p><table width=100% cellpadding=3>{''.join(rows) or '<tr><td>Wszystko kupione</td></tr>'}</table>")

    def print_list(self):
        html = self.print_html()
        if not html:
            self.statusBar().showMessage("Otwórz przepis albo łączoną listę, żeby wydrukować", 3000)
            return
        printer = QPrinter(QPrinter.HighResolution)
        if QPrintDialog(printer, self).exec() == QDialog.Accepted:
            doc = QTextDocument()
            doc.setHtml(html)
            doc.print_(printer)

    # ------------------------------------------------------------ wygląd
    def set_theme(self, key: str):
        QSettings().setValue("theme", key)
        HEAD_COLOR[0] = themes.apply(QApplication.instance(), key)["head"]
        self.refresh_all()

    # ------------------------------------------------------------ aktualizacje
    def auto_check(self):
        """Ciche sprawdzenie po starcie – tylko podpowiada na przycisku, niczego nie instaluje."""
        self._checker = UpdateChecker()
        self._checker.done.connect(self._auto_checked)
        self._checker.start()

    def _auto_checked(self, m):
        if isinstance(m, dict) and m["newer"]:
            self.btn_update.setText(f"⬆ Zainstaluj wersję {m['version']}")
            self.btn_update.setProperty("primary", True)
            self.btn_update.style().polish(self.btn_update)

    def check_updates(self):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            m = updater.check()
        except Exception as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "Aktualizacja", f"Nie udało się sprawdzić aktualizacji.\n{e}")
            return
        QApplication.restoreOverrideCursor()
        if not m["newer"]:
            QMessageBox.information(self, "Aktualizacja", f"Masz najnowszą wersję ({__version__}).")
            return
        if m["needs_rebuild"]:
            d = TextDialog(self, "Aktualizacja", f"Wersja {m['version']} wymaga jednorazowego zbudowania aplikacji od nowa "
                           "(zmieniły się wbudowane biblioteki). Zamknij program i wpisz w Terminalu kolejno:",
                           updater.rebuild_commands(), read_only=True)
            b = button("Kopiuj polecenia", True)
            b.clicked.connect(lambda: (QApplication.clipboard().setText(updater.rebuild_commands()), b.setText("✓ Skopiowano")))
            d.buttons.addWidget(b)
            d.buttons.addStretch(1)
            close = button("Zamknij")
            close.clicked.connect(d.accept)
            d.buttons.addWidget(close)
            d.resize(560, 300)
            d.exec()
            return
        text = f"Dostępna jest wersja {m['version']} (masz {__version__})."
        if m["changes"]:
            text += "\n\nCo nowego:\n" + m["changes"]
        text += "\n\nZainstalować i uruchomić program ponownie? Twoje przepisy zostają bez zmian."
        if QMessageBox.question(self, "Aktualizacja", text) != QMessageBox.Yes:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            msg = updater.install(m)
        except Exception as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "Aktualizacja", f"Nie udało się zainstalować aktualizacji – program działa dalej w obecnej wersji.\n\n{e}")
            return
        QApplication.restoreOverrideCursor()
        self.save_now()
        QMessageBox.information(self, "Aktualizacja", msg + " Program uruchomi się ponownie.")
        updater.restart()
        QApplication.instance().quit()

    # ------------------------------------------------------------ eksport / import (wymiana z claude.ai)
    def export_data(self):
        text = json.dumps(self.state, ensure_ascii=False)
        d = TextDialog(self, "Eksport danych",
                       "Kopia wszystkich przepisów. Aby przenieść je do wersji w claude.ai (telefon): skopiuj ten tekst, "
                       "otwórz aplikację w claude.ai → „Zapisane przepisy” → „Wczytaj kopię” i wklej.", text, read_only=True)
        b_copy, b_file, b_close = button("Kopiuj do schowka", True), button("Zapisz do pliku…"), button("Zamknij")
        b_copy.clicked.connect(lambda: (QApplication.clipboard().setText(text), b_copy.setText("✓ Skopiowano")))
        b_file.clicked.connect(lambda: self._save_export(text))
        b_close.clicked.connect(d.accept)
        for b in (b_copy, b_file):
            d.buttons.addWidget(b)
        d.buttons.addStretch(1)
        d.buttons.addWidget(b_close)
        d.exec()

    def _save_export(self, text: str):
        fn, _ = QFileDialog.getSaveFileName(self, "Zapisz kopię", str(Path.home() / f"przepisy-kopia-{datetime.now():%Y-%m-%d}.json"), "JSON (*.json)")
        if fn:
            Path(fn).write_text(text, encoding="utf-8")

    def import_data(self):
        d = TextDialog(self, "Import danych",
                       "Wklej kopię z claude.ai („Zapisane przepisy” → „Kopia danych”) albo wczytaj plik. "
                       "Nowe przepisy zostaną dopisane, a te same przepisy – zastąpione wersją z kopii.")
        b_file, b_ok, b_cancel = button("Wczytaj z pliku…"), button("Dołącz przepisy", True), button("Anuluj")
        b_file.clicked.connect(lambda: self._load_import_file(d))
        b_ok.clicked.connect(d.accept)
        b_cancel.clicked.connect(d.reject)
        d.buttons.addWidget(b_file)
        d.buttons.addStretch(1)
        d.buttons.addWidget(b_cancel)
        d.buttons.addWidget(b_ok)
        if d.exec() != QDialog.Accepted:
            return
        try:
            incoming = normalize(json.loads(d.edit.toPlainText()))
        except ValueError:
            incoming = None
        if not incoming:
            QMessageBox.warning(self, "Import", "To nie wygląda na kopię danych przepisów – nic nie zmieniono.")
            return
        self.push_undo()
        added, replaced = merge_import(self.state, incoming)
        self.changed()
        QMessageBox.information(self, "Import", f"Dodano {added} {recipe_word(added)}, zaktualizowano {replaced}.")

    def _load_import_file(self, d: TextDialog):
        fn, _ = QFileDialog.getOpenFileName(self, "Wczytaj kopię", str(Path.home()), "JSON (*.json);;Wszystkie pliki (*)")
        if fn:
            d.edit.setPlainText(Path(fn).read_text(encoding="utf-8"))

    def reveal_data(self):
        if sys.platform == "darwin":
            subprocess.run(["open", "-R", str(self.path)], check=False)
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.path.parent)))


def main(argv: list[str] | None = None) -> int:
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName("Przepisy")
    app.setApplicationDisplayName("Przepisy")
    app.setOrganizationName("Przepisy")
    app.setWindowIcon(app_icon())
    HEAD_COLOR[0] = themes.apply(app, QSettings().value("theme", themes.DEFAULT))["head"]
    w = MainWindow(store.data_path())
    w.show()
    if updater.frozen() or updater.repo_dir():
        QTimer.singleShot(3000, w.auto_check)
    return app.exec()
