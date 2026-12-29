import hashlib
import hmac
import re
import secrets
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

PBKDF2_ITERATIONS = 310_000
WARSAW_TZ = ZoneInfo("Europe/Warsaw")
ALLOWED_ROLES = {"REPORTER", "TECHNICIAN", "ADMIN"}
ALLOWED_CATEGORIES = {"HARDWARE", "SOFTWARE", "NETWORK", "ACCESS"}
ALLOWED_PRIORITIES = {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
ALLOWED_STATUSES = {"OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED"}


def now_utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def format_warsaw_timestamp(iso_str: str) -> str:
    """Konwertuje znacznik czasu ISO (UTC) na strefę Europe/Warsaw w formacie DD.MM.YYYY HH:MM:SS."""
    if not iso_str:
        return ""
    try:
        dt = datetime.fromisoformat(iso_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        dt_waw = dt.astimezone(WARSAW_TZ)
        return dt_waw.strftime("%d.%m.%Y %H:%M:%S")
    except (ValueError, TypeError):
        return str(iso_str)


def hash_password(password: str, salt: bytes | None = None) -> str:
    if salt is None:
        salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algorithm, iterations_str, salt_hex, hash_hex = stored_hash.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iterations_str)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
    except (ValueError, TypeError):
        return False

    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(actual, expected)


def validate_password_strength(password: str) -> None:
    if not isinstance(password, str) or len(password) < 10 or len(password) > 128:
        raise ValueError("Hasło musi mieć od 10 do 128 znaków.")
    if not re.search(r"[A-Z]", password):
        raise ValueError("Hasło musi zawierać co najmniej jedną wielką literę.")
    if not re.search(r"[a-z]", password):
        raise ValueError("Hasło musi zawierać co najmniej jedną małą literę.")
    if not re.search(r"[0-9]", password):
        raise ValueError("Hasło musi zawierać co najmniej jedną cyfrę.")
    if not re.search(r"[^A-Za-z0-9]", password):
        raise ValueError("Hasło musi zawierać co najmniej jeden znak specjalny.")


def sanitize_for_log(text: str, max_len: int = 160) -> str:
    cleaned = re.sub(r"[\r\n\t]+", " ", str(text))
    cleaned = re.sub(r"[\x00-\x1f\x7f]", "", cleaned)
    return cleaned[:max_len]
