import json
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "output" / "assignments.db"


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=30)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS assignments (
                order_id TEXT PRIMARY KEY,
                assignment_json TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS driver_hours (
                driver_id TEXT PRIMARY KEY,
                hours_driven_today REAL NOT NULL
            )
        """)


def load_assignments():
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT order_id, assignment_json FROM assignments"
        ).fetchall()

    return {row["order_id"]: json.loads(row["assignment_json"]) for row in rows}


def save_assignment(order_id, assignment):
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO assignments (order_id, assignment_json)
            VALUES (?, ?)
            ON CONFLICT(order_id)
            DO UPDATE SET assignment_json = excluded.assignment_json
            """,
            (order_id, json.dumps(assignment)),
        )


def save_driver_hours(drivers):
    with get_connection() as conn:
        conn.executemany(
            """
            INSERT INTO driver_hours (driver_id, hours_driven_today)
            VALUES (?, ?)
            ON CONFLICT(driver_id)
            DO UPDATE SET hours_driven_today = excluded.hours_driven_today
            """,
            [(driver["driver_id"], driver["hours_driven_today"]) for driver in drivers],
        )


def load_driver_hours():
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT driver_id, hours_driven_today FROM driver_hours"
        ).fetchall()

    return {row["driver_id"]: row["hours_driven_today"] for row in rows}
