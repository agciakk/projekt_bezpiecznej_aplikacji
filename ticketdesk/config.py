import os
from dataclasses import dataclass


@dataclass(frozen=True)
class AppConfig:
    db_path: str = os.getenv("TICKETDESK_DB_PATH", "ticketdesk.db")
    session_ttl_minutes: int = int(os.getenv("TICKETDESK_SESSION_TTL_MINUTES", "30"))
    max_login_attempts: int = int(os.getenv("TICKETDESK_MAX_LOGIN_ATTEMPTS", "5"))
