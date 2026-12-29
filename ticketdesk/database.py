import sqlite3
from pathlib import Path
from ticketdesk.security import hash_password, now_utc_iso

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE CHECK(length(username) BETWEEN 3 AND 40),
    full_name TEXT NOT NULL CHECK(length(full_name) BETWEEN 2 AND 80),
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('REPORTER', 'TECHNICIAN', 'ADMIN')),
    account_status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK(account_status IN ('ACTIVE', 'LOCKED')),
    failed_attempts INTEGER NOT NULL DEFAULT 0 CHECK(failed_attempts >= 0),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reporter_id INTEGER NOT NULL,
    assignee_id INTEGER,
    title TEXT NOT NULL CHECK(length(title) BETWEEN 4 AND 120),
    description TEXT NOT NULL CHECK(length(description) BETWEEN 5 AND 2000),
    category TEXT NOT NULL CHECK(category IN ('HARDWARE', 'SOFTWARE', 'NETWORK', 'ACCESS')),
    priority TEXT NOT NULL DEFAULT 'MEDIUM' CHECK(priority IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
    status TEXT NOT NULL DEFAULT 'OPEN' CHECK(status IN ('OPEN', 'IN_PROGRESS', 'RESOLVED', 'CLOSED')),
    resolution_note TEXT NOT NULL DEFAULT '' CHECK(length(resolution_note) <= 1000),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (reporter_id) REFERENCES users(id) ON DELETE RESTRICT,
    FOREIGN KEY (assignee_id) REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS ticket_comments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id INTEGER NOT NULL,
    author_id INTEGER NOT NULL,
    content TEXT NOT NULL CHECK(length(content) BETWEEN 1 AND 1000),
    created_at TEXT NOT NULL,
    FOREIGN KEY (ticket_id) REFERENCES tickets(id) ON DELETE CASCADE,
    FOREIGN KEY (author_id) REFERENCES users(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    actor_username TEXT NOT NULL,
    action TEXT NOT NULL,
    resource TEXT NOT NULL,
    outcome TEXT NOT NULL CHECK(outcome IN ('SUCCESS', 'DENIED', 'ERROR')),
    details TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_tickets_reporter ON tickets(reporter_id);
CREATE INDEX IF NOT EXISTS idx_tickets_assignee ON tickets(assignee_id);
CREATE INDEX IF NOT EXISTS idx_comments_ticket ON ticket_comments(ticket_id);
"""


class Database:
    def __init__(self, db_path: str):
        self.db_path = db_path
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._shared_conn: sqlite3.Connection | None = None
        if db_path == ":memory:":
            self._shared_conn = sqlite3.connect(":memory:")
            self._shared_conn.row_factory = sqlite3.Row
            self._shared_conn.execute("PRAGMA foreign_keys = ON;")

    def connect(self) -> sqlite3.Connection:
        if self._shared_conn is not None:
            return self._shared_conn
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def close(self, conn: sqlite3.Connection) -> None:
        if self._shared_conn is None:
            conn.close()

    def init_schema(self) -> None:
        conn = self.connect()
        try:
            conn.executescript(SCHEMA_SQL)
            conn.commit()
        finally:
            self.close(conn)

    def seed_demo_data(self) -> None:
        """Tworzy konta startowe: anna (ADMIN), marek (TECHNICIAN), ola (REPORTER), oskar (REPORTER)."""
        conn = self.connect()
        try:
            existing = conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()["cnt"]
            if existing > 0:
                return

            now = now_utc_iso()
            users = [
                ("anna", "Anna Kot", hash_password("Haslo1234!"), "ADMIN", "ACTIVE", 0, now),
                ("marek", "Marek Kowal", hash_password("Haslo1234!"), "TECHNICIAN", "ACTIVE", 0, now),
                ("ola", "Aleksandra Nowak", hash_password("Haslo1234!"), "REPORTER", "ACTIVE", 0, now),
                ("oskar", "Oskar Sosna", hash_password("Haslo1234!"), "REPORTER", "ACTIVE", 0, now),
            ]
            conn.executemany(
                "INSERT INTO users (username, full_name, password_hash, role, account_status, failed_attempts, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                users,
            )

            ola_id = conn.execute("SELECT id FROM users WHERE username = ?", ("ola",)).fetchone()["id"]
            oskar_id = conn.execute("SELECT id FROM users WHERE username = ?", ("oskar",)).fetchone()["id"]
            marek_id = conn.execute("SELECT id FROM users WHERE username = ?", ("marek",)).fetchone()["id"]

            tickets = [
                (
                    ola_id,
                    marek_id,
                    "Brak dostępu do repozytorium Git po zmianie hasła",
                    "Po porannym resecie hasła domenowego otrzymuję błąd 403 przy próbie wypchnięcia zmian.",
                    "ACCESS",
                    "HIGH",
                    "IN_PROGRESS",
                    "",
                    now,
                    now,
                ),
                (
                    oskar_id,
                    None,
                    "Migający zewnętrzny monitor na stanowisku B-14",
                    "Monitor podłączony przez HDMI traci obraz co kilka minut podczas pracy.",
                    "HARDWARE",
                    "MEDIUM",
                    "OPEN",
                    "",
                    now,
                    now,
                ),
            ]
            conn.executemany(
                "INSERT INTO tickets (reporter_id, assignee_id, title, description, category, priority, status, resolution_note, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                tickets,
            )

            t1_id = conn.execute(
                "SELECT id FROM tickets WHERE reporter_id = ? AND status = 'IN_PROGRESS'",
                (ola_id,),
            ).fetchone()["id"]
            conn.execute(
                "INSERT INTO ticket_comments (ticket_id, author_id, content, created_at) VALUES (?, ?, ?, ?)",
                (t1_id, ola_id, "Problem występuje na laptopie służbowym.", now),
            )
            conn.execute(
                "INSERT INTO ticket_comments (ticket_id, author_id, content, created_at) VALUES (?, ?, ?, ?)",
                (t1_id, marek_id, "Przyjąłem zgłoszenie. Sprawdzam synchronizację tokenów dostępowych.", now),
            )

            conn.execute(
                "INSERT INTO audit_logs (timestamp, actor_username, action, resource, outcome, details) VALUES (?, 'system', 'INIT_HELPDESK', 'database', 'SUCCESS', 'Zainicjalizowano bazę TicketDesk z kontami startowymi')",
                (now,),
            )
            conn.commit()
        finally:
            self.close(conn)
