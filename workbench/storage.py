import csv
import io
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime

FIELDS = ("id", "utc", "kind", "mode", "model", "seconds", "calls", "tokens",
          "stop_reason", "rating", "saved_path")


class Journal:
    def __init__(self, path):
        self.path = path
        with self.connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY, utc TEXT NOT NULL, kind TEXT NOT NULL
                CHECK(kind IN ('kb','team')), mode TEXT NOT NULL, model TEXT NOT NULL,
                seconds REAL NOT NULL, calls INTEGER NOT NULL, tokens INTEGER NOT NULL,
                stop_reason TEXT NOT NULL, rating INTEGER CHECK (rating IN (0,1)), saved_path TEXT)""")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def add(self, kind, mode, model, seconds, calls, tokens, reason):
        with self.connect() as db:
            return db.execute("""INSERT INTO runs
                (utc, kind, mode, model, seconds, calls, tokens, stop_reason)
                VALUES (?,?,?,?,?,?,?,?)""",
                (datetime.now(UTC).isoformat(timespec="seconds"), kind, mode,
                 model, seconds, calls, tokens, reason)).lastrowid

    def rate(self, run_id, rating):
        with self.connect() as db:
            db.execute("UPDATE runs SET rating=? WHERE id=?", (rating, run_id))

    def saved(self, run_id, path):
        with self.connect() as db:
            db.execute("UPDATE runs SET saved_path=? WHERE id=?", (path, run_id))

    def history(self):
        with self.connect() as db:
            return [dict(row) for row in db.execute("SELECT * FROM runs ORDER BY id DESC")]

    def csv(self):
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(self.history())
        return output.getvalue()
