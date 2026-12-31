"""Bounded demo database leases for the existing with-connect() store contract."""

from time import monotonic, sleep
from types import TracebackType
from typing import Any

import psycopg
from psycopg.rows import tuple_row
from psycopg_pool import ConnectionPool

from supply_profiled_runtime import ProfiledConnection, ProfiledCursor
from supply_profiling import Recorder


class Lease(ProfiledConnection):
    owner: ConnectionPool["Lease"] | None = None

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        owner, self.owner = self.owner, None
        try:
            # Psycopg retains pool connections after committing or rolling back.
            super().__exit__(kind, error, tb)
        finally:
            if owner is not None:
                owner.putconn(self)


def reset(connection: Lease) -> None:
    # OperationStore changes row factories, timeouts and autocommit. Clear session
    # state before a lease can move between operations, notices and authentication.
    connection.autocommit = True
    connection.row_factory = tuple_row
    connection.execute("DISCARD ALL")
    connection.autocommit = False


class SupplyPool:
    def __init__(self, recorder: Recorder, *, capacity: int = 4, **kwargs: Any):
        if type(capacity) is not int or not 1 <= capacity <= 4:
            raise ValueError("one to four sessions per revision")
        self.recorder = recorder
        self.pool = ConnectionPool(
            connection_class=Lease,
            kwargs=dict(**kwargs, cursor_factory=ProfiledCursor, prepare_threshold=None),
            min_size=0,
            max_size=capacity,
            timeout=3,
            max_waiting=8,
            reconnect_timeout=10,
            reset=reset,
            open=False,
            name="supply-demo",
        )
        self.pool.open()

    def connect(self) -> psycopg.Connection[Any]:
        with self.recorder.phase("pool_checkout"):
            conn = self.pool.getconn()
            conn.owner = self.pool
            conn.recorder = self.recorder
            return conn

    def close(self) -> None:
        # psycopg queues session resets. Closing before those jobs run can
        # discard a pending return while PostgreSQL still sees its session.
        # Allow a bounded drain after the server stops accepting new work.
        deadline = monotonic() + 3
        while not self.pool.closed and monotonic() < deadline:
            stats = self.pool.get_stats()
            if stats["pool_available"] == stats["pool_size"]:
                break
            sleep(0.01)
        self.pool.close()
