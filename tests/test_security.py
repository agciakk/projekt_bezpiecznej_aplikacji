from datetime import datetime, timedelta, timezone
import os
import pytest

from ticketdesk.config import AppConfig
from ticketdesk.database import Database
from ticketdesk.exceptions import (
    AuthenticationError,
    AuthorizationError,
    BusinessRuleError,
    ValidationError,
)
from ticketdesk.security import format_warsaw_timestamp
from ticketdesk.services import TicketDeskService


@pytest.fixture
def helpdesk_env():
    config = AppConfig(db_path=":memory:", session_ttl_minutes=30, max_login_attempts=3)
    db = Database(":memory:")
    db.init_schema()
    service = TicketDeskService(db=db, config=config)

    admin_id = service.register_user("anna", "Anna Kot", "Haslo1234!", role="ADMIN")
    tech_id = service.register_user("marek", "Marek Kowal", "Haslo1234!", role="TECHNICIAN")
    tech2_id = service.register_user("tomasz", "Tomasz Nowak", "Haslo1234!", role="TECHNICIAN")
    user_id = service.register_user("ola", "Aleksandra Nowak", "Haslo1234!", role="REPORTER")
    user2_id = service.register_user("oskar", "Oskar Sosna", "Haslo1234!", role="REPORTER")

    return {
        "service": service,
        "db": db,
        "admin_id": admin_id,
        "tech_id": tech_id,
        "tech2_id": tech2_id,
        "user_id": user_id,
        "user2_id": user2_id,
    }


def test_T01_unauthenticated_access_denied(helpdesk_env):
    svc: TicketDeskService = helpdesk_env["service"]
    with pytest.raises(AuthenticationError):
        svc.list_tickets(token=None)
    with pytest.raises(AuthenticationError):
        svc.create_ticket("fake-token", "Brak sieci", "Opis problemu z siecią", "NETWORK")


def test_T02_rbac_role_boundaries_enforced(helpdesk_env):
    svc: TicketDeskService = helpdesk_env["service"]
    user = svc.login("ola", "Haslo1234!")
    tech = svc.login("marek", "Haslo1234!")
    admin = svc.login("anna", "Haslo1234!")

    tid = svc.create_ticket(user.token, "Błąd logowania VPN", "Klient VPN zwraca kod 720", "NETWORK", "HIGH")

    with pytest.raises(AuthorizationError):
        svc.claim_and_start_ticket(user.token, tid)
    with pytest.raises(AuthorizationError):
        svc.change_user_role(user.token, helpdesk_env["user2_id"], "ADMIN")

    with pytest.raises(AuthorizationError):
        svc.create_ticket(tech.token, "Nowe zgłoszenie technika", "Opis testowy", "SOFTWARE")
    with pytest.raises(AuthorizationError):
        svc.lock_user_account(tech.token, helpdesk_env["user_id"])

    with pytest.raises(AuthorizationError):
        svc.claim_and_start_ticket(admin.token, tid)


def test_T03_idor_other_reporter_ticket_denied(helpdesk_env):
    svc: TicketDeskService = helpdesk_env["service"]
    ola = svc.login("ola", "Haslo1234!")
    oskar = svc.login("oskar", "Haslo1234!")

    oskar_tid = svc.create_ticket(oskar.token, "Reset hasła do ERP", "Prośba o reset konta ERP", "ACCESS", "MEDIUM")

    with pytest.raises(AuthorizationError):
        svc.get_ticket_details(ola.token, oskar_tid)
    with pytest.raises(AuthorizationError):
        svc.add_comment(ola.token, oskar_tid, "Podglądam cudze zgłoszenie")
    with pytest.raises(AuthorizationError):
        svc.close_or_reopen_ticket(ola.token, oskar_tid, "CLOSED")


