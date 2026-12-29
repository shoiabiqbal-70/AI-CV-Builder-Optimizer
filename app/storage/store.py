"""A small store for session records and agent metrics. Works with SQLite and Postgres.

The interview itself is saved by LangGraph's checkpointer. No CV text is stored here. The optional
photo is: in the checkpointer it would be copied again at every step.
"""

import asyncio
import logging
import secrets
import sqlite3
import time
from pathlib import Path
from typing import TYPE_CHECKING

from app.config import Settings
from app.errors import ServiceUnavailable
from app.observability.tracing import Trace

if TYPE_CHECKING:
    import psycopg

log = logging.getLogger("cv_builder")

_TABLES = [
    "CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, token_hash TEXT NOT NULL, path TEXT NOT NULL, expires_at DOUBLE PRECISION NOT NULL)",
    """CREATE TABLE IF NOT EXISTS agent_steps (
        session_id TEXT, path TEXT, agent TEXT, latency_ms INTEGER, input_tokens INTEGER,
        output_tokens INTEGER, cost DOUBLE PRECISION, error TEXT, created_at DOUBLE PRECISION)""",
    "CREATE TABLE IF NOT EXISTS photos (session_id TEXT PRIMARY KEY, image BYTEA NOT NULL)",  # SQLite accepts this type name too
    "CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, created_at DOUBLE PRECISION NOT NULL)",
    # A table of its own, so a database that already has sessions needs no change. No row means a guest's session.
    "CREATE TABLE IF NOT EXISTS session_owners (session_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, title TEXT NOT NULL, created_at DOUBLE PRECISION NOT NULL)",
]


