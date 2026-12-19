# Przepisy na iPhone'a

Wersja aplikacji `../laczona-lista.html` do zainstalowania na iPhonie jak zwykła aplikacja (ikona na ekranie początkowym, działa też bez internetu).

Adres (po włączeniu GitHub Pages dla repozytorium): https://vancichy.github.io/start/przepisy/telefon/

## Instalacja na iPhonie
1. Otwórz adres powyżej w **Safari**.
2. Stuknij **Udostępnij** (kwadrat ze strzałką; w nowszym iOS pod `⋯`).
3. Wybierz **Do ekranu początkowego** → **Dodaj**.

Przepisy zapisują się na telefonie. Przenoszenie z/do programu na Maca: **Kopia danych → Zapisz plik** oraz **Wczytaj kopię → Wybierz plik…** (np. iCloud Drive → Przepisy → przepisy.json).

## Po zmianie `laczona-lista.html`
```bash
python3 przepisy/telefon/zbuduj.py
```
Skrypt odtwarza `index.html`, `manifest.webmanifest`, `sw.js` i ikony (ikony rysuje z `desktop/przepisy_app/icon.py`, potrzebny PySide6).
