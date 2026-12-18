# start

Domowe aplikacje do planowania posiłków i zakupów. Każda to jeden plik HTML – działa po otwarciu w przeglądarce, a wersje w claude.ai zapisują dane w chmurze.

## Jadłospis

| Plik | Aplikacja | Co robi |
|---|---|---|
| [`jadlospis/jadlospis.html`](jadlospis/jadlospis.html) | Jadłospis tygodniowy | Losowanie posiłków na tydzień, liczba osób na dzień, lista zakupów z cenami z paragonów, wykluczenia produktów, wydruk kieszonkowy. |

## Przepisy

| Plik | Aplikacja | Co robi |
|---|---|---|
| [`przepisy/laczona-lista.html`](przepisy/laczona-lista.html) | Przepisy – łączona lista zakupów | **Aktualna.** Wklejanie przepisów, archiwum ze znacznikami, łączona lista zakupów (sumowanie składników, działy sklepu, edycja), synchronizacja telefon–komputer. Można ją zainstalować jako aplikację na komputer z aplikacji Claude (menu, skróty, drukowanie, licznik na ikonie). |
| [`przepisy/desktop/`](przepisy/desktop/) | Przepisy – program na Maca (Python) | Ta sama aplikacja jako zwykły program (PySide6/Qt). Dane w pliku w iCloud Drive; przepisy przenosi się z/do wersji w claude.ai przez „Kopia danych” / „Wczytaj kopię”. Instrukcja w [`przepisy/desktop/README.md`](przepisy/desktop/README.md). |
| [`przepisy/lista-zakupow.html`](przepisy/lista-zakupow.html) | Przepis – lista zakupów | Poprzednia wersja (wzór): lista zakupów z jednego przepisu. |

## Gałęzie

Jedna gałąź: `main`. Nowe zmiany robimy na krótkich gałęziach i łączymy z `main`.
