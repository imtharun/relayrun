# built-in
import hashlib
import hmac
import ipaddress
import secrets
import socket
import uuid
from dataclasses import dataclass
from urllib.parse import urlsplit

# third-party
from cryptography.fernet import Fernet, InvalidToken
from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

# local
from relayrun.core.config import Settings
from relayrun.core.database import get_session
from relayrun.core.models import ApiKey, Organisation, User

LOCAL_ORGANISATION_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
LOCAL_USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000002")


@dataclass(frozen=True)
class AuthContext:
    organisation_id: uuid.UUID
    user_id: uuid.UUID


def hash_api_key(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def encrypt_value(value: str, settings: Settings) -> str:
    return (
        Fernet(settings.encryption_key.get_secret_value().encode())
        .encrypt(value.encode())
        .decode()
    )


def decrypt_value(value: str, settings: Settings) -> str:
    try:
        return (
            Fernet(settings.encryption_key.get_secret_value().encode())
            .decrypt(value.encode())
            .decode()
        )
    except InvalidToken as exc:
        raise RuntimeError(
            "Encrypted value cannot be decrypted with the configured key"
        ) from exc


def verify_webhook_signature(body: bytes, secret: str, signature: str | None) -> bool:
    if signature is None or not signature.startswith("sha256="):
        return False
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature.removeprefix("sha256="), expected)


def generate_api_key() -> str:
    return f"rr_{secrets.token_urlsafe(32)}"


def _ensure_local_identity(
    session: Session, settings: Settings, supplied_key: str
) -> AuthContext | None:
    if settings.environment == "production" or not secrets.compare_digest(
        supplied_key, settings.bootstrap_api_key.get_secret_value()
    ):
        return None
    organisation = session.get(Organisation, LOCAL_ORGANISATION_ID)
    if organisation is None:
        organisation = Organisation(id=LOCAL_ORGANISATION_ID, name="Local RelayRun")
        session.add(organisation)
    user = session.get(User, LOCAL_USER_ID)
    if user is None:
        user = User(
            id=LOCAL_USER_ID,
            organisation_id=LOCAL_ORGANISATION_ID,
            email="local@relayrun.dev",
        )
        session.add(user)
    session.commit()
    return AuthContext(LOCAL_ORGANISATION_ID, LOCAL_USER_ID)


def require_api_key(
    request: Request,
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    session: Session = Depends(get_session),
) -> AuthContext:
    if not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing API key"
        )
    key = session.scalar(
        select(ApiKey).where(
            ApiKey.key_hash == hash_api_key(x_api_key), ApiKey.revoked_at.is_(None)
        )
    )
    if key is not None:
        return AuthContext(key.organisation_id, key.user_id)
    local = _ensure_local_identity(session, get_settings(request), x_api_key)
    if local is not None:
        return local
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key"
    )


def validate_public_http_url(url: str) -> None:
    parsed = urlsplit(url)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username
        or parsed.password
    ):
        raise ValueError("URL must be an unauthenticated HTTP or HTTPS URL")
    try:
        addresses = {
            item[4][0]
            for item in socket.getaddrinfo(
                parsed.hostname, parsed.port or 443, type=socket.SOCK_STREAM
            )
        }
    except socket.gaierror as exc:
        raise ValueError("URL hostname cannot be resolved") from exc
    for address in addresses:
        ip = ipaddress.ip_address(address)
        if not ip.is_global:
            raise ValueError("URL resolves to a non-public network address")
