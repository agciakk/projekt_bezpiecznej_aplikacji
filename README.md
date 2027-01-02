# TicketDesk — Desktopowy System Zgłoszeń Serwisowych

Lokalny system helpdesk w architekturze desktopowej (Tkinter / ttk, SQLite 3, PBKDF2-HMAC-SHA256), zaprojektowany z naciskiem na bezpieczeństwo i czytelny obieg zgłoszeń. Zapewnia obsługę High-DPI na Windowsie, kontrolę dostępu opartą na rolach (REPORTER, TECHNICIAN, ADMIN), pełne dane zgłaszających i serwisantów oraz blokadę zgłoszeń przejętych przez innego technika. Całość uzupełnia dziennik audytowy w strefie Europe/Warsaw (DD.MM.YYYY HH:MM:SS) i pakiet 15 automatycznych testów bezpieczeństwa (T-01–T-15).

## Wymagania środowiskowe
- **Python 3.13+** (z modułem `tkinter` / `ttk` oraz wbudowanym `sqlite3`)
- System operacyjny: Windows 10/11, Linux lub macOS (aplikacja działa lokalnie, bez serwera sieciowego)

## Instalacja i konfiguracja
Wszystkie poniższe polecenia uruchamiaj **z katalogu głównego repozytorium** (`ticketdesk/`):

```cmd
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
copy .env.example .env
```

> Uwaga: plik `.env` oraz lokalne bazy `*.db` są wykluczone przez `.gitignore` i nie powinny trafiać do repozytorium.

## Konfiguracja (`.env.example`)
Aplikacja czyta parametry przez `ticketdesk/config.py` z bezpiecznymi wartościami domyślnymi:

```ini
TICKETDESK_DB_PATH=ticketdesk.db
TICKETDESK_SESSION_TTL_MINUTES=30
TICKETDESK_MAX_LOGIN_ATTEMPTS=5
```

## Uruchomienie aplikacji (z katalogu głównego)
```cmd
python main.py
```

Przy pierwszym uruchomieniu na czystej bazie moduł `ticketdesk/database.py` (który pełni rolę definicji schematu/migracji i inicjalizacji bazy) tworzy tabele oraz indeksy (`idx_tickets_reporter`, `idx_tickets_assignee`, `idx_comments_ticket`), włącza `PRAGMA foreign_keys = ON` oraz zasiewa syntetyczne dane testowe (`seed_demo_data()`).

## Konta startowe i syntetyczne dane testowe
Hasło początkowe dla kont demo (wyłącznie do testów lokalnych): `Haslo1234!`

- `anna` — Anna Kot (`ADMIN`) — zarządzanie kontami/rolami, przypisywanie zgłoszeń, podgląd `audit_logs`
- `marek` — Marek Kowal (`TECHNICIAN`) — przejmowanie i rozwiązywanie zgłoszeń
- `ola` — Aleksandra Nowak (`REPORTER`) — tworzenie, komentowanie i zamykanie własnych zgłoszeń
- `oskar` — Oskar Sosna (`REPORTER`) — tworzenie, komentowanie i zamykanie własnych zgłoszeń

Przykładowe dane zasiewane przez `Database.seed_demo_data()`:
- 2 zgłoszenia (`IN_PROGRESS` dla `ola` przypisane do `marek` oraz `OPEN` dla `oskar` nieprzypisane)
- 2 komentarze w wątku zgłoszenia `ola` / `marek`
- wpis inicjalizacyjny w `audit_logs` (`INIT_HELPDESK`)

## Uruchomienie 15 testów bezpieczeństwa (z katalogu głównego)
Test `test_T15_config_and_repo_hygiene` sprawdza względne ścieżki (`.env.example`, `requirements.txt`, `.gitignore`), dlatego **musisz uruchamiać `pytest` z katalogu głównego projektu**:

```cmd
python -m pytest -v
```