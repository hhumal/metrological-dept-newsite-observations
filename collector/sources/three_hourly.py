from __future__ import annotations

from datetime import datetime

from ..http import SourceError
from ..store import append_jsonl, day_file
from ..util import iso_z, parse_iso
from . import Context, SourceResult, Timer, load_registry, update_registry

SOURCE = "three-hourly"
REGISTRY = "three-hourly-stations.json"

ALIASES = {
    "obs_time": "reportTime",
    "station_id": "stationId",
    "dry_bulb_c": "temperature",
    "precip_1h_mm": "rainfall",
    "relative_humidity_pct": "humidity",
    "pressure_msl_hpa": "mslp",
    "dew_point_c": "dewPoint",
    "wind_speed_kmh": "windSpeedKmh",
    "cloud_cover_pct": "cloudCoverPct",
    "wind_dir_deg": "windDirDeg",
}
DROP = {"_id", "__v", "createdAt", "updatedAt", "entry_time", "raw"}


def normalize_row(row: dict, station_id: str | None = None) -> dict:
    out = {}
    for key, value in row.items():
        if key in ALIASES or key in DROP or key.startswith("_"):
            continue
        out[key] = value
    for snake, camel in ALIASES.items():
        if snake in row and camel not in out:
            out[camel] = row[snake]
    if station_id is not None:
        out.setdefault("stationId", str(station_id))
    out["_v"] = 1
    return out


def row_key(row: dict) -> str:
    return f"{row.get('stationId')}|{row.get('reportTime')}"


def _partition(rows: list[tuple[datetime, dict]]) -> dict:
    grouped: dict[str, list[dict]] = {}
    for dt, row in rows:
        grouped.setdefault(dt.strftime("%Y-%m-%d"), []).append(row)
    return grouped


def _write_rows(ctx: Context, rows: list[tuple[datetime, dict]], result: SourceResult) -> None:
    for _day, day_rows in _partition(rows).items():
        dt = parse_iso(day_rows[0]["reportTime"])
        path = day_file(ctx.settings.data_dir, SOURCE, dt)
        added, seen = append_jsonl(path, day_rows, row_key, ctx.logger)
        result.added += added
        result.skipped += seen
        if added:
            result.files.append(str(path.relative_to(ctx.settings.repo_root)))


def collect_latest(ctx: Context) -> SourceResult:
    timer = Timer()
    result = SourceResult(SOURCE)
    try:
        payload = ctx.http.get_json("/observations/three-hourly/latest")
        if payload is None:
            return result
        if not isinstance(payload, list):
            raise SourceError("latest observations: expected a JSON array")

        rows: list[tuple[datetime, dict]] = []
        registry: dict[str, dict] = {}
        invalid = 0
        for raw in payload:
            if not isinstance(raw, dict):
                invalid += 1
                continue
            row = normalize_row(raw)
            if not row.get("stationId") or not row.get("reportTime"):
                invalid += 1
                continue
            try:
                dt = parse_iso(row["reportTime"])
            except (TypeError, ValueError):
                invalid += 1
                continue
            rows.append((dt, row))
            station_id = str(row["stationId"])
            registry[station_id] = {
                "name": row.get("stationName"),
                "district": row.get("district"),
                "lat": row.get("lat"),
                "lon": row.get("lon"),
            }

        if invalid:
            result.warnings.append(f"{invalid} invalid rows skipped")
        if not rows:
            raise SourceError("latest observations: no valid rows")
        if update_registry(ctx, REGISTRY, registry):
            result.files.append(f"data/meta/{REGISTRY}")
        _write_rows(ctx, rows, result)
    except Exception as exc:  # noqa: BLE001 - reported per source
        result.error = str(exc)
    finally:
        result.duration_ms = timer.ms()
    return result


def collect_history(ctx: Context) -> SourceResult:
    timer = Timer()
    result = SourceResult(SOURCE + "-history")
    try:
        registry = load_registry(ctx.settings, REGISTRY)
        if not registry:
            raise SourceError("station registry is empty; run latest collection first")
        failures = 0
        for station_id in sorted(registry):
            try:
                payload = ctx.http.get_json(
                    f"/observations/three-hourly/station/{station_id}"
                )
            except Exception as exc:  # noqa: BLE001
                failures += 1
                result.warnings.append(f"{station_id}: {exc}")
                continue
            if payload is None:
                continue
            if not isinstance(payload, list):
                failures += 1
                result.warnings.append(f"{station_id}: expected a JSON array")
                continue
            rows: list[tuple[datetime, dict]] = []
            for raw in payload:
                if not isinstance(raw, dict):
                    continue
                row = normalize_row(raw, station_id=station_id)
                try:
                    rows.append((parse_iso(row["reportTime"]), row))
                except (KeyError, TypeError, ValueError):
                    continue
            _write_rows(ctx, rows, result)
        if failures == len(registry):
            raise SourceError("all station history requests failed")
    except Exception as exc:  # noqa: BLE001
        result.error = str(exc)
    finally:
        result.duration_ms = timer.ms()
    return result
