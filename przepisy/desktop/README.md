# Przepisy – program na Maca (Python)

Ta sama aplikacja co [`../laczona-lista.html`](../laczona-lista.html), napisana od nowa w Pythonie (PySide6 / Qt):
wklejanie przepisów, archiwum ze znacznikami, łączona lista zakupów z edycją (sumowanie, działy sklepu,
łączenie i ukrywanie pozycji, dopisywanie), przeliczanie na liczbę osób, drukowanie, cofanie (⌘Z).

Rozpoznawanie składników i sumowanie działa **tak samo jak w wersji www** – sprawdzają to testy
(`tests/test_parity.py` porównuje wyniki z kodem JavaScript).

## Gdzie są dane

Plik `iCloud Drive/Przepisy/przepisy.json` (gdy iCloud jest wyłączony: `Dokumenty/Przepisy/przepisy.json`).
Każda zmiana zapisuje się od razu. Jeśli plik zmieni się na innym Macu (przez iCloud), program sam go wczyta.
Plik pokazuje *Plik → Pokaż plik danych w Finderze*.

## Przenoszenie przepisów z/do wersji w claude.ai (telefon)

- **Z claude.ai do programu:** w aplikacji www „Zapisane przepisy” → **Kopia danych** → Kopiuj;
  w programie *Plik → Importuj dane…* → wklej → **Dołącz przepisy**.
- **Z programu do claude.ai:** *Plik → Eksportuj dane…* → Kopiuj do schowka;
  w aplikacji www „Zapisane przepisy” → **Wczytaj kopię** → wklej.

Import dopisuje nowe przepisy i zastępuje te same (rozpoznawane po identyfikatorze) wersją z kopii – nic nie jest usuwane.

## Uruchomienie (Terminal, w tym folderze)

```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
```

```bash
python3 przepisy.py
```

## Zbudowanie aplikacji `Przepisy.app`

```bash
./build_mac.sh
```

Gotowa aplikacja jest w `dist/Przepisy.app` – przenieś ją do folderu Aplikacje.
Przy pierwszym uruchomieniu macOS może ją zablokować (nie jest podpisana): kliknij ją prawym przyciskiem → **Otwórz** → **Otwórz**.

## Testy

```bash
pip install -r requirements-dev.txt && python3 -m pytest -q tests
```
