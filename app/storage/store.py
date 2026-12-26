"""A small store for session records and agent metrics. Works with SQLite and Postgres.

The interview itself is saved by LangGraph's checkpointer. No CV text is stored here. The optional
photo is: in the checkpointer it would be copied again at every step.
"""

import asyncio
import sqlite3
import time
from pathlib import Path

from app.config import Settings
from app.observability.tracing import Trace

_TABLES = [
    "CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, token_hash TEXT NOT NULL, path TEXT NOT NULL, expires_at DOUBLE PRECISION NOT NULL)",
    """CREATE TABLE IF NOT EXISTS agent_steps (
        session_id TEXT, path TEXT, agent TEXT, latency_ms INTEGER, input_tokens INTEGER,
        output_tokens INTEGER, cost DOUBLE PRECISION, error TEXT, created_at DOUBLE PRECISION)""",
    "CREATE TABLE IF NOT EXISTS photos (session_id TEXT PRIMARY KEY, image BYTEA NOT NULL)",  # SQLite accepts this type name too
]


class Store:
    """Runs short SQL statements in a worker thread, so they never block other requests."""

    def __init__(self, settings: Settings):
        """Use Postgres when a database address is set, and a local SQLite file otherwise."""
        self.url, self.path = settings.database_url, settings.sqlite_path

    def _connect(self):
        """Open a new connection. Neon closes idle ones, so keeping one open would fail later."""
        if self.url:
            import psycopg  # only needed online

            return psycopg.connect(self.url)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        return sqlite3.connect(self.path, timeout=10)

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

    async def get_session(self, session_id: str) -> tuple[str, str] | None:
        """Return (token hash, path) for a session that has not expired."""
        rows = await self._execute(("SELECT token_hash, path FROM sessions WHERE id = ? AND expires_at > ?", (session_id, time.time())))
        return rows[0] if rows else None

    async def delete_session(self, session_id: str) -> None:
        """Forget a session. Its metrics stay, but are no longer linked to it."""
        await self._execute(
            ("DELETE FROM sessions WHERE id = ?", (session_id,)),
            ("DELETE FROM photos WHERE session_id = ?", (session_id,)),
            ("UPDATE agent_steps SET session_id = NULL WHERE session_id = ?", (session_id,)),
        )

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
