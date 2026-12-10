from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path

from ..config import Settings
from ..http import HttpClient
from ..store import read_json, write_json_if_changed
from ..util import Logger


@dataclass
class Context:
    settings: Settings
    http: HttpClient
    logger: Logger


@dataclass
class SourceResult:
    source: str
    added: int = 0
    skipped: int = 0
    files: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    error: str | None = None
    duration_ms: int = 0

    def summary(self) -> str:
        label = self.source
        if self.error:
            return f"{label}: ERROR {self.error}"
        parts = [f"+{self.added}"]
        if self.skipped:
            parts.append(f"seen {self.skipped}")
        if self.files:
            parts.append(f"files {len(self.files)}")
        return f"{label}: " + ", ".join(parts)


def registry_path(settings: Settings, name: str) -> Path:
    return settings.data_dir / "meta" / name


def load_registry(settings: Settings, name: str) -> dict:
    data = read_json(registry_path(settings, name), default={})
    return data if isinstance(data, dict) else {}


def update_registry(ctx: Context, name: str, mapping: dict) -> bool:
    existing = load_registry(ctx.settings, name)
    if existing == mapping:
        return False
    return write_json_if_changed(registry_path(ctx.settings, name), mapping)


class Timer:
    def __init__(self) -> None:
        self.started = time.monotonic()

    def ms(self) -> int:
        return int((time.monotonic() - self.started) * 1000)
