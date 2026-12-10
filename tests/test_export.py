import unittest
from datetime import datetime, timezone

from collector import exporter


class ExportFormatTests(unittest.TestCase):
    def test_excel_dt_uses_sri_lanka_time(self):
        dt = datetime(2026, 12, 10, 3, 0, tzinfo=timezone.utc)
        self.assertEqual(exporter.excel_dt(dt), "2026-12-10 08:30:00")
        self.assertEqual(exporter.excel_dt(dt, exporter.UTC), "2026-12-10 03:00:00")

    def test_render_csv_has_bom_crlf_and_empty_nulls(self):
        data = exporter.render_csv(["a", "b"], [{"a": 1, "b": None}])
        self.assertTrue(data.startswith(b"\xef\xbb\xbf"))
        text = data.decode("utf-8-sig")
        self.assertEqual(text, "a,b\r\n1,\r\n")

    def test_safe_name(self):
        self.assertEqual(exporter.safe_name("43421"), "43421")
        self.assertEqual(exporter.safe_name("Nuwara Eliya"), "Nuwara_Eliya")
        self.assertEqual(exporter.safe_name("///"), "station")

    def test_three_hourly_row(self):
        row = exporter.three_hourly_row(
            {
                "stationId": "43421",
                "stationName": "Anuradhapura",
                "district": "Anuradhapura",
                "lat": 8.3114,
                "lon": 80.4037,
                "reportTime": "2026-12-10T03:00:00.000Z",
                "temperature": 25.9,
                "rainfall": 0,
                "totalRfSince830": 0,
                "humidity": 89,
                "weatherType": "fairday",
                "windDir": "NE",
                "windSpeedKmh": 6.48,
                "cloudOktas": 0,
                "mslp": 1013.2,
                "dewPoint": 23.6,
            }
        )
        self.assertEqual(row["datetime"], "2026-12-10 08:30:00")
        self.assertEqual(row["datetime_utc"], "2026-12-10 03:00:00")
        self.assertEqual(row["temperature_c"], 25.9)
        self.assertEqual(row["station_id"], "43421")

    def test_three_hourly_row_fills_metadata_from_registry(self):
        row = exporter.three_hourly_row(
            {
                "stationId": "43466",
                "reportTime": "2026-12-04T06:00:00.000Z",
                "temperature": 31.2,
            },
            {
                "stationName": "Colombo",
                "district": "Colombo",
                "lat": 6.9271,
                "lon": 79.8612,
            },
        )
        self.assertEqual(row["station_name"], "Colombo")
        self.assertEqual(row["district"], "Colombo")
        self.assertEqual(row["latitude"], 6.9271)
        self.assertEqual(row["longitude"], 79.8612)

    def test_three_hourly_row_prefers_row_metadata(self):
        row = exporter.three_hourly_row(
            {
                "stationId": "43466",
                "reportTime": "2026-12-10T03:00:00.000Z",
                "stationName": "Colombo",
                "lat": 6.9271,
            },
            {"stationName": "Wrong", "lat": 0},
        )
        self.assertEqual(row["station_name"], "Colombo")
        self.assertEqual(row["latitude"], 6.9271)

    def test_rain_gauge_row(self):
        row = exporter.rain_gauge_row(
            {
                "id": "ARGKALU05",
                "location": "Gilimale",
                "district": "Rathnapura",
                "river": "Kalu Ganga",
                "lat": 6.73914,
                "lon": 80.44607,
                "mm24h": 57,
                "currentMm": 0,
                "lastRecAt": "2026-12-10T04:30:00.000Z",
                "status": "",
                "_fetchedAt": "2026-12-10T04:37:00.824Z",
            }
        )
        self.assertEqual(row["datetime"], "2026-12-10 10:07:00")
        self.assertEqual(row["last_record"], "2026-12-10 10:00:00")
        self.assertEqual(row["mm_24h"], 57)


if __name__ == "__main__":
    unittest.main()
