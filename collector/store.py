from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

from .util import canonical_json, Logger


def day_file(base: Path, source: str, dt: datetime) -> Path:
    return (
        base
        / source
        / dt.strftime("%Y")
        / dt.strftime("%m")
        / f"{dt.strftime('%Y-%m-%d')}.jsonl"
    )


def read_jsonl(path: Path, logger: Logger | None = None) -> list:
    if not path.exists():
        return []
    try:
        with open(path, "r", encoding="utf-8") as fh:
            lines = fh.readlines()
    except FileNotFoundError:
        return []
    records = []
    bad = 0
    for index, raw in enumerate(lines):
        line = raw.strip()
        if not line:
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            bad += 1
            if logger is not None:
                where = "torn final line" if index == len(lines) - 1 else f"line {index + 1}"
                logger.warn(f"{path}: ignoring {where}")
    return records


def last_jsonl(path: Path, logger: Logger | None = None):
    records = read_jsonl(path, logger)
    return records[-1] if records else None


def append_jsonl(path: Path, records: list, key_fn, logger: Logger | None = None) -> tuple[int, int]:
    existing = set()
    for obj in read_jsonl(path, logger):
        try:
            existing.add(key_fn(obj))
        except (KeyError, TypeError, ValueError):
            continue

    fresh = []
    for record in records:
        key = key_fn(record)
        if key in existing:
            continue
        existing.add(key)
        fresh.append(record)

    if not fresh:
        return 0, len(records)

    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as fh:
        for record in fresh:
            fh.write(canonical_json(record) + "\n")
        fh.flush()
        os.fsync(fh.fileno())
    return len(fresh), len(records) - len(fresh)


def write_atomic(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    if isinstance(data, bytes):
        with open(tmp, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
    else:
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
    os.replace(tmp, path)


def write_if_changed(path: Path, data: bytes) -> bool:
    if path.exists():
        try:
            if path.read_bytes() == data:
                return False
        except OSError:
            pass
    write_atomic(path, data)
    return True


def read_json(path: Path, default=None):
    if not path.exists():
        return default
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (json.JSONDecodeError, OSError):
        return default


def write_json_if_changed(path: Path, obj) -> bool:
    text = json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    if path.exists():
        try:
            current = path.read_text(encoding="utf-8")
        except OSError:
            current = None
        if current == text:
            return False
    write_atomic(path, text)
    return True
