from __future__ import annotations

from ..http import SourceError
from ..store import append_jsonl, day_file, last_jsonl
from ..util import canonical_json, iso_z, parse_iso, sha256_bytes, utcnow
from . import Context, SourceResult, Timer, update_registry

SOURCE = "rain-gauge"
REGISTRY = "rain-gauge-stations.json"


def fingerprint(record: dict) -> str:
    summary = sorted(
        (s.get("id"), s.get("lastRecAt"), s.get("status")) for s in record.get("stations", [])
    )
    return sha256_bytes(canonical_json([record.get("count"), summary]).encode("utf-8"))


def snapshot_key(record: dict) -> str:
    return f"{record.get('fetchedAt')}|{fingerprint(record)}"


def collect(ctx: Context) -> SourceResult:
    timer = Timer()
    result = SourceResult(SOURCE)
    try:
        payload = ctx.http.get_json("/rain-gauge/public/latest")
        if payload is None:
            return result
        if not isinstance(payload, dict) or not isinstance(payload.get("stations"), list):
            raise SourceError("rain gauge: unexpected payload shape")

        fetched_at = payload.get("fetchedAt")
        try:
            dt = parse_iso(fetched_at)
        except (TypeError, ValueError):
            dt = utcnow()
            fetched_at = iso_z(dt)

        record = {
            "_v": 1,
            "fetchedAt": fetched_at,
            "count": payload.get("count", len(payload["stations"])),
            "stations": payload["stations"],
        }
        path = day_file(ctx.settings.data_dir, SOURCE, dt)
        previous = last_jsonl(path, ctx.logger)
        if previous is not None and fingerprint(previous) == fingerprint(record):
            result.skipped = 1
        else:
            added, seen = append_jsonl(path, [record], snapshot_key, ctx.logger)
            result.added = added
            result.skipped = seen
            if added:
                result.files.append(str(path.relative_to(ctx.settings.repo_root)))

        registry = {
            str(station.get("id")): {
                "location": station.get("location"),
                "district": station.get("district"),
                "river": station.get("river"),
                "lat": station.get("lat"),
                "lon": station.get("lon"),
            }
            for station in payload["stations"]
            if station.get("id") is not None
        }
        update_registry(ctx, REGISTRY, registry)
    except Exception as exc:  # noqa: BLE001
        result.error = str(exc)
    finally:
        result.duration_ms = timer.ms()
    return result
