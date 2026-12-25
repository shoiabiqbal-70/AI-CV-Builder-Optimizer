"""Opens LangGraph's checkpointer, which saves the graph's state after every step."""

from contextlib import asynccontextmanager
from pathlib import Path

from app.config import Settings


@asynccontextmanager
async def open_checkpointer(settings: Settings):
    """Yield a Postgres checkpointer online, or a SQLite one on your computer."""
    if settings.database_url:
        from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
        from psycopg.rows import dict_row
        from psycopg_pool import AsyncConnectionPool

        options = {"autocommit": True, "row_factory": dict_row, "prepare_threshold": 0}
        # Neon sleeps after five idle minutes and drops connections. "check" tests each one before use.
        pool = AsyncConnectionPool(settings.database_url, min_size=1, max_size=5, open=False, kwargs=options, check=AsyncConnectionPool.check_connection)
        async with pool:
            saver = AsyncPostgresSaver(pool)
            await saver.setup()
            yield saver
    else:
        from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

        path = Path(settings.sqlite_path).with_name("checkpoints.db")
        path.parent.mkdir(parents=True, exist_ok=True)
        async with AsyncSqliteSaver.from_conn_string(str(path)) as saver:
            yield saver
