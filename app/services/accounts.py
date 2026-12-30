"""Accounts: signing up, signing in and the signed token (JWT) that proves who is asking."""

import asyncio
import base64
import hashlib
import hmac
import logging
import re
import secrets
import time

import jwt

from app.config import Settings
from app.errors import BadInput, NotSignedIn, WrongStage
from app.schemas import Account, SavedSession, SignedIn
from app.storage.store import Store

log = logging.getLogger("cv_builder")

# scrypt is slow and needs 16 MB for each guess, so a stolen database is expensive to attack.
# These numbers are one of the settings OWASP recommends. They fit into the free server's memory.
_N, _R, _P = 2**14, 8, 5
_ALGORITHM = "HS256"


def _derive(password: str, salt: bytes) -> bytes:
    """Turn a password into 32 bytes that cannot be turned back."""
    return hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, maxmem=64 * 1024 * 1024, dklen=32)


def hash_password(password: str) -> str:
    """Return a hash with its own random salt, so equal passwords look different in the database."""
    salt = secrets.token_bytes(16)
    return "$".join(base64.b64encode(part).decode() for part in (salt, _derive(password, salt)))


def password_matches(password: str, stored: str) -> bool:
    """Compare in constant time."""
    salt, expected = (base64.b64decode(part) for part in stored.split("$"))
    return hmac.compare_digest(_derive(password, salt), expected)


_NOBODY = hash_password(secrets.token_hex(16))  # checked when the email is unknown, so both cases take equally long


def clean_email(email: str) -> str:
    """Return the email in small letters, or raise BadInput if it cannot be one."""
    email = email.strip().lower()
    if len(email) > 254 or not re.fullmatch(r"[^\s@<>\"]+@[^\s@<>\"]+\.[^\s@<>\".]+", email):
        raise BadInput("Enter a full email address, such as name@example.com.", code="bad_email")
    return email


class AccountService:
    """Everything about accounts except the CVs themselves."""

    def __init__(self, settings: Settings, store: Store) -> None:
        """Read the secret that signs the tokens."""
        self.settings, self.store = settings, store
        if settings.jwt_secret and len(settings.jwt_secret) < 32:
            raise ValueError("JWT_SECRET must have at least 32 characters")
        if not settings.jwt_secret:
            log.warning("JWT_SECRET is not set, so everyone is signed out when the server restarts")
        self.secret = settings.jwt_secret or secrets.token_hex(32)

    def _sign(self, user_id: str, email: str) -> SignedIn:
        """Make the token that every later request sends."""
        now = int(time.time())
        claims = {"sub": user_id, "iat": now, "exp": now + self.settings.login_days * 86400}
        return SignedIn(email=email, access_token=jwt.encode(claims, self.secret, algorithm=_ALGORITHM))

    def user_id(self, token: str) -> str:
        """Return the account behind a token, or raise NotSignedIn if it is false or out of date."""
        try:
            return jwt.decode(token, self.secret, algorithms=[_ALGORITHM], options={"require": ["sub", "iat", "exp"]})["sub"]
        except jwt.InvalidTokenError:
            raise NotSignedIn("Your sign-in has ended. Please sign in again.") from None

    async def sign_up(self, email: str, password: str) -> SignedIn:
        """Create an account and sign in."""
        email = clean_email(email)
        if password.strip().lower() == email:
            raise BadInput("Choose a password that is not your email address.", code="weak_password")
        user_id = secrets.token_urlsafe(12)
        if not await self.store.add_user(user_id, email, await asyncio.to_thread(hash_password, password)):
            raise WrongStage("There is already an account with this email. Sign in instead.", code="email_taken")
        return self._sign(user_id, email)

    async def sign_in(self, email: str, password: str) -> SignedIn:
        """Check the password. A wrong email and a wrong password look the same from outside."""
        email = email.strip().lower()
        user = await self.store.find_user(email)
        correct = await asyncio.to_thread(password_matches, password, user[1] if user else _NOBODY)
        if not user or not correct:
            raise NotSignedIn("The email or the password is wrong.", code="wrong_login")
        return self._sign(user[0], email)

    async def account(self, user_id: str) -> Account:
        """Return the account, which may have been deleted since the token was made."""
        email = await self.store.user_email(user_id)
        if email is None:
            raise NotSignedIn("This account no longer exists.")
        return Account(email=email)

    async def sessions(self, user_id: str) -> list[SavedSession]:
        """The user's own CVs, newest first."""
        rows = await self.store.sessions_of(user_id)
        return [SavedSession(session_id=i, path=path, title=title, created_at=int(created), expires_at=int(expires)) for i, path, title, created, expires in rows]
