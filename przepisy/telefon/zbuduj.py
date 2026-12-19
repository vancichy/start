#!/usr/bin/env python3
"""Buduje wersję na iPhone'a (aplikacja webowa do zainstalowania z Safari) z ../laczona-lista.html.

Uruchom po każdej zmianie laczona-lista.html:  python3 przepisy/telefon/zbuduj.py
Powstaje: index.html (ta sama aplikacja + ikona, praca bez internetu, podpowiedź instalacji),
manifest.webmanifest, sw.js i ikony PNG (ikony – gdy jest PySide6, inaczej zostają dotychczasowe).
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # ikony rysujemy bez okna

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "laczona-lista.html"
ICONS = {"ikona-180.png": 180, "ikona-192.png": 192, "ikona-512.png": 512}

HEAD = """<link rel="manifest" href="manifest.webmanifest">
<link rel="apple-touch-icon" href="ikona-180.png">
<link rel="icon" type="image/png" href="ikona-192.png">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Przepisy">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<meta name="theme-color" content="#f6f3ee" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#161412" media="(prefers-color-scheme: dark)">
<style>
  #installHint { display: flex; gap: 10px; align-items: flex-start; background: var(--accent-soft); color: var(--text);
    border-radius: 12px; padding: 12px 14px; margin: 12px 12px 0; font-size: .95rem; line-height: 1.45; }
  #installHint b { white-space: nowrap; }
  #installHint button { margin-left: auto; flex: none; }
</style>
"""

BODY = """<script>
/* Wersja na telefon: praca bez internetu i podpowiedź, jak dodać ikonę na ekran iPhone'a */
if ('serviceWorker' in navigator) {
  // nowa wersja przejęła stronę (np. po aktualizacji na GitHubie) – przeładuj raz, żeby od razu ją pokazać
  const hadController = !!navigator.serviceWorker.controller; let reloaded = false;
  navigator.serviceWorker.addEventListener('controllerchange', () => { if (hadController && !reloaded) { reloaded = true; location.reload(); } });
  addEventListener('load', () => navigator.serviceWorker.register('sw.js', { updateViaCache: 'none' }).then(r => r.update()).catch(() => {}));
}
(() => {
  const standalone = navigator.standalone || matchMedia('(display-mode: standalone)').matches;
  const ios = /iP(hone|od|ad)/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  let hidden = false; try { hidden = localStorage.getItem('installHintHidden') === '1'; } catch (e) {}
  if (standalone || !ios || hidden) return;
  const box = document.createElement('div'); box.id = 'installHint'; box.setAttribute('role', 'note');
  box.innerHTML = '<div>Zainstaluj na iPhonie: stuknij <b>Udostępnij</b> (kwadrat ze strzałką, w nowszym iOS pod <b>⋯</b>), potem <b>Do ekranu początkowego</b> → <b>Dodaj</b>.</div>';
  const x = document.createElement('button'); x.type = 'button'; x.className = 'small'; x.textContent = 'Ukryj';
  x.addEventListener('click', () => { box.remove(); try { localStorage.setItem('installHintHidden', '1'); } catch (e) {} });
  box.append(x); document.body.prepend(box);
})();
</script>
"""

SW = """// Praca bez internetu: najpierw sieć (żeby od razu dostać nową wersję), po 4 s lub bez sieci – zapisana kopia.
const CACHE = 'przepisy-%(ver)s';
const FILES = ['./', './index.html', './manifest.webmanifest', './ikona-180.png', './ikona-192.png', './ikona-512.png'];
self.addEventListener('install', e => { self.skipWaiting(); e.waitUntil(caches.open(CACHE).then(c => c.addAll(FILES.map(f => new Request(f, { cache: 'reload' }))))); });
self.addEventListener('activate', e => e.waitUntil(
  caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET' || new URL(req.url).origin !== location.origin) return;
  const fromCache = () => caches.match(req, { ignoreSearch: true }).then(r => r || caches.match('./index.html'));
  // cache: 'no-cache' – pytaj serwer o nowszą wersję, nie bierz kopii z pamięci przeglądarki (GitHub trzyma ją 10 min)
  const net = fetch(req.mode === 'navigate' ? new Request(req.url, { cache: 'no-cache' }) : new Request(req, { cache: 'no-cache' })).then(r => { if (r.ok) { const c = r.clone(); caches.open(CACHE).then(k => k.put(req, c)); } return r; });
  e.respondWith(new Promise(resolve => {
    const t = setTimeout(() => fromCache().then(r => r && resolve(r)), 4000);
    net.then(r => { clearTimeout(t); resolve(r); }, () => { clearTimeout(t); fromCache().then(resolve); });
  }));
});
"""

MANIFEST = {
    "name": "Przepisy – łączona lista zakupów", "short_name": "Przepisy", "lang": "pl",
    "start_url": "./", "scope": "./", "display": "standalone",
    "background_color": "#f6f3ee", "theme_color": "#f6f3ee",
    "icons": [{"src": n, "sizes": f"{s}x{s}", "type": "image/png", "purpose": "any"} for n, s in ICONS.items()]
    + [{"src": "ikona-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}],
}


def build_icons() -> bool:
    """Ikona z programu na Maca na kremowym tle – iPhone zamienia przezroczystość na czarne tło."""
    try:
        sys.path.insert(0, str(HERE.parent / "desktop"))
        from PySide6.QtCore import QRectF, Qt
        from PySide6.QtGui import QColor, QGuiApplication, QLinearGradient, QPainter, QPixmap
        from przepisy_app.icon import icon_pixmap
    except ImportError:
        return False
    _app = QGuiApplication.instance() or QGuiApplication(["zbuduj"])
    for name, size in ICONS.items():
        pm = QPixmap(size, size)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        g = QLinearGradient(0, 0, 0, size)
        g.setColorAt(0, QColor("#fff8ea"))
        g.setColorAt(1, QColor("#ffe7bd"))
        p.fillRect(QRectF(0, 0, size, size), g)
        inner = round(size * 0.78)  # margines na zaokrąglenie rogów przez iOS / Androida
        off = (size - inner) // 2
        p.drawPixmap(off, off + round(size * 0.01), icon_pixmap(inner))
        p.end()
        pm.save(str(HERE / name))
    return True


def main() -> None:
    html = SRC.read_text(encoding="utf-8")
    vp = '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
    assert html.count(vp) == 1 and html.count("</body>") == 1, "zmienił się nagłówek laczona-lista.html – popraw zbuduj.py"
    html = html.replace(vp, vp + HEAD).replace("</body>", BODY + "</body>")
    (HERE / "index.html").write_text(html, encoding="utf-8")
    (HERE / "manifest.webmanifest").write_text(json.dumps(MANIFEST, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ver = hashlib.sha256(html.encode()).hexdigest()[:10]  # nowa wersja aplikacji = nowa pamięć podręczna
    (HERE / "sw.js").write_text(SW % {"ver": ver}, encoding="utf-8")
    icons = build_icons()
    print("zapisano index.html, manifest.webmanifest, sw.js" + (", ikony" if icons else " (ikony bez zmian – brak PySide6)"))


if __name__ == "__main__":
    main()