def test_T04_other_technician_blocked_after_claim(helpdesk_env):
    svc: TicketDeskService = helpdesk_env["service"]
    ola = svc.login("ola", "Haslo1234!")
    marek = svc.login("marek", "Haslo1234!")
    tomasz = svc.login("tomasz", "Haslo1234!")

    tid = svc.create_ticket(ola.token, "Problem z drukarką", "Drukarka nie reaguje w sieci", "HARDWARE", "MEDIUM")
    svc.claim_and_start_ticket(marek.token, tid)

    with pytest.raises(AuthorizationError):
        svc.claim_and_start_ticket(tomasz.token, tid)
    with pytest.raises(AuthorizationError):
        svc.get_ticket_details(tomasz.token, tid)
    with pytest.raises(AuthorizationError):
        svc.add_comment(tomasz.token, tid, "Próba ingerencji w przejęte zgłoszenie")
    with pytest.raises(AuthorizationError):
        svc.resolve_ticket(tomasz.token, tid, "Próba zamknięcia cudzego ticketa")


def test_T05_invalid_input_rejected(helpdesk_env):
    svc: TicketDeskService = helpdesk_env["service"]
    ola = svc.login("ola", "Haslo1234!")

    with pytest.raises(ValidationError):
        svc.create_ticket(ola.token, "abc", "Za krótki temat", "SOFTWARE")
    with pytest.raises(ValidationError):
        svc.create_ticket(ola.token, "Temat\x00NUL", "Opis z bajtem zerowym", "SOFTWARE")
    with pytest.raises(ValidationError):
        svc.create_ticket(ola.token, "Poprawny temat", "Poprawny opis problemu", "INVALID_CAT")


def test_T06_sql_injection_safe_parameterized(helpdesk_env):
    svc: TicketDeskService = helpdesk_env["service"]
    ola = svc.login("ola", "Haslo1234!")

    sqli_title = "Drukarka'); DROP TABLE tickets; --"
    tid = svc.create_ticket(ola.token, sqli_title, "Opis drukarki sieciowej", "HARDWARE", "LOW")
    details = svc.get_ticket_details(ola.token, tid)
    assert details["title"] == sqli_title
    assert details["reporter_name"] == "Aleksandra Nowak"


def test_T07_weak_password_rejected(helpdesk_env):
    svc: TicketDeskService = helpdesk_env["service"]
    with pytest.raises(ValidationError):
        svc.register_user("slaby", "Słabe Hasło", "krotkie", role="REPORTER")
    with pytest.raises(ValidationError):
        svc.register_user("bezspec", "Bez Znaku", "BezZnaku12345", role="REPORTER")


def test_T08_password_hashed_with_pbkdf2_salt(helpdesk_env):
    db: Database = helpdesk_env["db"]
    conn = db.connect()
    row = conn.execute("SELECT password_hash FROM users WHERE username = 'ola'").fetchone()
    assert row is not None
    stored = row["password_hash"]
    assert stored.startswith("pbkdf2_sha256$310000$")
    assert "Haslo1234!" not in stored


def test_T09_bruteforce_lockout_and_admin_unlock(helpdesk_env):
    svc: TicketDeskService = helpdesk_env["service"]

    for _ in range(3):
        with pytest.raises(AuthenticationError):
            svc.login("ola", "WrongPass#2026")

    with pytest.raises(AuthenticationError) as exc:
        svc.login("ola", "Haslo1234!")
    assert "zablokowane" in str(exc.value).lower()

    admin = svc.login("anna", "Haslo1234!")
    svc.unlock_user_account(admin.token, helpdesk_env["user_id"])

    sess = svc.login("ola", "Haslo1234!")
    assert sess.username == "ola"


def test_T10_generic_login_error_prevents_enumeration(helpdesk_env):
    svc: TicketDeskService = helpdesk_env["service"]

    with pytest.raises(AuthenticationError) as exc_unknown:
        svc.login("nieistniejacy_user", "Haslo1234!")
    with pytest.raises(AuthenticationError) as exc_wrong_pw:
        svc.login("ola", "ZleHaslo1234!")

    assert str(exc_unknown.value) == str(exc_wrong_pw.value)


