# Raport z wykonania testów bezpieczeństwa — TicketDesk

**Data wygenerowania raportu:** 29.12.2026
**Wersja aplikacji / dokumentacji:** TicketDesk v1.0
**Środowisko uruchomieniowe:** Python 3.13+, SQLite 3
**Narzędzie testowe:** `pytest` (`tests/test_security.py`)\
**Polecenie uruchomienia:** `python -m pytest -v`

---

## 1. Zakres i zasady testowania

* Testy przeprowadzono wyłącznie dla lokalnej aplikacji **TicketDesk** w odizolowanym środowisku testowym (tymczasowa baza danych SQLite bez dostępu do sieci).
* Wykorzystano wyłącznie syntetyczne konta testowe: `anna` (`ADMIN`), `marek` (`TECHNICIAN`), `ola` (`REPORTER`), `oskar` (`REPORTER`).
* Nie wykonywano testów obciążeniowych, destrukcyjnych ani prób naruszenia zabezpieczeń systemów zewnętrznych.

---

## 2. Podsumowanie wyników

| Metryka | Wartość |
| --- | --- |
| Liczba zaplanowanych testów | 15 (`T-01`–`T-15`) |
| Liczba wykonanych testów | 15 |
| Zaliczone (`PASSED`) | 15 |
| Niezaliczone (`FAILED`) | 0 |
| Zablokowane / pominięte (`SKIPPED`) | 0 |

---

## 3. Szczegółowe wyniki przypadków testowych

| ID       | Nazwa testu w `pytest`                              | Powiązane wymaganie / zagrożenie        | Status   | Oczekiwany i uzyskany wynik                                                                               |
| -------- | --------------------------------------------------- | --------------------------------------- | -------- | --------------------------------------------------------------------------------------------------------- |
| **T-01** | `test_T01_unauthenticated_access_denied`            | `SEC-07` / `THR-02`                     | `PASSED` | Wywołania metod bez ważnego tokenu sesji odrzucone wyjątkiem `AuthenticationError`.                       |
| **T-02** | `test_T02_rbac_role_boundaries_enforced`            | `SEC-08` / `THR-03`                     | `PASSED` | Próby wywołania metod innej roli odrzucone wyjątkiem `AuthorizationError`, zapis `DENIED` w `audit_logs`. |
| **T-03** | `test_T03_idor_other_reporter_ticket_denied`        | `SEC-09` / `THR-02`                     | `PASSED` | Próba odczytu, komentarza i zamknięcia cudzego zgłoszenia odrzucona wyjątkiem `AuthorizationError`.       |
| **T-04** | `test_T04_other_technician_blocked_after_claim`     | `SEC-09` / `THR-02`                     | `PASSED` | Zgłoszenie przejęte przez technika jest niedostępne dla innego technika (`AuthorizationError`).           |
| **T-05** | `test_T05_invalid_input_rejected`                   | `SEC-10` / `THR-04`                     | `PASSED` | Zbyt krótkie pola, znak `\x00` i niepoprawne wartości enumów odrzucone wyjątkiem `ValidationError`.       |
| **T-06** | `test_T06_sql_injection_safe_parameterized`         | `SEC-11` / `THR-04`                     | `PASSED` | Ładunki `' OR '1'='1` potraktowane jako zwykły tekst dzięki zapytaniom parametryzowanym (`?`).            |
| **T-07** | `test_T07_weak_password_rejected`                   | `SEC-01` / `THR-01`                     | `PASSED` | Hasła niespełniające kryteriów złożoności odrzucone wyjątkiem `ValidationError`.                          |
| **T-08** | `test_T08_password_hashed_with_pbkdf2_salt`         | `SEC-02` / `THR-01`                     | `PASSED` | Skróty haseł zapisywane w formacie `pbkdf2_sha256$310000$...` z indywidualną solą 16 B.                   |
| **T-09** | `test_T09_bruteforce_lockout_and_admin_unlock`      | `SEC-03` / `THR-01`                     | `PASSED` | Po 5 nieudanych próbach konto uzyskuje status `LOCKED`; odblokowanie przez `ADMIN` przywraca dostęp.      |
| **T-10** | `test_T10_generic_login_error_prevents_enumeration` | `SEC-04` / `THR-01`                     | `PASSED` | Błędny login i błędne hasło zwracają identyczny komunikat błędu `AuthenticationError`.                    |
| **T-11** | `test_T11_session_expiry_and_logout`                | `SEC-05`, `SEC-06` / `THR-05`           | `PASSED` | Tokeny po `logout()` i po upływie TTL (30 min) są odrzucane wyjątkiem `AuthenticationError`.              |
| **T-12** | `test_T12_ticket_lifecycle_state_machine`           | `FUN-04`, `FUN-05`, `SEC-10` / `THR-06` | `PASSED` | Poprawne przejścia maszyny stanów działają; komentarz po `CLOSED` zwraca `BusinessRuleError`.             |
| **T-13** | `test_T13_admin_role_lock_and_self_protection`      | `SEC-06`, `SEC-08` / `THR-03`, `THR-05` | `PASSED` | Blokada konta unieważnia sesje celu; próba samo-blokady `ADMIN` odrzucona (`BusinessRuleError`).          |
| **T-14** | `test_T14_audit_log_sanitization_and_warsaw_time`   | `SEC-13` / `THR-07`                     | `PASSED` | Brak haseł i znaków CR/LF w `audit_logs`; poprawny znacznik czasu dla strefy `Europe/Warsaw`.             |
| **T-15** | `test_T15_config_and_repo_hygiene`                  | `SEC-14`, `SEC-15` / `THR-07`, `THR-08` | `PASSED` | Wyjątki dziedziczą po `TicketDeskError`; brak plików `.env` i `*.db` w repozytorium.                      |