class Store:
    """Runs short SQL statements in a worker thread, so they never block other requests."""

    def __init__(self, settings: Settings) -> None:
        """Use Postgres when a database address is set, and a local SQLite file otherwise."""
        self.settings, self.url, self.path = settings, settings.database_url, settings.sqlite_path

    def _connect(self) -> "sqlite3.Connection | psycopg.Connection":
        """Open a new connection. Neon closes idle ones, so keeping one open would fail later."""
        if self.url:
            return self._connect_postgres()
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        return sqlite3.connect(self.path, timeout=10)

    def _connect_postgres(self) -> "psycopg.Connection":
        """Connect with a time limit and try again if it fails. Nothing has run yet, so repeating is safe."""
        import psycopg  # only needed online

        for attempt in range(self.settings.database_max_retries + 1):
            if attempt:
                time.sleep(attempt)  # 1 second, then 2. This runs in a worker thread, so nobody else waits.
            try:
                connection = psycopg.connect(self.url, connect_timeout=self.settings.database_connect_timeout_seconds)
                # The number comes from our own settings, never from a user. Postgres allows no parameter here.
                connection.execute(f"SET LOCAL statement_timeout = '{self.settings.database_query_timeout_seconds:d}s'")
                return connection
            except psycopg.OperationalError as error:
                log.warning("database connection failed: %s", type(error).__name__)  # the message could name the server
        raise ServiceUnavailable("The database is not answering. Your progress is saved, so please try again.", code="storage_unavailable")

    def _run(self, statements: list[tuple[str, tuple]]) -> list[tuple]:
        """Run statements in one transaction and return the rows of the last one."""
        connection = self._connect()
        try:
            rows: list[tuple] = []
            for sql, values in statements:
                # SQLite marks values with "?", Postgres with "%s". Values are never pasted into the SQL.
                cursor = connection.execute(sql.replace("?", "%s") if self.url else sql, values)
                rows = cursor.fetchall() if cursor.description else []
            connection.commit()
            return rows
        finally:
            connection.close()

    async def _execute(self, *statements: tuple[str, tuple]) -> list[tuple]:
        """Run statements in a worker thread, so the server can answer other requests."""
        return await asyncio.to_thread(self._run, list(statements))

    async def setup(self) -> None:
        """Create the tables on first start."""
        await self._execute(*[(sql, ()) for sql in _TABLES])

    async def add_session(self, session_id: str, token_hash: str, path: str, ttl_hours: int) -> None:
        """Record a new session."""
        values = (session_id, token_hash, path, time.time() + ttl_hours * 3600)
        await self._execute(("INSERT INTO sessions (id, token_hash, path, expires_at) VALUES (?, ?, ?, ?)", values))

    async def get_session(self, session_id: str) -> tuple[str, str, str | None] | None:
        """Return (token hash, path, owner's id or None) for a session that has not expired."""
        sql = "SELECT s.token_hash, s.path, o.user_id FROM sessions s LEFT JOIN session_owners o ON o.session_id = s.id WHERE s.id = ? AND s.expires_at > ?"
        rows = await self._execute((sql, (session_id, time.time())))
        return rows[0] if rows else None

    async def delete_session(self, session_id: str) -> None:
        """Forget a session. Its metrics stay together under a new random name, which nobody can link to the session."""
        nameless = f"deleted-{secrets.token_hex(8)}"
        await self._execute(
            ("DELETE FROM sessions WHERE id = ?", (session_id,)),
            ("DELETE FROM photos WHERE session_id = ?", (session_id,)),
            ("DELETE FROM session_owners WHERE session_id = ?", (session_id,)),
            ("UPDATE agent_steps SET session_id = ? WHERE session_id = ?", (nameless, session_id)),
        )

    # ------------------------------------------------------------ accounts

    async def add_user(self, user_id: str, email: str, password_hash: str) -> bool:
        """Record a new account. Returns False if the email is taken, even when two requests arrive together."""
        sql = "INSERT INTO users (id, email, password_hash, created_at) VALUES (?, ?, ?, ?) ON CONFLICT (email) DO NOTHING RETURNING id"
        return bool(await self._execute((sql, (user_id, email, password_hash, time.time()))))

    async def find_user(self, email: str) -> tuple[str, str] | None:
        """Return (id, password hash) for an email."""
        rows = await self._execute(("SELECT id, password_hash FROM users WHERE email = ?", (email,)))
        return rows[0] if rows else None

    async def user_email(self, user_id: str) -> str | None:
        """Return the email of an account that still exists."""
        rows = await self._execute(("SELECT email FROM users WHERE id = ?", (user_id,)))
        return rows[0][0] if rows else None

    async def delete_user(self, user_id: str) -> None:
        """Forget the account. Its sessions are deleted first, by the session service."""
        await self._execute(("DELETE FROM users WHERE id = ?", (user_id,)))

    async def own_session(self, session_id: str, user_id: str, title: str, ttl_hours: int) -> None:
        """Give a session to an account and keep it longer. The first owner stays the owner."""
        now = time.time()
        await self._execute(
            ("INSERT INTO session_owners (session_id, user_id, title, created_at) VALUES (?, ?, ?, ?) ON CONFLICT (session_id) DO NOTHING", (session_id, user_id, title, now)),
            ("UPDATE sessions SET expires_at = ? WHERE id = ?", (now + ttl_hours * 3600, session_id)),
        )

    async def sessions_of(self, user_id: str) -> list[tuple]:
        """List an account's sessions that have not expired, newest first."""
        sql = """SELECT s.id, s.path, o.title, o.created_at, s.expires_at FROM session_owners o JOIN sessions s ON s.id = o.session_id
                 WHERE o.user_id = ? AND s.expires_at > ? ORDER BY o.created_at DESC"""
        return await self._execute((sql, (user_id, time.time())))

    # ------------------------------------------------------------ photos

    async def save_photo(self, session_id: str, image: bytes) -> None:
        """Save the photo for a session, replacing any earlier one."""
        await self._execute(("DELETE FROM photos WHERE session_id = ?", (session_id,)), ("INSERT INTO photos (session_id, image) VALUES (?, ?)", (session_id, image)))

    async def get_photo(self, session_id: str) -> bytes | None:
        """Return the photo as JPEG bytes, if there is one."""
        rows = await self._execute(("SELECT image FROM photos WHERE session_id = ?", (session_id,)))
        return bytes(rows[0][0]) if rows else None

    async def delete_photo(self, session_id: str) -> None:
        """Remove the photo and keep the session."""
        await self._execute(("DELETE FROM photos WHERE session_id = ?", (session_id,)))

    async def expired_sessions(self) -> list[str]:
        """List the sessions that are past their time limit."""
        return [row[0] for row in await self._execute(("SELECT id FROM sessions WHERE expires_at <= ?", (time.time(),)))]

    async def add_steps(self, trace: Trace) -> None:
        """Save the numbers for each agent step."""
        sql = "INSERT INTO agent_steps VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)"
        rows = [(trace.session_id, trace.path, s.agent, s.latency_ms, s.input_tokens, s.output_tokens, s.cost, s.error, s.started) for s in trace.steps]
        if rows:
            await self._execute(*[(sql, row) for row in rows])

    async def steps(self) -> list[tuple]:
        """Return the latest 20,000 steps for the metrics report."""
        columns = "session_id, path, agent, latency_ms, input_tokens, output_tokens, cost, error"
        return await self._execute((f"SELECT {columns} FROM agent_steps ORDER BY created_at DESC LIMIT 20000", ()))
