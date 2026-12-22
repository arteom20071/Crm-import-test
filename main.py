import argparse
import json
import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MOSCOW = timezone(timedelta(hours=3))


def moscow_timestamp(value: str) -> str:
    timestamp = datetime.fromisoformat(value)
    if timestamp.utcoffset() is None:
        raise ValueError(f"Timestamp without timezone: {value}")
    return timestamp.astimezone(MOSCOW).isoformat(timespec="microseconds")


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))


def insert_once(conn, table, row, key):
    columns = ", ".join(row)
    placeholders = ", ".join("?" for _ in row)
    values = tuple(row.values())
    cursor = conn.execute(
        f"INSERT INTO {table} ({columns}) VALUES ({placeholders}) "
        f"ON CONFLICT ({', '.join(key)}) DO NOTHING",
        values,
    )
    if cursor.rowcount:
        return

    # A retry is valid only if the stored payload is unchanged.
    where = " AND ".join(f"{column} = ?" for column in key)
    key_values = tuple(row[column] for column in key)
    existing = conn.execute(
        f"SELECT {columns} FROM {table} WHERE {where}", key_values
    ).fetchone()

    if tuple(existing) != values:
        raise ValueError(f"Conflicting duplicate: {table} {key_values}")


def save_event(conn: sqlite3.Connection, event: dict) -> None:
    occurred_at = moscow_timestamp(event["occurred_at"])

    match event["type"]:
        case "lead":
            insert_once(conn, "leads", {
                "source": event["source"],
                "external_id": event["id"],
                "occurred_at": occurred_at,
                "visit_id": event.get("visit_id"),
            }, ("source", "external_id"))
        case "visit":
            insert_once(conn, "visits", {
                "visit_id": event["id"],
                "occurred_at": occurred_at,
            }, ("visit_id",))
        case "booking":
            insert_once(conn, "bookings", {
                "booking_id": event["id"],
                "lead_source": event["lead_source"],
                "lead_id": event["lead_id"],
                "house_nights": event["house_nights"],
                "occurred_at": occurred_at,
            }, ("booking_id",))
        case "payment":
            insert_once(conn, "payments", {
                "payment_id": event["id"],
                "booking_id": event["booking_id"],
                "occurred_at": occurred_at,
            }, ("payment_id",))
        case "cancellation":
            insert_once(conn, "cancellations", {
                "booking_id": event["booking_id"],
                "occurred_at": occurred_at,
            }, ("booking_id",))
        case _:
            raise ValueError(f"Unknown event type: {event['type']}")


def import_events(conn: sqlite3.Connection, events: list[dict]) -> None:
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        for event in events:
            save_event(conn, event)


def daily_summary(conn: sqlite3.Connection, day: str) -> dict:
    day = date.fromisoformat(day).isoformat()
    query = (ROOT / "summary.sql").read_text(encoding="utf-8")
    cursor = conn.execute(query, {"day": day})
    return dict(zip((column[0] for column in cursor.description),
                    cursor.fetchone()))


def main():
    parser = argparse.ArgumentParser(description="CRM event import")
    parser.add_argument("--db", default="glamping.db")
    parser.add_argument("--input", type=Path, default=ROOT / "events.json")
    parser.add_argument("--day", default="2026-12-22")
    args = parser.parse_args()

    events = json.loads(args.input.read_text(encoding="utf-8"))
    with closing(sqlite3.connect(args.db)) as conn:
        init_db(conn)
        import_events(conn, events)
        result = daily_summary(conn, args.day)

    print(json.dumps({"day": args.day, **result}, indent=2))


if __name__ == "__main__":
    main()