---

## 4. Log z uruchomienia `pytest`

```text
============================= test session starts =============================
platform win32 -- Python 3.13.14, pytest-8.3.4, pluggy-1.6.0 -- C:\Users\niksi\AppData\Local\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\niksi\Desktop\ticketdesk
plugins: anyio-4.13.0, mock-3.15.1
collecting ... collected 15 items

tests/test_security.py::test_T01_unauthenticated_access_denied PASSED    [  6%]
tests/test_security.py::test_T02_rbac_role_boundaries_enforced PASSED    [ 13%]
tests/test_security.py::test_T03_idor_other_reporter_ticket_denied PASSED [ 20%]
tests/test_security.py::test_T04_other_technician_blocked_after_claim PASSED [ 26%]
tests/test_security.py::test_T05_invalid_input_rejected PASSED           [ 33%]
tests/test_security.py::test_T06_sql_injection_safe_parameterized PASSED [ 40%]
tests/test_security.py::test_T07_weak_password_rejected PASSED           [ 46%]
tests/test_security.py::test_T08_password_hashed_with_pbkdf2_salt PASSED [ 53%]
tests/test_security.py::test_T09_bruteforce_lockout_and_admin_unlock PASSED [ 60%]
tests/test_security.py::test_T10_generic_login_error_prevents_enumeration PASSED [ 66%]
tests/test_security.py::test_T11_session_expiry_and_logout PASSED        [ 73%]
tests/test_security.py::test_T12_ticket_lifecycle_state_machine PASSED   [ 80%]
tests/test_security.py::test_T13_admin_role_lock_and_self_protection PASSED [ 86%]
tests/test_security.py::test_T14_audit_log_sanitization_and_warsaw_time PASSED [ 93%]
tests/test_security.py::test_T15_config_and_repo_hygiene PASSED          [100%]

============================= 15 passed in 13.32s =============================

```

---

## 5. Ograniczenia weryfikacji

Brak błędów w przeprowadzonych testach automatycznych nie stanowi dowodu całkowitego bezpieczeństwa systemu. Testy nie obejmowały m.in. audytu zewnętrznego, testów penetracyjnych systemu operacyjnego, szyfrowania całego pliku bazy danych `ticketdesk.db` na dysku (ochrona opiera się na uprawnieniach ACL / `chmod 600`) ani analizy dynamicznej warstwy GUI (`tkinter`).