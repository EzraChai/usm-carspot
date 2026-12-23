import base64
import hashlib
import hmac
import os
import secrets
import threading
import time

from fastapi import HTTPException, Request

SESSION_COOKIE_NAME = "carspot_admin_session"
SESSION_MAX_AGE_SECONDS = 8 * 60 * 60
PASSWORD_HASH_ITERATIONS = 600_000


def hash_password(password: str) -> str:
    if len(password) < 12:
        raise ValueError("Admin password must be at least 12 characters")
    if len(password) > 1024:
        raise ValueError("Admin password must be 1024 characters or fewer")

    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PASSWORD_HASH_ITERATIONS,
    )
    encoded_salt = base64.urlsafe_b64encode(salt).decode("ascii").rstrip("=")
    encoded_digest = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    return (
        f"pbkdf2_sha256${PASSWORD_HASH_ITERATIONS}"
        f"${encoded_salt}${encoded_digest}"
    )


def verify_password(password: str, stored_hash: str | None) -> bool:
    if not stored_hash:
        return False

    try:
        algorithm, iteration_value, encoded_salt, encoded_digest = stored_hash.split("$")
        iterations = int(iteration_value)
        if (
            algorithm != "pbkdf2_sha256"
            or not 100_000 <= iterations <= 2_000_000
        ):
            return False

        salt_padding = "=" * (-len(encoded_salt) % 4)
        digest_padding = "=" * (-len(encoded_digest) % 4)
        salt = base64.b64decode(
            encoded_salt + salt_padding,
            altchars=b"-_",
            validate=True,
        )
        expected_digest = base64.b64decode(
            encoded_digest + digest_padding,
            altchars=b"-_",
            validate=True,
        )
    except (ValueError, TypeError):
        return False

    actual_digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
    )
    return hmac.compare_digest(actual_digest, expected_digest)


def allowed_admin_origins() -> set[str]:
    configured = os.getenv(
        "ADMIN_ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    )
    return {
        origin.strip().rstrip("/")
        for origin in configured.split(",")
        if origin.strip()
    }


def session_cookie_name() -> str:
    if session_cookie_secure():
        return f"__Host-{SESSION_COOKIE_NAME}"
    return SESSION_COOKIE_NAME


class AdminSessionStore:
    def __init__(self):
        self._sessions: dict[str, tuple[str, float]] = {}
        self._lock = threading.Lock()

    def create(self, email: str) -> str:
        token = secrets.token_urlsafe(32)
        expires_at = time.monotonic() + SESSION_MAX_AGE_SECONDS

        with self._lock:
            self._remove_expired(time.monotonic())
            self._sessions[token] = (email, expires_at)

        return token

    def get_email(self, token: str) -> str | None:
        now = time.monotonic()

        with self._lock:
            session = self._sessions.get(token)
            if session is None:
                return None

            email, expires_at = session
            if expires_at <= now:
                del self._sessions[token]
                return None

            return email

    def delete(self, token: str) -> None:
        with self._lock:
            self._sessions.pop(token, None)

    def clear(self) -> None:
        with self._lock:
            self._sessions.clear()

    def _remove_expired(self, now: float) -> None:
        expired = [
            token
            for token, (_, expires_at) in self._sessions.items()
            if expires_at <= now
        ]
        for token in expired:
            del self._sessions[token]


sessions = AdminSessionStore()


def session_cookie_secure() -> bool:
    return os.getenv("ADMIN_SESSION_COOKIE_SECURE", "true").strip().lower() not in {
        "0",
        "false",
        "no",
    }


def require_admin_session(request: Request) -> str:
    require_admin_origin(request)

    token = request.cookies.get(session_cookie_name())
    email = sessions.get_email(token) if token else None
    if email is None:
        raise HTTPException(status_code=401, detail="Authentication required")

    return email


def require_admin_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin is not None and origin.rstrip("/") not in allowed_admin_origins():
        raise HTTPException(status_code=403, detail="Origin not allowed")
