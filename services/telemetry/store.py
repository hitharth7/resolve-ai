import os

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


class Store:
    def __init__(self, dsn=None):
        self.dsn = dsn or os.environ["STORE_DSN"]

    def connect(self):
        return psycopg.connect(self.dsn, connect_timeout=2, row_factory=dict_row,
                               options="-c statement_timeout=1800")

    def initialize(self):
        with self.connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS samples (ts double precision PRIMARY KEY, data jsonb NOT NULL);
                CREATE TABLE IF NOT EXISTS events (id text PRIMARY KEY, ts double precision NOT NULL, data jsonb NOT NULL);
                CREATE INDEX IF NOT EXISTS events_ts ON events(ts);
                CREATE TABLE IF NOT EXISTS incidents (id text PRIMARY KEY, ts double precision NOT NULL, data jsonb NOT NULL)
            """)

    def record(self, data, events):
        with self.connect() as conn:
            conn.execute("INSERT INTO samples VALUES (%s,%s) ON CONFLICT DO NOTHING", (data["timestamp"], Jsonb(data)))
            with conn.cursor() as cursor:
                cursor.executemany("INSERT INTO events VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
                                   [(row["id"], row["timestamp"], Jsonb(row)) for row in events])
            cutoff = data["timestamp"] - 86400
            conn.execute("DELETE FROM samples WHERE ts < %s", (cutoff,))
            conn.execute("DELETE FROM events WHERE ts < %s", (cutoff,))

    def window(self, table, start, end, limit=300):
        sql = {
            "samples": "SELECT data FROM samples WHERE ts BETWEEN %s AND %s ORDER BY ts DESC LIMIT %s",
            "events": "SELECT data FROM events WHERE ts BETWEEN %s AND %s ORDER BY ts DESC LIMIT %s",
        }[table]
        with self.connect() as conn:
            return [row["data"] for row in conn.execute(sql, (start, end, limit))][::-1]

    def save(self, incident):
        with self.connect() as conn:
            conn.execute("INSERT INTO incidents VALUES (%s,%s,%s)",
                         (incident["id"], incident["started"], Jsonb(incident)))

    def incidents(self):
        with self.connect() as conn:
            return [r["data"] for r in conn.execute("SELECT data FROM incidents ORDER BY ts DESC LIMIT 50")]

    def incident(self, key):
        with self.connect() as conn:
            row = conn.execute("SELECT data FROM incidents WHERE id=%s", (key,)).fetchone()
            return row["data"] if row else None
