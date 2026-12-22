import json
import random
import sqlite3
import unittest
from contextlib import closing

from main import ROOT, daily_summary, import_events, init_db

DAY = "2026-12-22"
EXPECTED = {
    "unique_leads": 3,
    "first_prepayments": 1,
    "sold_house_nights": 2,
}
EVENTS = json.loads((ROOT / "events.json").read_text(encoding="utf-8"))


def event_by_id(event_id):
    return next(event for event in EVENTS if event.get("id") == event_id)


class ImportTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        init_db(self.conn)
        self.addCleanup(self.conn.close)

    def test_duplicates_and_separate_vk_accounts(self):
        import_events(self.conn, EVENTS)
        self.assertEqual(daily_summary(self.conn, DAY), EXPECTED)
        leads = self.conn.execute(
            "SELECT source, external_id FROM leads ORDER BY source"
        ).fetchall()
        self.assertEqual(
            leads, [("site", "F1"), ("vk:1", "42"), ("vk:2", "42")]
        )
        count = self.conn.execute(
            "SELECT COUNT(*) FROM payments"
        ).fetchone()[0]
        self.assertEqual(count, 2)

    def test_repeated_import(self):
        for _ in range(3):
            import_events(self.conn, EVENTS)
            self.assertEqual(daily_summary(self.conn, DAY), EXPECTED)

    def test_shuffled_events_in_separate_batches(self):
        for seed in range(20):
            with (
                self.subTest(seed=seed),
                closing(sqlite3.connect(":memory:")) as conn,
            ):
                init_db(conn)
                events = EVENTS.copy()
                random.Random(seed).shuffle(events)
                for event in events:
                    import_events(conn, [event])
                self.assertEqual(daily_summary(conn, DAY), EXPECTED)
                import_events(conn, EVENTS)
                self.assertEqual(daily_summary(conn, DAY), EXPECTED)

    def test_late_visit(self):
        import_events(self.conn, [event_by_id("F1")])
        query = """
            SELECT visit_occurred_at FROM leads_with_visits
            WHERE external_id = 'F1'
        """
        self.assertIsNone(self.conn.execute(query).fetchone()[0])

        import_events(self.conn, [event_by_id("V1")])
        self.assertEqual(
            self.conn.execute(query).fetchone()[0],
            "2026-12-22T10:09:00.000000+03:00",
        )

    def test_payment_order_across_days(self):
        next_day = "2026-12-23"
        p2 = {**event_by_id("P2"), "occurred_at": f"{next_day}T10:00:00+03:00"}
        import_events(self.conn, [p2, event_by_id("B1")])
        self.assertEqual(
            daily_summary(self.conn, next_day)["sold_house_nights"], 2
        )

        import_events(self.conn, [event_by_id("P1")])
        self.assertEqual(daily_summary(self.conn, DAY)["first_prepayments"], 1)
        self.assertEqual(daily_summary(self.conn, DAY)["sold_house_nights"], 2)
        self.assertEqual(
            daily_summary(self.conn, next_day)["first_prepayments"], 0
        )

    def test_cancellation_before_payment(self):
        import_events(self.conn, EVENTS)
        import_events(self.conn, [{
            "type": "payment",
            "id": "P3",
            "booking_id": "B2",
            "occurred_at": f"{DAY}T10:35:00+03:00",
        }])
        self.assertEqual(daily_summary(self.conn, DAY), EXPECTED)

    def test_moscow_day_boundary(self):
        import_events(self.conn, [{
            "type": "lead",
            "source": "site",
            "id": "F2",
            "occurred_at": "2026-12-21T21:30:00+00:00",
        }])
        self.assertEqual(daily_summary(self.conn, DAY)["unique_leads"], 1)
        self.assertEqual(
            daily_summary(self.conn, "2026-12-21")["unique_leads"], 0
        )

    def test_conflicting_duplicate_rolls_back_batch(self):
        original = EVENTS[0]
        import_events(self.conn, [original])
        conflicting = {**original, "occurred_at": f"{DAY}T12:00:00+03:00"}

        with self.assertRaises(ValueError):
            import_events(self.conn, [EVENTS[2], conflicting])

        self.assertEqual(daily_summary(self.conn, DAY)["unique_leads"], 1)


if __name__ == "__main__":
    unittest.main()
