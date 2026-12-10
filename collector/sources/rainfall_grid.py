from __future__ import annotations

import re
from pathlib import Path

from ..http import SourceError
from ..store import append_jsonl, write_atomic
from ..util import iso_z, utcnow
from . import Context, SourceResult, Timer

SOURCE = "rainfall-grid"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def days_path(ctx: Context) -> Path:
    return ctx.settings.data_dir / SOURCE / "days.jsonl"


def raster_path(ctx: Context, date: str) -> Path:
    return ctx.settings.data_dir / SOURCE / "raster" / f"{date}.png"


def listing_key(entry: dict) -> tuple:
    return (entry.get("date"), entry.get("size"), entry.get("mtime"))


def collect(ctx: Context) -> SourceResult:
    timer = Timer()
    result = SourceResult(SOURCE)
    try:
        payload = ctx.http.get_json("/observations/rainfall-grid")
        if payload is None:
            return result
        if not isinstance(payload, dict) or not isinstance(payload.get("days"), list):
            raise SourceError("rainfall grid: unexpected payload shape")

        entries = []
        for day in payload["days"]:
            if not isinstance(day, dict):
                continue
            date = day.get("date")
            if not isinstance(date, str) or not DATE_RE.match(date):
                result.warnings.append(f"invalid date entry skipped: {date!r}")
                continue

            target = raster_path(ctx, date)
            if not target.exists():
                body = ctx.http.get_bytes(
                    f"/observations/rainfall-grid/{date}/raster.png"
                )
                if body is None:
                    result.warnings.append(f"{date}: empty raster")
                    continue
                if not body.startswith(PNG_MAGIC):
                    result.warnings.append(f"{date}: not a PNG, skipped")
                    continue
                write_atomic(target, body)
                result.added += 1
                result.files.append(str(target.relative_to(ctx.settings.repo_root)))

            entries.append(
                {
                    "date": date,
                    "filename": day.get("filename"),
                    "size": day.get("size"),
                    "mtime": day.get("mtime"),
                    "seenAt": iso_z(utcnow()),
                }
            )

        added, seen = append_jsonl(days_path(ctx), entries, listing_key, ctx.logger)
        result.added += added
        result.skipped += seen
        if added:
            result.files.append(str(days_path(ctx).relative_to(ctx.settings.repo_root)))
    except Exception as exc:  # noqa: BLE001
        result.error = str(exc)
    finally:
        result.duration_ms = timer.ms()
    return result
