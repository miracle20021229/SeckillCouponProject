import hashlib
import threading
import time
from contextlib import contextmanager
from uuid import UUID, uuid4

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.checkpoint.serde.event_hooks import register_serde_event_listener
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


class StrictSerializer(JsonPlusSerializer):
    """Reject blocked checkpoint types instead of silently loading them as None."""

    def __init__(self):
        super().__init__(allowed_msgpack_modules=(), allowed_json_modules=())

    def loads_typed(self, data):
        blocked = []
        thread_id = threading.get_ident()

        def capture(event):
            if threading.get_ident() == thread_id and event["kind"] in {
                "msgpack_blocked",
                "msgpack_method_blocked",
            }:
                blocked.append(event)

        unregister = register_serde_event_listener(capture)
        try:
            value = super().loads_typed(data)
        finally:
            unregister()
        if blocked:
            raise ValueError("Checkpoint contains unsupported legacy or untrusted types")
        return value


def conversation_id(user_id, value=None):
    if value is None:
        return f"{user_id}.{uuid4()}"
    try:
        owner, identifier = value.split(".", 1)
        UUID(identifier)
        if owner != str(user_id):
            raise ValueError()
    except (ValueError, AttributeError) as error:
        raise ValueError("会话不属于当前用户或会话格式已失效，请新建会话") from error
    return value


def checkpoint_thread_id(user_id, conversation):
    return f"sky-v2:{user_id}:{conversation}"


class MemoryCheckpoints:
    """Explicit test-only backend; production always uses PostgreSQL."""

    def __init__(self):
        self.saver = InMemorySaver(serde=StrictSerializer())
        self.guard = threading.RLock()
        self.reminders = {}

    @contextmanager
    def lock(self, key):
        with self.guard:
            yield

    def claim_reminder(self, user_id, order_id, seconds):
        with self.guard:
            key = (user_id, order_id)
            now = time.time()
            if now < self.reminders.get(key, 0):
                return False
            self.reminders[key] = now + seconds
            return True

    def healthy(self):
        return True

    def close(self):
        pass


class PostgresCheckpoints:
    def __init__(self, url):
        self.pool = ConnectionPool(
            url,
            min_size=1,
            max_size=20,
            kwargs={"autocommit": True, "row_factory": dict_row},
            open=True,
            timeout=10,
        )
        # Separate pool prevents lock holders from exhausting checkpoint connections.
        self.lock_pool = ConnectionPool(
            url, min_size=0, max_size=10, kwargs={"autocommit": True}, open=True, timeout=10
        )
        self.pool.wait()
        self.saver = PostgresSaver(self.pool, serde=StrictSerializer())
        self.saver.setup()
        with self.pool.connection() as connection:
            # Infrastructure throttling metadata, not a copy of Java business data.
            connection.execute("""CREATE TABLE IF NOT EXISTS sky_agent_reminder_limits (
                user_id bigint NOT NULL, order_id bigint NOT NULL, expires_at timestamptz NOT NULL,
                PRIMARY KEY (user_id, order_id))""")

    @contextmanager
    def lock(self, key):
        number = int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "big", signed=True)
        with self.lock_pool.connection() as connection:
            connection.execute("SET lock_timeout = '10s'")
            connection.execute("SELECT pg_advisory_lock(%s)", (number,))
            try:
                yield
            finally:
                connection.execute("SELECT pg_advisory_unlock(%s)", (number,))

    def claim_reminder(self, user_id, order_id, seconds):
        with self.pool.connection() as connection:
            row = connection.execute(
                """INSERT INTO sky_agent_reminder_limits
                VALUES (%s, %s, now() + %s * interval '1 second')
                ON CONFLICT (user_id, order_id) DO UPDATE SET expires_at = EXCLUDED.expires_at
                WHERE sky_agent_reminder_limits.expires_at <= now() RETURNING user_id""",
                (user_id, order_id, seconds),
            ).fetchone()
            return row is not None

    def healthy(self):
        try:
            with self.pool.connection() as connection:
                connection.execute("SELECT 1")
            return True
        except Exception:
            return False

    def close(self):
        self.lock_pool.close()
        self.pool.close()
