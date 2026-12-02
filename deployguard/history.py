"""Store sanitized scan reports locally."""

import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "scans.sqlite3"


def connect(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS scans (
            id INTEGER PRIMARY KEY,
            scanned_at TEXT NOT NULL,
            status TEXT NOT NULL,
            score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100),
            report TEXT NOT NULL
        )
    """)
    return connection


def save(report, path=None):
    path = path or os.environ.get("DEPLOYGUARD_DB", DEFAULT_DB)
    timestamp = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    with closing(connect(path)) as connection, connection:
        cursor = connection.execute(
            "INSERT INTO scans (scanned_at, status, score, report) VALUES (?, ?, ?, ?)",
            (timestamp, report["status"], report["score"], json.dumps(report)),
        )
        return dict(report, id=cursor.lastrowid, scanned_at=timestamp)


def recent(path=None, limit=None):
    path = path or os.environ.get("DEPLOYGUARD_DB", DEFAULT_DB)
    with closing(connect(path)) as connection:
        records = connection.execute(
            "SELECT id, scanned_at, report FROM scans ORDER BY id DESC LIMIT ?",
            (-1 if limit is None else limit,),
        ).fetchall()
    return [dict(json.loads(report), id=scan_id, scanned_at=timestamp)
            for scan_id, timestamp, report in records]


def save_advice(scan_id, advice, path=None):
    path = path or os.environ.get("DEPLOYGUARD_DB", DEFAULT_DB)
    with closing(connect(path)) as connection, connection:
        row = connection.execute("SELECT report FROM scans WHERE id = ?", (scan_id,)).fetchone()
        if row:
            report = dict(json.loads(row[0]), advice=advice)
            connection.execute("UPDATE scans SET report = ? WHERE id = ?", (json.dumps(report), scan_id))
