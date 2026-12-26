"""Checks that run before a route: the session token and the rate limits."""

import time
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, Path, Request

from app.api.examples import SESSION_ID
from app.errors import RateLimited
from app.services.session_service import SessionService


class RateLimiter:
    """Allows a number of events per client in a sliding time window. Kept in memory, for one server."""

    def __init__(self, limit: int, seconds: int) -> None:
        """Allow `limit` events in any `seconds` long window."""
        self.limit, self.seconds = limit, seconds
        self.events: dict[str, deque[float]] = defaultdict(deque)

    def check(self, client: str) -> None:
        """Count one event, or raise RateLimited."""
        now, times = time.monotonic(), self.events[client]
        while times and now - times[0] > self.seconds:
            times.popleft()  # forget events that are outside the window
        if len(times) >= self.limit:
            raise RateLimited("Too many requests. Please wait a minute and try again.")
        times.append(now)


def get_service(request: Request) -> SessionService:
    """The service is created once, when the app starts."""
    return request.app.state.service


Service = Annotated[SessionService, Depends(get_service)]


@dataclass
class OpenSession:
    """A session that this request may use."""

    id: str
    path: str


async def open_session(
    session_id: Annotated[str, Path(description="The id returned when the session was created.", examples=[SESSION_ID])],
    service: Service,
    x_session_token: Annotated[str, Header(description="The token returned when the session was created.")] = "",
) -> OpenSession:
    """Only the browser that created a session has its token, so users cannot read each other's CVs."""
    return OpenSession(session_id, await service.authorize(session_id, x_session_token))


Session = Annotated[OpenSession, Depends(open_session)]
