from __future__ import annotations

import re
from pathlib import Path

from ..http import SourceError
from ..store import append_jsonl, read_jsonl, write_atomic
from ..util import iso_z, parse_iso, sha256_bytes, utcnow
from . import Context, SourceResult, Timer

SOURCE = "observation-reports"
PDF_MAGIC = b"%PDF-"
DATE_NAME = re.compile(r"^(\d{4})\.(\d{2})\.(\d{2})\.pdf$", re.IGNORECASE)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SAFE_ID = re.compile(r"[^A-Za-z0-9_-]")


def index_path(ctx: Context) -> Path:
    return ctx.settings.data_dir / SOURCE / "index.jsonl"


def record_date(record: dict) -> str:
    date = record.get("date")
    if isinstance(date, str) and DATE_RE.match(date):
        return date
    match = DATE_NAME.match(str(record.get("fileName", "")))
    if match:
        return f"{match.group(1)}-{match.group(2)}-{match.group(3)}"
    updated = record.get("updatedAt")
    if updated:
        try:
            return parse_iso(updated).strftime("%Y-%m-%d")
        except (TypeError, ValueError):
            pass
    raise SourceError(f"cannot determine report date for {record.get('_id')}")


def safe_suffix(report_id: str) -> str:
    return SAFE_ID.sub("", str(report_id))[:8] or "dup"


def relative_target(ctx: Context, date: str, report_id: str) -> str:
    year = date[:4]
    return f"data/{SOURCE}/{year}/{date}-{safe_suffix(report_id)}.pdf"


def load_latest_index(ctx: Context) -> dict[str, dict]:
    latest: dict[str, dict] = {}
    for entry in read_jsonl(index_path(ctx), ctx.logger):
        if not isinstance(entry, dict):
            continue
        report_id = entry.get("_id")
        if not report_id:
            continue
        current = latest.get(report_id)
        if current is None or int(entry.get("revision", 0)) >= int(current.get("revision", 0)):
            latest[report_id] = entry
    return latest


def collect(ctx: Context) -> SourceResult:
    timer = Timer()
    result = SourceResult(SOURCE)
    try:
        payload = ctx.http.get_json("/observation-reports/public")
        if payload is None:
            return result
        if not isinstance(payload, list):
            raise SourceError("observation reports: expected a JSON array")

        latest = load_latest_index(ctx)
        owners: dict[str, str] = {}
        for report_id, entry in latest.items():
            path = entry.get("path")
            if path:
                owners.setdefault(path, report_id)

        downloaded = 0
        for record in payload:
            if not isinstance(record, dict):
                continue
            report_id = record.get("_id")
            if not report_id:
                result.warnings.append("report without _id skipped")
                continue
            try:
                date = record_date(record)
            except SourceError as exc:
                result.warnings.append(str(exc))
                continue
            revision_key = f"{record.get('size')}:{record.get('updatedAt')}"
            existing = latest.get(report_id)
            target_rel = f"data/{SOURCE}/{date[:4]}/{date}.pdf"
            owner = owners.get(target_rel)
            if owner and owner != report_id:
                target_rel = relative_target(ctx, date, report_id)

            target = ctx.settings.repo_root / target_rel
            if (
                existing is not None
                and existing.get("revisionKey") == revision_key
                and target.exists()
                and target.stat().st_size == int(existing.get("size", -1))
            ):
                result.skipped += 1
                continue

            body = ctx.http.get_bytes(f"/observation-reports/{report_id}/file")
            if body is None:
                result.warnings.append(f"{report_id}: empty report file")
                continue
            if not body.startswith(PDF_MAGIC):
                result.warnings.append(f"{report_id}: not a PDF, skipped")
                continue

            write_atomic(target, body)
            revision = int(existing.get("revision", 0)) + 1 if existing else 1
            entry = {
                "_id": report_id,
                "date": date,
                "fileName": record.get("fileName"),
                "path": target_rel,
                "size": len(body),
                "reportedSize": record.get("size"),
                "sha256": sha256_bytes(body),
                "updatedAt": record.get("updatedAt"),
                "revision": revision,
                "revisionKey": revision_key,
                "fetchedAt": iso_z(utcnow()),
            }
            append_jsonl(
                index_path(ctx),
                [entry],
                lambda item: f"{item.get('_id')}|{item.get('revision')}",
                ctx.logger,
            )
            latest[report_id] = entry
            owners[target_rel] = report_id
            downloaded += 1
            result.files.append(target_rel)

        result.added = downloaded
    except Exception as exc:  # noqa: BLE001
        result.error = str(exc)
    finally:
        result.duration_ms = timer.ms()
    return result