def test_T11_session_expiry_and_logout(helpdesk_env):
    svc: TicketDeskService = helpdesk_env["service"]
    ola = svc.login("ola", "Haslo1234!")
    ola.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)

    with pytest.raises(AuthenticationError):
        svc.list_tickets(ola.token)

    ola_again = svc.login("ola", "Haslo1234!")
    svc.logout(ola_again.token)
    with pytest.raises(AuthenticationError):
        svc.list_tickets(ola_again.token)


def test_T12_ticket_lifecycle_state_machine(helpdesk_env):
    svc: TicketDeskService = helpdesk_env["service"]
    ola = svc.login("ola", "Haslo1234!")
    marek = svc.login("marek", "Haslo1234!")

    tid = svc.create_ticket(ola.token, "Awaria poczty", "Nie mogę wysyłać wiadomości", "SOFTWARE", "HIGH")

    with pytest.raises(AuthorizationError):
        svc.resolve_ticket(marek.token, tid, "Naprawione")
    with pytest.raises(BusinessRuleError):
        svc.close_or_reopen_ticket(ola.token, tid, "CLOSED")

    svc.claim_and_start_ticket(marek.token, tid)
    details = svc.get_ticket_details(marek.token, tid)
    assert details["assignee_name"] == "Marek Kowal"
    assert details["reporter_name"] == "Aleksandra Nowak"

    svc.resolve_ticket(marek.token, tid, "Zwiększono limit rozmiaru wiadomości na serwerze.")
    svc.close_or_reopen_ticket(ola.token, tid, "CLOSED")

    with pytest.raises(BusinessRuleError):
        svc.add_comment(ola.token, tid, "Komentarz po zamknięciu")


def test_T13_admin_role_lock_and_self_protection(helpdesk_env):
    svc: TicketDeskService = helpdesk_env["service"]
    admin = svc.login("anna", "Haslo1234!")
    oskar_id = helpdesk_env["user2_id"]

    svc.change_user_role(admin.token, oskar_id, "TECHNICIAN")
    oskar_tech = svc.login("oskar", "Haslo1234!")
    assert oskar_tech.role == "TECHNICIAN"

    svc.change_user_role(admin.token, oskar_id, "ADMIN")
    with pytest.raises(AuthenticationError):
        svc.list_tickets(oskar_tech.token)

    ola_sess = svc.login("ola", "Haslo1234!")
    svc.lock_user_account(admin.token, helpdesk_env["user_id"])
    with pytest.raises(AuthenticationError):
        svc.list_tickets(ola_sess.token)

    with pytest.raises(BusinessRuleError):
        svc.lock_user_account(admin.token, helpdesk_env["admin_id"])
    with pytest.raises(BusinessRuleError):
        svc.change_user_role(admin.token, helpdesk_env["admin_id"], "REPORTER")


def test_T14_audit_log_sanitization_and_warsaw_time(helpdesk_env):
    svc: TicketDeskService = helpdesk_env["service"]
    admin = svc.login("anna", "Haslo1234!")
    svc.log_event("ola", "CUSTOM_EVENT", "ticket:1", "SUCCESS", "Linia1\nLinia2\tTab")
    logs = svc.list_audit_logs(admin.token, limit=20)
    custom = [e for e in logs if e["action"] == "CUSTOM_EVENT"][0]
    assert "\n" not in custom["details"]
    assert "\t" not in custom["details"]
    formatted = format_warsaw_timestamp("2026-12-20T11:00:00+00:00")
    assert formatted == "20.12.2026 12:00:00"


def test_T15_config_and_repo_hygiene():
    assert os.path.exists(".env.example")
    assert os.path.exists("requirements.txt")
    assert os.path.exists(".gitignore")
    with open(".gitignore", "r", encoding="utf-8") as f:
        gi = f.read()
    assert "*.db" in gi
    assert ".env" in gi
