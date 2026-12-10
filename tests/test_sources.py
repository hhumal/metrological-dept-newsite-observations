import unittest

from collector.sources import lightning, observation_reports, rain_gauge, three_hourly


class ThreeHourlyTests(unittest.TestCase):
    def test_normalize_maps_snake_case_twins(self):
        raw = {
            "_id": "mongo",
            "__v": 0,
            "raw": {"huge": "blob"},
            "stationId": "43421",
            "reportTime": "2026-12-10T03:00:00.000Z",
            "temperature": 25.9,
            "dry_bulb_c": 25.9,
            "rainfall": 0,
            "precip_1h_mm": 0,
            "humidity": 89,
            "relative_humidity_pct": 89,
            "mslp": 1013.2,
            "pressure_msl_hpa": 1013.2,
            "dewPoint": 23.6,
            "dew_point_c": 23.6,
            "windSpeedKmh": 6.48,
            "wind_speed_kmh": 6.48,
            "windDir": "NE",
            "wind_dir_deg": 45,
            "cloudCoverPct": 0,
            "cloud_cover_pct": 0,
            "obs_time": "2026-12-10T03:00:00.000Z",
        }
        row = three_hourly.normalize_row(raw, station_id="43421")
        self.assertEqual(row["temperature"], 25.9)
        self.assertEqual(row["windDir"], "NE")
        self.assertEqual(row["windDirDeg"], 45)
        self.assertEqual(row["_v"], 1)
        for dropped in ("_id", "__v", "raw", "dry_bulb_c", "relative_humidity_pct"):
            self.assertNotIn(dropped, row)

    def test_normalize_fills_station_id_from_path(self):
        row = three_hourly.normalize_row(
            {"reportTime": "2026-12-10T03:00:00Z", "temperature": 20}, station_id="43466"
        )
        self.assertEqual(row["stationId"], "43466")
        self.assertEqual(three_hourly.row_key(row), "43466|2026-12-10T03:00:00Z")


class LightningTests(unittest.TestCase):
    def test_strike_key_is_stable(self):
        record = [1796877917000, 4.959, 78.019, -98.6, "IC", ""]
        self.assertEqual(lightning.strike_key(record), (1796877917000, 4.959, 78.019, -98.6))
        self.assertEqual(lightning.strike_key(record), lightning.strike_key(list(record)))


class RainGaugeTests(unittest.TestCase):
    def snapshot(self, last_rec: str) -> dict:
        return {
            "_v": 1,
            "fetchedAt": "2026-12-10T04:37:00.824Z",
            "count": 1,
            "stations": [{"id": "ARGKALU05", "lastRecAt": last_rec, "status": ""}],
        }

    def test_fingerprint_tracks_last_record(self):
        first = rain_gauge.fingerprint(self.snapshot("2026-12-10T04:30:00.000Z"))
        same = rain_gauge.fingerprint(self.snapshot("2026-12-10T04:30:00.000Z"))
        newer = rain_gauge.fingerprint(self.snapshot("2026-12-10T04:40:00.000Z"))
        self.assertEqual(first, same)
        self.assertNotEqual(first, newer)


class ReportNamingTests(unittest.TestCase):
    def test_date_preferred(self):
        self.assertEqual(
            observation_reports.record_date({"date": "2026-12-09", "fileName": "x.pdf"}),
            "2026-12-09",
        )

    def test_file_name_fallback(self):
        self.assertEqual(
            observation_reports.record_date({"fileName": "2026.12.09.pdf"}), "2026-12-09"
        )

    def test_updated_at_fallback(self):
        self.assertEqual(
            observation_reports.record_date({"updatedAt": "2026-12-10T02:44:11.224Z"}),
            "2026-12-10",
        )

    def test_missing_date_raises(self):
        with self.assertRaises(Exception):
            observation_reports.record_date({"fileName": "twentyfour_pdf.pdf"})


if __name__ == "__main__":
    unittest.main()
