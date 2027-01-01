"""Checks that run before a route: the session token and the rate limits."""

import time
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, Path, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.api.examples import SESSION_ID
from app.errors import NotSignedIn, RateLimited
from app.services.accounts import AccountService
from app.services.session_service import SessionService


class RateLimiter:
    """Allows a number of events per client in a sliding time window. Kept in memory, for one server."""

    def __init__(self, limit: int, seconds: int) -> None:
        """Allow `limit` events in any `seconds` long window."""
        self.limit, self.seconds = limit, seconds
        self.events: dict[str, deque[float]] = defaultdict(deque)
        self.cleaned = time.monotonic()

    def check(self, client: str) -> None:
        """Count one event, or raise RateLimited."""
        now = time.monotonic()
        if now - self.cleaned > self.seconds:  # forget visitors who have left, so the memory does not fill up
            self.events = defaultdict(deque, {name: times for name, times in self.events.items() if times and now - times[-1] <= self.seconds})
            self.cleaned = now
        times = self.events[client]
        while times and now - times[0] > self.seconds:
            times.popleft()  # forget events that are outside the window
        if len(times) >= self.limit:
            raise RateLimited("Too many requests. Please wait a minute and try again.")
        times.append(now)


def client_address(request: Request) -> str:
    """The visitor's address, for the rate limits.

    Render stands behind Cloudflare, which writes this header itself. X-Forwarded-For starts with whatever
    the visitor sent, so a false address there would get around every limit.
    """
    return request.headers.get("cf-connecting-ip") or (request.client.host if request.client else "unknown")


def get_service(request: Request) -> SessionService:
    """The service is created once, when the app starts."""
    return request.app.state.service


Service = Annotated[SessionService, Depends(get_service)]


def get_accounts(request: Request) -> AccountService:
    """Created once too, when the app starts."""
    return request.app.state.accounts


Accounts = Annotated[AccountService, Depends(get_accounts)]
_bearer = HTTPBearer(auto_error=False, description="The access_token from POST /account or POST /account/login. Guests leave it out.")


def user_or_guest(accounts: Accounts, login: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]) -> str:
    """Return the id of the signed-in user, or an empty string for a guest. A false token gives 401."""
    return accounts.user_id(login.credentials) if login else ""


UserOrGuest = Annotated[str, Depends(user_or_guest)]


def signed_in_user(user_id: UserOrGuest) -> str:
    """For routes that only make sense with an account."""
    if not user_id:
        raise NotSignedIn("Please sign in first.")
    return user_id


SignedInUser = Annotated[str, Depends(signed_in_user)]


@dataclass
class OpenSession:
    """A session that this request may use."""

    id: str
    path: str


async def open_session(
    session_id: Annotated[str, Path(description="The id returned when the session was created.", examples=[SESSION_ID])],
    service: Service,
    user_id: UserOrGuest,
    x_session_token: Annotated[str, Header(description="For a guest: the token returned when the session was created.")] = "",
) -> OpenSession:
    """Users cannot read each other's CVs: each one opens only for its owner's login or, for a guest, its own token."""
    return OpenSession(session_id, await service.authorize(session_id, x_session_token, user_id))


Session = Annotated[OpenSession, Depends(open_session)]
