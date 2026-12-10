from __future__ import annotations

import csv
import io
import re
from datetime import timedelta, timezone
from pathlib import Path

from .config import Settings
from .sources import SourceResult, Timer
from .store import read_json, read_jsonl, write_if_changed
from .util import Logger, parse_iso

LKT = timezone(timedelta(hours=5, minutes=30), "Asia/Colombo")
UTC = timezone.utc
SAFE = re.compile(r"[^A-Za-z0-9._-]+")

THREE_HOURLY_COLUMNS = [
    "station_id",
    "station_name",
    "district",
    "latitude",
    "longitude",
    "datetime",
    "datetime_utc",
    "temperature_c",
    "rainfall_mm",
    "total_rf_since_0830_mm",
    "humidity_pct",
    "weather_type",
    "wind_dir",
    "wind_dir_deg",
    "wind_speed_kmh",
    "cloud_oktas",
    "cloud_cover_pct",
    "mslp_hpa",
    "dew_point_c",
]

RAIN_GAUGE_COLUMNS = [
    "station_id",
    "location",
    "district",
    "river",
    "latitude",
    "longitude",
    "datetime",
    "datetime_utc",
    "mm_24h",
    "current_mm",
    "last_record",
    "last_record_utc",
    "status",
]


def excel_dt(dt, tz=LKT) -> str:
    return dt.astimezone(tz).strftime("%Y-%m-%d %H:%M:%S")


def safe_name(text: str) -> str:
    cleaned = SAFE.sub("_", str(text)).strip("_")
    return cleaned or "station"


def render_csv(columns: list[str], rows: list[dict]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(columns)
    for row in rows:
        writer.writerow(["" if row.get(column) is None else row.get(column) for column in columns])
    return ("﻿" + buffer.getvalue()).encode("utf-8")


def _write(path: Path, data: bytes) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    return write_if_changed(path, data)


def _first(*values):
    for value in values:
        if value is not None:
            return value
    return None


def export_three_hourly(settings: Settings, logger: Logger) -> SourceResult:
    timer = Timer()
    result = SourceResult("csv-three-hourly")
    try:
        registry = read_json(
            settings.data_dir / "meta" / "three-hourly-stations.json", default={}
        ) or {}
        stations: dict[str, list[dict]] = {}
        for path in sorted((settings.data_dir / "three-hourly").rglob("*.jsonl")):
            for row in read_jsonl(path, logger):
                station_id = str(row.get("stationId") or "")
                if not station_id or not row.get("reportTime"):
                    continue
                stations.setdefault(station_id, []).append(row)

        out_dir = settings.repo_root / "exports" / "three-hourly"
        for station_id, rows in sorted(stations.items()):
            rows.sort(key=lambda row: row["reportTime"])
            meta = registry.get(station_id) or {}
            fallback = {
                "stationName": _first(rows[-1].get("stationName"), meta.get("name")),
                "district": _first(rows[-1].get("district"), meta.get("district")),
                "lat": _first(rows[-1].get("lat"), meta.get("lat")),
                "lon": _first(rows[-1].get("lon"), meta.get("lon")),
            }
            name = fallback["stationName"] or station_id
            filename = f"{safe_name(station_id)}_{safe_name(name)}.csv"
            rendered = [three_hourly_row(row, fallback) for row in rows]
            if _write(out_dir / filename, render_csv(THREE_HOURLY_COLUMNS, rendered)):
                result.added += 1
                result.files.append(f"exports/three-hourly/{filename}")
            result.skipped += len(rows)
    except Exception as exc:  # noqa: BLE001
        result.error = str(exc)
    finally:
        result.duration_ms = timer.ms()
    return result


def three_hourly_row(row: dict, station_meta: dict | None = None) -> dict:
    meta = station_meta or {}

    def merged(key: str):
        value = row.get(key)
        return value if value is not None else meta.get(key)

    dt = parse_iso(row["reportTime"])
    return {
        "station_id": row.get("stationId"),
        "station_name": merged("stationName"),
        "district": merged("district"),
        "latitude": merged("lat"),
        "longitude": merged("lon"),
        "datetime": excel_dt(dt),
        "datetime_utc": excel_dt(dt, UTC),
        "temperature_c": row.get("temperature"),
        "rainfall_mm": row.get("rainfall"),
        "total_rf_since_0830_mm": row.get("totalRfSince830"),
        "humidity_pct": row.get("humidity"),
        "weather_type": row.get("weatherType"),
        "wind_dir": row.get("windDir"),
        "wind_dir_deg": row.get("windDirDeg"),
        "wind_speed_kmh": row.get("windSpeedKmh"),
        "cloud_oktas": row.get("cloudOktas"),
        "cloud_cover_pct": row.get("cloudCoverPct"),
        "mslp_hpa": row.get("mslp"),
        "dew_point_c": row.get("dewPoint"),
    }


def export_rain_gauge(settings: Settings, logger: Logger) -> SourceResult:
    timer = Timer()
    result = SourceResult("csv-rain-gauge")
    try:
        stations: dict[str, list[dict]] = {}
        for path in sorted((settings.data_dir / "rain-gauge").rglob("*.jsonl")):
            for snapshot in read_jsonl(path, logger):
                fetched_at = snapshot.get("fetchedAt")
                if not fetched_at or not isinstance(snapshot.get("stations"), list):
                    continue
                for station in snapshot["stations"]:
                    station_id = str(station.get("id") or "")
                    if not station_id:
                        continue
                    record = dict(station)
                    record["_fetchedAt"] = fetched_at
                    stations.setdefault(station_id, []).append(record)

        out_dir = settings.repo_root / "exports" / "rain-gauge"
        for station_id, rows in sorted(stations.items()):
            rows.sort(key=lambda row: row["_fetchedAt"])
            filename = f"{safe_name(station_id)}.csv"
            rendered = [rain_gauge_row(row) for row in rows]
            if _write(out_dir / filename, render_csv(RAIN_GAUGE_COLUMNS, rendered)):
                result.added += 1
                result.files.append(f"exports/rain-gauge/{filename}")
            result.skipped += len(rows)
    except Exception as exc:  # noqa: BLE001
        result.error = str(exc)
    finally:
        result.duration_ms = timer.ms()
    return result


def rain_gauge_row(row: dict) -> dict:
    dt = parse_iso(row["_fetchedAt"])
    last = row.get("lastRecAt")
    last_dt = parse_iso(last) if last else None
    return {
        "station_id": row.get("id"),
        "location": row.get("location"),
        "district": row.get("district"),
        "river": row.get("river"),
        "latitude": row.get("lat"),
        "longitude": row.get("lon"),
        "datetime": excel_dt(dt),
        "datetime_utc": excel_dt(dt, UTC),
        "mm_24h": row.get("mm24h"),
        "current_mm": row.get("currentMm"),
        "last_record": excel_dt(last_dt) if last_dt else None,
        "last_record_utc": excel_dt(last_dt, UTC) if last_dt else None,
        "status": row.get("status"),
    }


def export_all(settings: Settings, logger: Logger) -> list[SourceResult]:
    return [export_three_hourly(settings, logger), export_rain_gauge(settings, logger)]
