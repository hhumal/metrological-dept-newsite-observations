from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_URL = "https://github.com/hhumal/metrological-dept-newsite-observations"
DEFAULT_USER_AGENT = f"MeteoLK-Observations-Archive/1.0 (+{PROJECT_URL})"


def _env_bool(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class Settings:
    repo_root: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent)
    base_url: str = "https://meteo.gov.lk/api"
    data_dir: Path | None = None
    var_dir: Path | None = None
    connect_timeout: float = 10.0
    read_timeout: float = 45.0
    retries: int = 3
    request_gap_s: float = 0.5
    commit_interval_min: int = 60
    push: bool = False
    git_enabled: bool = True
    dry_run: bool = False
    verbose: bool = False
    user_agent: str = DEFAULT_USER_AGENT
    sources: list[str] | None = None

    def __post_init__(self) -> None:
        self.repo_root = Path(self.repo_root).resolve()
        self.data_dir = Path(self.data_dir) if self.data_dir else self.repo_root / "data"
        self.var_dir = Path(self.var_dir) if self.var_dir else self.repo_root / "var"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.var_dir.mkdir(parents=True, exist_ok=True)

    @classmethod
    def from_env(cls, **overrides) -> "Settings":
        base = Path(os.environ.get("METEO_REPO_DIR", Path(__file__).resolve().parent.parent))
        values = {
            "repo_root": base,
            "base_url": os.environ.get("METEO_BASE_URL", "https://meteo.gov.lk/api"),
            "push": _env_bool("METEO_PUSH", False),
            "commit_interval_min": int(os.environ.get("METEO_COMMIT_MIN", "60")),
            "request_gap_s": float(os.environ.get("METEO_REQUEST_GAP", "0.5")),
        }
        values.update(overrides)
        return cls(**values)

    def state_path(self) -> Path:
        return self.var_dir / "state.json"

    def log_dir(self) -> Path:
        return self.var_dir / "log"

    def quarantine_dir(self) -> Path:
        return self.log_dir() / "quarantine"
