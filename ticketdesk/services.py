import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from ticketdesk.config import AppConfig
from ticketdesk.database import Database
from ticketdesk.exceptions import (
    AuthenticationError,
    AuthorizationError,
    BusinessRuleError,
    ValidationError,
)
from ticketdesk.security import (
    ALLOWED_CATEGORIES,
    ALLOWED_PRIORITIES,
    ALLOWED_ROLES,
    ALLOWED_STATUSES,
    hash_password,
    now_utc_iso,
    sanitize_for_log,
    validate_password_strength,
    verify_password,
)


@dataclass
class SessionContext:
    token: str
    user_id: int
    username: str
    full_name: str
    role: str
    expires_at: datetime


class TicketDeskService:
    def __init__(self, db: Database, config: AppConfig | None = None):
        self.db = db
        self.config = config or AppConfig()
        self._sessions: dict[str, SessionContext] = {}

    def log_event(self, actor_username: str, action: str, resource: str, outcome: str, details: str = "") -> None:
        conn = self.db.connect()
        try:
            conn.execute(
                "INSERT INTO audit_logs (timestamp, actor_username, action, resource, outcome, details) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    now_utc_iso(),
                    sanitize_for_log(actor_username, 40),
                    sanitize_for_log(action, 60),
                    sanitize_for_log(resource, 80),
                    outcome,
                    sanitize_for_log(details, 180),
                ),
            )
            conn.commit()
        finally:
            self.db.close(conn)

    @staticmethod
    def _validate_username(username: str) -> str:
        if not isinstance(username, str):
            raise ValidationError("Login musi być tekstem.")
        cleaned = username.strip()
        if not re.fullmatch(r"[a-zA-Z0-9_.-]{3,40}", cleaned):
            raise ValidationError("Login musi mieć 3-40 znaków (litery, cyfry, _, ., -).")
        return cleaned

    @staticmethod
    def _validate_text(value: str, field_name: str, min_len: int, max_len: int) -> str:
        if not isinstance(value, str):
            raise ValidationError(f"Pole '{field_name}' musi być tekstem.")
        if "\x00" in value:
            raise ValidationError(f"Pole '{field_name}' zawiera niedozwolony znak sterujący.")
        cleaned = value.strip()
        if len(cleaned) < min_len or len(cleaned) > max_len:
            raise ValidationError(f"Pole '{field_name}' musi mieć od {min_len} do {max_len} znaków.")
        return cleaned

    def _invalidate_user_sessions(self, user_id: int) -> None:
        to_remove = [tok for tok, sess in self._sessions.items() if sess.user_id == user_id]
        for tok in to_remove:
            self._sessions.pop(tok, None)

    def register_user(self, username: str, full_name: str, password: str, role: str = "REPORTER") -> int:
        clean_user = self._validate_username(username)
        clean_name = self._validate_text(full_name, "Imię i nazwisko", 2, 80)
        if role not in ALLOWED_ROLES:
            raise ValidationError("Nieprawidłowa rola użytkownika.")
        try:
            validate_password_strength(password)
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

        conn = self.db.connect()
        try:
            exists = conn.execute("SELECT id FROM users WHERE username = ?", (clean_user,)).fetchone()
            if exists:
                raise ValidationError("Użytkownik o podanym loginie już istnieje.")
            pw_hash = hash_password(password)
            cur = conn.execute(
                "INSERT INTO users (username, full_name, password_hash, role, account_status, failed_attempts, created_at) VALUES (?, ?, ?, ?, 'ACTIVE', 0, ?)",
                (clean_user, clean_name, pw_hash, role, now_utc_iso()),
            )
            conn.commit()
            user_id = int(cur.lastrowid)
        finally:
            self.db.close(conn)

        self.log_event(clean_user, "REGISTER_USER", f"user:{user_id}", "SUCCESS", f"Rola={role}")
        return user_id

    def login(self, username: str, password: str) -> SessionContext:
        if not isinstance(username, str) or not isinstance(password, str) or not username.strip() or not password:
            self.log_event("anonymous", "LOGIN", "session", "DENIED", "Puste dane logowania")
            raise AuthenticationError("Nieprawidłowy login lub hasło.")

        clean_user = username.strip()
        conn = self.db.connect()
        try:
            row = conn.execute("SELECT * FROM users WHERE username = ?", (clean_user,)).fetchone()
            if row is None:
                verify_password(password, hash_password("TicketDesk#Dummy!2026"))
                self.log_event(clean_user, "LOGIN", "session", "DENIED", "Nieznany login")
                raise AuthenticationError("Nieprawidłowy login lub hasło.")

            if row["account_status"] == "LOCKED":
                self.log_event(clean_user, "LOGIN", f"user:{row['id']}", "DENIED", "Konto zablokowane")
                raise AuthenticationError("Konto jest zablokowane. Skontaktuj się z administratorem.")

            if not verify_password(password, row["password_hash"]):
                new_attempts = int(row["failed_attempts"]) + 1
                new_status = "LOCKED" if new_attempts >= self.config.max_login_attempts else "ACTIVE"
                conn.execute(
                    "UPDATE users SET failed_attempts = ?, account_status = ? WHERE id = ?",
                    (new_attempts, new_status, row["id"]),
                )
                conn.commit()
                self.log_event(
                    clean_user,
                    "LOGIN",
                    f"user:{row['id']}",
                    "DENIED",
                    f"Błędne hasło ({new_attempts}/{self.config.max_login_attempts}, status={new_status})",
                )
                if new_status == "LOCKED":
                    raise AuthenticationError("Konto zostało zablokowane po przekroczeniu limitu nieudanych logowań.")
                raise AuthenticationError("Nieprawidłowy login lub hasło.")

            conn.execute("UPDATE users SET failed_attempts = 0 WHERE id = ?", (row["id"],))
            conn.commit()
            user_id = int(row["id"])
            full_name = str(row["full_name"])
            role = str(row["role"])
        finally:
            self.db.close(conn)

        token = secrets.token_urlsafe(32)
        session = SessionContext(
            token=token,
            user_id=user_id,
            username=clean_user,
            full_name=full_name,
            role=role,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=self.config.session_ttl_minutes),
        )
        self._sessions[token] = session
        self.log_event(clean_user, "LOGIN", f"user:{user_id}", "SUCCESS", f"Zalogowano jako {role}")
        return session

    def logout(self, token: str | None) -> None:
        if not token:
            return
        session = self._sessions.pop(token, None)
        if session:
            self.log_event(session.username, "LOGOUT", f"user:{session.user_id}", "SUCCESS", "Wylogowano z aplikacji")

    def require_session(self, token: str | None) -> SessionContext:
        if not token or token not in self._sessions:
            self.log_event("anonymous", "SESSION_CHECK", "session", "DENIED", "Brak aktywnej sesji")
            raise AuthenticationError("Wymagane zalogowanie.")
        session = self._sessions[token]
        if datetime.now(timezone.utc) >= session.expires_at:
            self._sessions.pop(token, None)
            self.log_event(session.username, "SESSION_EXPIRED", f"user:{session.user_id}", "DENIED", "Sesja wygasła")
            raise AuthenticationError("Sesja wygasła. Zaloguj się ponownie.")
        return session

    def require_roles(self, token: str | None, allowed_roles: set[str]) -> SessionContext:
        session = self.require_session(token)
        if session.role not in allowed_roles:
            self.log_event(
                session.username,
                "ROLE_CHECK",
                f"roles:{','.join(sorted(allowed_roles))}",
                "DENIED",
                f"Rola {session.role} nie ma uprawnień",
            )
            raise AuthorizationError("Brak uprawnień do wykonania tej operacji.")
        return session

    def create_ticket(
        self,
        token: str | None,
        title: str,
        description: str,
        category: str,
        priority: str = "MEDIUM",
    ) -> int:
        session = self.require_roles(token, {"REPORTER"})
        clean_title = self._validate_text(title, "Temat zgłoszenia", 4, 120)
        clean_desc = self._validate_text(description, "Opis problemu", 5, 2000)
        if category not in ALLOWED_CATEGORIES:
            raise ValidationError("Nieprawidłowa kategoria zgłoszenia.")
        if priority not in ALLOWED_PRIORITIES:
            raise ValidationError("Nieprawidłowy priorytet zgłoszenia.")

        now = now_utc_iso()
        conn = self.db.connect()
        try:
            cur = conn.execute(
                "INSERT INTO tickets (reporter_id, assignee_id, title, description, category, priority, status, resolution_note, created_at, updated_at) VALUES (?, NULL, ?, ?, ?, ?, 'OPEN', '', ?, ?)",
                (session.user_id, clean_title, clean_desc, category, priority, now, now),
            )
            conn.commit()
            ticket_id = int(cur.lastrowid)
        finally:
            self.db.close(conn)

        self.log_event(
            session.username,
            "CREATE_TICKET",
            f"ticket:{ticket_id}",
            "SUCCESS",
            f"Kategoria={category}, priorytet={priority}",
        )
        return ticket_id

    def list_tickets(
        self,
        token: str | None,
        status_filter: str = "ALL",
        category_filter: str = "ALL",
        query: str = "",
    ) -> list[dict]:
        session = self.require_session(token)

        base_sql = """
            SELECT
                t.id, t.reporter_id, t.assignee_id, t.title, t.description,
                t.category, t.priority, t.status, t.resolution_note,
                t.created_at, t.updated_at,
                rep.full_name AS reporter_name,
                COALESCE(tech.full_name, 'Nieprzypisane') AS assignee_name
            FROM tickets t
            JOIN users rep ON rep.id = t.reporter_id
            LEFT JOIN users tech ON tech.id = t.assignee_id
            WHERE 1=1
        """
        params: list[object] = []

        if session.role == "REPORTER":
            base_sql += " AND t.reporter_id = ?"
            params.append(session.user_id)
        elif session.role == "TECHNICIAN":
            base_sql += " AND (t.assignee_id = ? OR t.assignee_id IS NULL)"
            params.append(session.user_id)

        if status_filter and status_filter != "ALL":
            if status_filter not in ALLOWED_STATUSES:
                raise ValidationError("Nieprawidłowy filtr statusu.")
            base_sql += " AND t.status = ?"
            params.append(status_filter)

        if category_filter and category_filter != "ALL":
            if category_filter not in ALLOWED_CATEGORIES:
                raise ValidationError("Nieprawidłowy filtr kategorii.")
            base_sql += " AND t.category = ?"
            params.append(category_filter)

        clean_q = query.strip().lower()
        if clean_q:
            base_sql += " AND (lower(t.title) LIKE ? OR lower(t.description) LIKE ?)"
            pat = f"%{clean_q}%"
            params.extend([pat, pat])

        base_sql += " ORDER BY t.updated_at DESC, t.id DESC"

        conn = self.db.connect()
        try:
            rows = conn.execute(base_sql, params).fetchall()
            return [dict(r) for r in rows]
        finally:
            self.db.close(conn)

    def _can_access_ticket(self, session: SessionContext, ticket_row) -> bool:
        if session.role == "REPORTER":
            return int(ticket_row["reporter_id"]) == session.user_id
        if session.role == "TECHNICIAN":
            return ticket_row["assignee_id"] is None or int(ticket_row["assignee_id"]) == session.user_id
        if session.role == "ADMIN":
            return True
        return False

    def get_ticket_details(self, token: str | None, ticket_id: int) -> dict:
        session = self.require_session(token)
        if not isinstance(ticket_id, int) or ticket_id <= 0:
            raise ValidationError("Nieprawidłowy identyfikator zgłoszenia.")

        conn = self.db.connect()
        try:
            row = conn.execute(
                """
                SELECT
                    t.*,
                    rep.full_name AS reporter_name,
                    COALESCE(tech.full_name, 'Nieprzypisane') AS assignee_name
                FROM tickets t
                JOIN users rep ON rep.id = t.reporter_id
                LEFT JOIN users tech ON tech.id = t.assignee_id
                WHERE t.id = ?
                """,
                (ticket_id,),
            ).fetchone()
            if row is None:
                raise ValidationError("Zgłoszenie nie istnieje.")

            if not self._can_access_ticket(session, row):
                self.log_event(
                    session.username,
                    "READ_TICKET",
                    f"ticket:{ticket_id}",
                    "DENIED",
                    "Próba odczytu cudzego lub przypisanego innemu technikowi zgłoszenia",
                )
                raise AuthorizationError("Brak dostępu do wskazanego zgłoszenia.")

            comments = conn.execute(
                """
                SELECT c.id, c.ticket_id, u.full_name AS author_name, u.role AS author_role, c.content, c.created_at
                FROM ticket_comments c
                JOIN users u ON u.id = c.author_id
                WHERE c.ticket_id = ?
                ORDER BY c.id ASC
                """,
                (ticket_id,),
            ).fetchall()

            data = dict(row)
            data["comments"] = [dict(c) for c in comments]
            return data
        finally:
            self.db.close(conn)

    def add_comment(self, token: str | None, ticket_id: int, content: str) -> int:
        session = self.require_roles(token, {"REPORTER", "TECHNICIAN"})
        clean_content = self._validate_text(content, "Treść komentarza", 1, 1000)

        conn = self.db.connect()
        try:
            row = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
            if row is None:
                raise ValidationError("Zgłoszenie nie istnieje.")

            if session.role == "REPORTER" and int(row["reporter_id"]) != session.user_id:
                self.log_event(session.username, "ADD_COMMENT", f"ticket:{ticket_id}", "DENIED", "Cudze zgłoszenie")
                raise AuthorizationError("Możesz komentować wyłącznie własne zgłoszenia.")

            if session.role == "TECHNICIAN" and (
                row["assignee_id"] is None or int(row["assignee_id"]) != session.user_id
            ):
                self.log_event(
                    session.username,
                    "ADD_COMMENT",
                    f"ticket:{ticket_id}",
                    "DENIED",
                    "Zgłoszenie nie jest przypisane do tego technika",
                )
                raise AuthorizationError("Najpierw przejmij zgłoszenie, aby dodać komentarz techniczny.")

            if row["status"] == "CLOSED":
                raise BusinessRuleError("Nie można dodawać komentarzy do zamkniętego zgłoszenia (CLOSED).")

            now = now_utc_iso()
            cur = conn.execute(
                "INSERT INTO ticket_comments (ticket_id, author_id, content, created_at) VALUES (?, ?, ?, ?)",
                (ticket_id, session.user_id, clean_content, now),
            )
            conn.execute("UPDATE tickets SET updated_at = ? WHERE id = ?", (now, ticket_id))
            conn.commit()
            comment_id = int(cur.lastrowid)
        finally:
            self.db.close(conn)

        self.log_event(session.username, "ADD_COMMENT", f"ticket:{ticket_id}", "SUCCESS", f"comment:{comment_id}")
        return comment_id

    def claim_and_start_ticket(self, token: str | None, ticket_id: int) -> None:
        session = self.require_roles(token, {"TECHNICIAN"})
        conn = self.db.connect()
        try:
            row = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
            if row is None:
                raise ValidationError("Zgłoszenie nie istnieje.")
            if row["assignee_id"] is not None and int(row["assignee_id"]) != session.user_id:
                self.log_event(
                    session.username,
                    "CLAIM_TICKET",
                    f"ticket:{ticket_id}",
                    "DENIED",
                    "Zgłoszenie przypisane do innego technika",
                )
                raise AuthorizationError("To zgłoszenie jest już przypisane do innego technika.")
            if row["status"] != "OPEN":
                raise BusinessRuleError("Przejąć do realizacji można wyłącznie zgłoszenie w stanie OPEN.")

            now = now_utc_iso()
            conn.execute(
                "UPDATE tickets SET assignee_id = ?, status = 'IN_PROGRESS', updated_at = ? WHERE id = ?",
                (session.user_id, now, ticket_id),
            )
            conn.commit()
        finally:
            self.db.close(conn)

        self.log_event(session.username, "CLAIM_TICKET", f"ticket:{ticket_id}", "SUCCESS", "OPEN -> IN_PROGRESS")

    def resolve_ticket(self, token: str | None, ticket_id: int, resolution_note: str) -> None:
        session = self.require_roles(token, {"TECHNICIAN"})
        clean_note = self._validate_text(resolution_note, "Opis rozwiązania", 5, 1000)

        conn = self.db.connect()
        try:
            row = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
            if row is None:
                raise ValidationError("Zgłoszenie nie istnieje.")
            if row["assignee_id"] is None or int(row["assignee_id"]) != session.user_id:
                self.log_event(
                    session.username,
                    "RESOLVE_TICKET",
                    f"ticket:{ticket_id}",
                    "DENIED",
                    "Próba rozwiązania nieprzypisanego lub cudzego zgłoszenia",
                )
                raise AuthorizationError("Możesz rozwiązać wyłącznie zgłoszenie przypisane do Ciebie.")
            if row["status"] != "IN_PROGRESS":
                raise BusinessRuleError("Rozwiązać można wyłącznie zgłoszenie w stanie IN_PROGRESS.")

            now = now_utc_iso()
            conn.execute(
                "UPDATE tickets SET status = 'RESOLVED', resolution_note = ?, updated_at = ? WHERE id = ?",
                (clean_note, now, ticket_id),
            )
            conn.commit()
        finally:
            self.db.close(conn)

        self.log_event(session.username, "RESOLVE_TICKET", f"ticket:{ticket_id}", "SUCCESS", "IN_PROGRESS -> RESOLVED")

    def close_or_reopen_ticket(self, token: str | None, ticket_id: int, new_status: str) -> None:
        session = self.require_roles(token, {"REPORTER"})
        if new_status not in {"CLOSED", "IN_PROGRESS"}:
            raise ValidationError("Zgłaszający może zmienić status wyłącznie na CLOSED lub IN_PROGRESS.")

        conn = self.db.connect()
        try:
            row = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
            if row is None:
                raise ValidationError("Zgłoszenie nie istnieje.")
            if int(row["reporter_id"]) != session.user_id:
                self.log_event(
                    session.username,
                    "CLOSE_TICKET",
                    f"ticket:{ticket_id}",
                    "DENIED",
                    "Próba zmiany statusu cudzego zgłoszenia",
                )
                raise AuthorizationError("Brak dostępu do wskazanego zgłoszenia.")
            if row["status"] != "RESOLVED":
                raise BusinessRuleError("Zamknąć lub ponownie otworzyć można wyłącznie zgłoszenie w stanie RESOLVED.")

            now = now_utc_iso()
            conn.execute(
                "UPDATE tickets SET status = ?, updated_at = ? WHERE id = ?",
                (new_status, now, ticket_id),
            )
            conn.commit()
        finally:
            self.db.close(conn)

        self.log_event(session.username, "REPORTER_DECISION", f"ticket:{ticket_id}", "SUCCESS", f"RESOLVED -> {new_status}")

    def list_users_admin(self, token: str | None) -> list[dict]:
        self.require_roles(token, {"ADMIN"})
        conn = self.db.connect()
        try:
            rows = conn.execute(
                "SELECT id, username, full_name, role, account_status, failed_attempts, created_at FROM users ORDER BY id ASC"
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            self.db.close(conn)

    def create_user_by_admin(
        self,
        token: str | None,
        username: str,
        full_name: str,
        password: str,
        role: str,
    ) -> int:
        session = self.require_roles(token, {"ADMIN"})
        clean_user = self._validate_username(username)
        clean_name = self._validate_text(full_name, "Imię i nazwisko", 2, 80)
        if role not in ALLOWED_ROLES:
            raise ValidationError("Nieprawidłowa rola użytkownika.")
        try:
            validate_password_strength(password)
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

        conn = self.db.connect()
        try:
            exists = conn.execute("SELECT id FROM users WHERE username = ?", (clean_user,)).fetchone()
            if exists:
                raise ValidationError("Użytkownik o podanym loginie już istnieje.")
            pw_hash = hash_password(password)
            cur = conn.execute(
                "INSERT INTO users (username, full_name, password_hash, role, account_status, failed_attempts, created_at) VALUES (?, ?, ?, ?, 'ACTIVE', 0, ?)",
                (clean_user, clean_name, pw_hash, role, now_utc_iso()),
            )
            conn.commit()
            new_user_id = int(cur.lastrowid)
        finally:
            self.db.close(conn)

        self.log_event(
            session.username,
            "ADMIN_CREATE_USER",
            f"user:{new_user_id}",
            "SUCCESS",
            f"Utworzono konto {clean_user} z rolą {role}",
        )
        return new_user_id

    def change_user_role(self, token: str | None, target_user_id: int, new_role: str) -> None:
        session = self.require_roles(token, {"ADMIN"})
        if new_role not in ALLOWED_ROLES:
            raise ValidationError("Nieprawidłowa rola docelowa.")
        if target_user_id == session.user_id and new_role != "ADMIN":
            self.log_event(
                session.username,
                "CHANGE_USER_ROLE",
                f"user:{target_user_id}",
                "DENIED",
                "Próba odebrania roli ADMIN samemu sobie",
            )
            raise BusinessRuleError("Administrator nie może odebrać roli ADMIN własnemu kontu.")

        conn = self.db.connect()
        try:
            row = conn.execute("SELECT id, username, role FROM users WHERE id = ?", (target_user_id,)).fetchone()
            if row is None:
                raise ValidationError("Wskazany użytkownik nie istnieje.")

            old_role = str(row["role"])
            if old_role == new_role:
                return

            if old_role == "ADMIN" and new_role != "ADMIN":
                admin_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM users WHERE role = 'ADMIN'").fetchone()["cnt"]
                if int(admin_cnt) <= 1:
                    raise BusinessRuleError("W systemie musi pozostać co najmniej jeden administrator.")

            conn.execute("UPDATE users SET role = ? WHERE id = ?", (new_role, target_user_id))
            conn.commit()
        finally:
            self.db.close(conn)

        self._invalidate_user_sessions(target_user_id)
        self.log_event(
            session.username,
            "CHANGE_USER_ROLE",
            f"user:{target_user_id}",
            "SUCCESS",
            f"{row['username']}: {old_role} -> {new_role}",
        )

    def lock_user_account(self, token: str | None, target_user_id: int) -> None:
        session = self.require_roles(token, {"ADMIN"})
        if target_user_id == session.user_id:
            self.log_event(
                session.username,
                "LOCK_ACCOUNT",
                f"user:{target_user_id}",
                "DENIED",
                "Próba zablokowania własnego konta administratora",
            )
            raise BusinessRuleError("Administrator nie może zablokować własnego konta.")

        conn = self.db.connect()
        try:
            row = conn.execute("SELECT id, username, role, account_status FROM users WHERE id = ?", (target_user_id,)).fetchone()
            if row is None:
                raise ValidationError("Wskazane konto nie istnieje.")

            if row["role"] == "ADMIN":
                active_admins = conn.execute(
                    "SELECT COUNT(*) AS cnt FROM users WHERE role = 'ADMIN' AND account_status = 'ACTIVE'"
                ).fetchone()["cnt"]
                if int(active_admins) <= 1:
                    raise BusinessRuleError("Nie można zablokować ostatniego aktywnego administratora.")

            conn.execute("UPDATE users SET account_status = 'LOCKED' WHERE id = ?", (target_user_id,))
            conn.commit()
        finally:
            self.db.close(conn)

        self._invalidate_user_sessions(target_user_id)
        self.log_event(
            session.username,
            "LOCK_ACCOUNT",
            f"user:{target_user_id}",
            "SUCCESS",
            f"Zablokowano konto {row['username']}",
        )

    def unlock_user_account(self, token: str | None, target_user_id: int) -> None:
        session = self.require_roles(token, {"ADMIN"})
        conn = self.db.connect()
        try:
            row = conn.execute("SELECT id, username FROM users WHERE id = ?", (target_user_id,)).fetchone()
            if row is None:
                raise ValidationError("Wskazane konto nie istnieje.")
            conn.execute(
                "UPDATE users SET account_status = 'ACTIVE', failed_attempts = 0 WHERE id = ?",
                (target_user_id,),
            )
            conn.commit()
        finally:
            self.db.close(conn)

        self.log_event(
            session.username,
            "UNLOCK_ACCOUNT",
            f"user:{target_user_id}",
            "SUCCESS",
            f"Odblokowano konto {row['username']}",
        )

    def reset_user_password_by_admin(self, token: str | None, target_user_id: int, new_password: str) -> None:
        session = self.require_roles(token, {"ADMIN"})
        try:
            validate_password_strength(new_password)
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

        conn = self.db.connect()
        try:
            row = conn.execute("SELECT id, username FROM users WHERE id = ?", (target_user_id,)).fetchone()
            if row is None:
                raise ValidationError("Wskazane konto nie istnieje.")
            pw_hash = hash_password(new_password)
            conn.execute(
                "UPDATE users SET password_hash = ?, failed_attempts = 0 WHERE id = ?",
                (pw_hash, target_user_id),
            )
            conn.commit()
        finally:
            self.db.close(conn)

        if target_user_id != session.user_id:
            self._invalidate_user_sessions(target_user_id)

        self.log_event(
            session.username,
            "ADMIN_RESET_PASSWORD",
            f"user:{target_user_id}",
            "SUCCESS",
            f"Zresetowano hasło konta {row['username']}",
        )

    def assign_ticket_to_technician(self, token: str | None, ticket_id: int, technician_id: int) -> None:
        session = self.require_roles(token, {"ADMIN"})
        conn = self.db.connect()
        try:
            ticket = conn.execute("SELECT id, status FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
            if ticket is None:
                raise ValidationError("Zgłoszenie nie istnieje.")
            if ticket["status"] == "CLOSED":
                raise BusinessRuleError("Nie można przypisać technika do zamkniętego zgłoszenia.")

            tech = conn.execute("SELECT id, username, role, account_status FROM users WHERE id = ?", (technician_id,)).fetchone()
            if tech is None or tech["role"] != "TECHNICIAN":
                raise ValidationError("Wskazany użytkownik nie posiada roli TECHNICIAN.")
            if tech["account_status"] != "ACTIVE":
                raise BusinessRuleError("Nie można przypisać zgłoszenia do zablokowanego konta serwisanta.")

            conn.execute(
                "UPDATE tickets SET assignee_id = ?, updated_at = ? WHERE id = ?",
                (technician_id, now_utc_iso(), ticket_id),
            )
            conn.commit()
        finally:
            self.db.close(conn)

        self.log_event(
            session.username,
            "ASSIGN_TICKET",
            f"ticket:{ticket_id}",
            "SUCCESS",
            f"Przypisano do technika {tech['username']}",
        )

    def list_audit_logs(self, token: str | None, limit: int = 150) -> list[dict]:
        session = self.require_roles(token, {"ADMIN"})
        safe_limit = max(1, min(int(limit), 500))
        conn = self.db.connect()
        try:
            rows = conn.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (safe_limit,)).fetchall()
            self.log_event(session.username, "READ_AUDIT_LOGS", "audit_logs", "SUCCESS", f"Pobrano {len(rows)} zdarzeń")
            return [dict(r) for r in rows]
        finally:
            self.db.close(conn)
