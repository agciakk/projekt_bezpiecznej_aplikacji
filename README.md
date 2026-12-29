# TicketDesk — Desktopowy System Zgłoszeń Serwisowych

Desktopowa aplikacja (`Tkinter / ttk` + `SQLite` + `PBKDF2-HMAC-SHA256`) z obsługą High-DPI na Windowsie, kontrolą dostępu RBAC (`REPORTER`, `TECHNICIAN`, `ADMIN`), wyświetlaniem pełnych imion i nazwisk zgłaszających i serwisantów, blokadą przejętego zgłoszenia przed innymi technikami, dziennikiem audytowym w strefie czasowej `Europe/Warsaw` (`DD.MM.YYYY HH:MM:SS`) oraz zestawem **15 automatycznych testów bezpieczeństwa**.

## Uruchomienie aplikacji
```cmd
python main.py
```

## Konta startowe (dane testowe)
- `anna` / `Haslo1234!` — Anna Kot (`ADMIN`)
- `marek` / `Haslo1234!` — Marek Kowal (`TECHNICIAN`)
- `ola` / `Haslo1234!` — Aleksandra Nowak (`REPORTER`)
- `oskar` / `Haslo1234!` — Oskar Sosna (`REPORTER`)

## Uruchomienie 15 testów bezpieczeństwa
```cmd
python -m pip install -r requirements.txt
python -m pytest -v
```
