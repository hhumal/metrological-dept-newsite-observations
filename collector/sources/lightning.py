from __future__ import annotations

from datetime import datetime, timezone

from ..http import SourceError
from ..store import append_jsonl, day_file
from . import Context, SourceResult, Timer

SOURCE = "lightning"
EXPECTED_FIELDS = ["t", "lat", "lon", "intens", "type", "place"]


def strike_key(record) -> tuple:
    return (record[0], record[1], record[2], record[3])


def collect(ctx: Context) -> SourceResult:
    timer = Timer()
    result = SourceResult(SOURCE)
    try:
        payload = ctx.http.get_json("/lightning/public/recent")
        if payload is None:
            return result
        if not isinstance(payload, dict) or not isinstance(payload.get("strikes"), list):
            raise SourceError("lightning: unexpected payload shape")
        fields = payload.get("fields")
        if fields is not None and list(fields) != EXPECTED_FIELDS:
            raise SourceError(f"lightning: field layout changed: {fields}")

        grouped: dict[str, list] = {}
        invalid = 0
        for strike in payload["strikes"]:
            if not isinstance(strike, (list, tuple)) or len(strike) < 4:
                invalid += 1
                continue
            try:
                timestamp = int(strike[0])
                lat = float(strike[1])
                lon = float(strike[2])
                intensity = strike[3]
            except (TypeError, ValueError):
                invalid += 1
                continue
            record = [
                timestamp,
                lat,
                lon,
                intensity,
                strike[4] if len(strike) > 4 else "",
                strike[5] if len(strike) > 5 else "",
            ]
            dt = datetime.fromtimestamp(timestamp / 1000, tz=timezone.utc)
            grouped.setdefault(dt.strftime("%Y-%m-%d"), []).append(record)

        if invalid:
            result.warnings.append(f"{invalid} invalid strikes skipped")
        if payload.get("capped"):
            result.warnings.append("server reported capped strike list")

        for day, records in grouped.items():
            dt = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            path = day_file(ctx.settings.data_dir, SOURCE, dt)
            added, seen = append_jsonl(path, records, strike_key, ctx.logger)
            result.added += added
            result.skipped += seen
            if added:
                result.files.append(str(path.relative_to(ctx.settings.repo_root)))
    except Exception as exc:  # noqa: BLE001
        result.error = str(exc)
    finally:
        result.duration_ms = timer.ms()
    return result
