"""Optional Supabase/Postgres transport for the shared record transactions.

The local demo remains SQLite. Hosted mode requires an explicitly migrated schema;
connection failures never switch back to a different database.
"""

import os
import re
import sqlite3
from contextlib import contextmanager


class Row(dict):
    def __getitem__(self, key):
        return (
            tuple(self.values())[key]
            if isinstance(key, int)
            else super().__getitem__(key)
        )

    def __iter__(self):
        return iter(self.values())


def row_factory(cursor):
    names = [column.name for column in (cursor.description or [])]
    return lambda values: Row(zip(names, values))


def translate(sql):
    if sql.strip().startswith("PRAGMA user_version ="):
        return "UPDATE ovoz_schema SET version=" + sql.rsplit("=", 1)[1].strip()
    if sql.strip() == "PRAGMA user_version":
        return "SELECT version FROM ovoz_schema"
    sql = re.sub(r"json_extract\((\w+),'\$\.(\w+)'\)", r"(\1::jsonb ->> '\2')", sql)
    sql = re.sub(
        r"max\((\w+\.\w+) IS NOT NULL\)",
        r"max(CASE WHEN \1 IS NOT NULL THEN 1 ELSE 0 END)",
        sql,
    )
    sql = re.sub(r"\? IS NULL", "CAST(? AS TEXT) IS NULL", sql)
    return sql.replace("?", "%s")


class Database:
    def __init__(self, db):
        self.db = db

    def execute(self, sql, args=()):
        try:
            return self.db.execute(
                translate(sql),
                tuple(
                    int(value) if isinstance(value, bool) else value for value in args
                ),
            )
        except __import__("psycopg").IntegrityError:
            raise sqlite3.IntegrityError("Hosted record constraint failed") from None
        except __import__("psycopg").Error:
            raise sqlite3.OperationalError("Hosted storage query failed") from None

    def executemany(self, sql, args):
        with self.db.cursor() as cursor:
            try:
                return cursor.executemany(
                    translate(sql),
                    [
                        tuple(int(v) if isinstance(v, bool) else v for v in row)
                        for row in args
                    ],
                )
            except __import__("psycopg").IntegrityError:
                raise sqlite3.IntegrityError(
                    "Hosted record constraint failed"
                ) from None
            except __import__("psycopg").Error:
                raise sqlite3.OperationalError("Hosted storage query failed") from None


@contextmanager
def connection(write=False):
    try:
        import certifi
        import psycopg
        from psycopg.conninfo import conninfo_to_dict

        dsn = os.environ.get("OVOZ_DATABASE_URL", "")
        if not dsn:
            raise ValueError("Missing OVOZ_DATABASE_URL")
        host = conninfo_to_dict(dsn).get("host", "")
        local_test = os.getenv("OVOZ_POSTGRES_TEST") == "1" and host in (
            "localhost",
            "127.0.0.1",
        )
        if not local_test and not (
            host.endswith((".supabase.co", ".pooler.supabase.com"))
        ):
            raise ValueError("Hosted database must use a Supabase host")
        tls = (
            {"sslmode": "disable"}
            if local_test
            else {
                "sslmode": "verify-full",
                "sslrootcert": os.getenv("OVOZ_DATABASE_CA", certifi.where()),
            }
        )
        db = psycopg.connect(dsn, row_factory=row_factory, connect_timeout=10, **tls)
    except Exception:  # noqa: BLE001 - sanitize driver/configuration errors; never expose credentials
        # Do not include provider exceptions/DSNs in public error responses.
        raise sqlite3.OperationalError(
            "Hosted storage connection unavailable"
        ) from None
    try:
        with db, db.transaction():
            if not write:
                # One snapshot for multi-query reads, as SQLite's BEGIN gives; READ COMMITTED can see a reading before its event.
                db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            db.execute("SET LOCAL search_path TO ovoz, pg_catalog")
            if write:
                # ponytail: serialize prototype writes like SQLite; replace with row locks if throughput requires it.
                db.execute("SELECT pg_advisory_xact_lock(719423001)")
            yield Database(db)
    except psycopg.Error:
        raise sqlite3.OperationalError("Hosted storage transaction failed") from None
