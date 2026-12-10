# CSV exports

`python -m collector export` rebuilds both export sets from the raw archive. The
collector also runs the export at the end of `bootstrap` and `run` unless `--no-export`
is passed, and commits the results with the data.

Files are UTF-8 **with BOM**, comma-separated, CRLF line endings. Open them directly in
Excel; no import wizard is needed. Missing values are empty cells.

## `exports/three-hourly/<station_id>_<station_name>.csv`

One row per station per 3-hourly observation, sorted oldest first.

| Column | Unit | Source field |
|---|---|---|
| `station_id` | | `stationId` |
| `station_name` | | `stationName` |
| `district` | | `district` |
| `latitude`, `longitude` | degrees | `lat`, `lon` |
| `datetime` | Sri Lanka time (UTC+05:30), `YYYY-MM-DD HH:MM:SS` | `reportTime` |
| `datetime_utc` | UTC, same format | `reportTime` |
| `temperature_c` | °C | `temperature` |
| `rainfall_mm` | mm | `rainfall` |
| `total_rf_since_0830_mm` | mm | `totalRfSince830` |
| `humidity_pct` | % | `humidity` |
| `weather_type` | source vocabulary | `weatherType` |
| `wind_dir` | compass | `windDir` |
| `wind_dir_deg` | degrees | `windDirDeg` (history rows) |
| `wind_speed_kmh` | km/h | `windSpeedKmh` |
| `cloud_oktas` | 0–8 | `cloudOktas` |
| `cloud_cover_pct` | % | `cloudCoverPct` |
| `mslp_hpa` | hPa | `mslp` |
| `dew_point_c` | °C | `dewPoint` |

## `exports/rain-gauge/<station_id>.csv`

One row per source snapshot in which the station appears, sorted oldest first.

| Column | Unit | Source field |
|---|---|---|
| `station_id` | | `id` |
| `location`, `district`, `river` | | same |
| `latitude`, `longitude` | degrees | `lat`, `lon` |
| `datetime` | Sri Lanka time, when the server generated the snapshot | `fetchedAt` |
| `datetime_utc` | UTC | `fetchedAt` |
| `mm_24h` | mm (rolling 24 h) | `mm24h` |
| `current_mm` | mm | `currentMm` |
| `last_record` | Sri Lanka time of the station's last record | `lastRecAt` |
| `last_record_utc` | UTC | `lastRecAt` |
| `status` | source status string | `status` |

## Notes

- Station name, district and coordinates are filled for every row from
  `data/meta/three-hourly-stations.json` when the history row itself does not carry them.
- Sri Lanka has used a fixed UTC+05:30 offset with no daylight saving since 2006, so the
  conversion does not need a timezone database.
- Exports cover everything in `data/`; they are a derived view and can be deleted and
  rebuilt at any time.
- Filenames sanitize spaces and punctuation to underscores.
