import unittest
from datetime import datetime, timezone

from collector.store import day_file
from collector.util import date_str, iso_z, parse_iso
from pathlib import Path


class PartitionTests(unittest.TestCase):
    def test_parse_iso_accepts_z_and_naive(self):
        expected = datetime(2026, 12, 10, 3, 0, tzinfo=timezone.utc)
        self.assertEqual(parse_iso("2026-12-10T03:00:00.000Z"), expected)
        self.assertEqual(parse_iso("2026-12-10T03:00:00+00:00"), expected)
        self.assertEqual(parse_iso("2026-12-10T03:00:00"), expected)

    def test_parse_iso_converts_offsets(self):
        self.assertEqual(
            parse_iso("2026-12-10T08:30:00+05:30"),
            datetime(2026, 12, 10, 3, 0, tzinfo=timezone.utc),
        )

    def test_utc_day_boundary(self):
        late = datetime(2026, 12, 10, 23, 59, 59, tzinfo=timezone.utc)
        next_day = datetime(2026, 12, 11, 0, 0, 1, tzinfo=timezone.utc)
        self.assertEqual(date_str(late), "2026-12-10")
        self.assertEqual(date_str(next_day), "2026-12-11")

        base = Path("data")
        self.assertEqual(
            day_file(base, "lightning", late).as_posix(),
            "data/lightning/2026/12/2026-12-10.jsonl",
        )

    def test_iso_z_round_trip(self):
        dt = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
        self.assertEqual(iso_z(dt), "2026-01-02T03:04:05Z")
        self.assertEqual(parse_iso(iso_z(dt)), dt)


if __name__ == "__main__":
    unittest.main()
