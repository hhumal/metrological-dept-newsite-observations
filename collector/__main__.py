from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import exporter, gitops
from .config import Settings
from .http import HttpClient
from .locks import FileLock
from .sources import Context, SourceResult
from .sources import lightning, observation_reports, rain_gauge, rainfall_grid, three_hourly
from .store import read_json, read_jsonl, write_atomic
from .util import Logger, iso_z, parse_iso, sha256_file, utcnow

SOURCE_FUNCS = {
    "three-hourly": three_hourly.collect_latest,
    "rain-gauge": rain_gauge.collect,
    "lightning": lightning.collect,
    "observation-reports": observation_reports.collect,
    "rainfall-grid": rainfall_grid.collect,
}
BINARY_SOURCES = {"observation-reports", "rainfall-grid"}
LABELS = {
    "three-hourly": "3h",
    "three-hourly-history": "3h-hist",
    "rain-gauge": "gauge",
    "lightning": "lightning",
    "observation-reports": "reports",
    "rainfall-grid": "raster",
    "csv-three-hourly": "csv-3h",
    "csv-rain-gauge": "csv-gauge",
}


def make_settings(args: argparse.Namespace) -> Settings:
    overrides = {}
    if args.repo_dir:
        overrides["repo_root"] = args.repo_dir
    if args.data_dir:
        overrides["data_dir"] = args.data_dir
    if args.var_dir:
        overrides["var_dir"] = args.var_dir
    if args.base_url:
        overrides["base_url"] = args.base_url
    if args.commit_interval_min is not None:
        overrides["commit_interval_min"] = args.commit_interval_min
    if args.request_gap is not None:
        overrides["request_gap_s"] = args.request_gap
    settings = Settings.from_env(**overrides)
    if args.push is not None:
        settings.push = args.push
    settings.git_enabled = args.git_enabled
    settings.verbose = args.verbose
    return settings


def load_etags(settings: Settings) -> dict:
    state = read_json(settings.state_path(), default={}) or {}
    etags = state.get("etags")
    return etags if isinstance(etags, dict) else {}


def save_state(settings: Settings, http: HttpClient) -> None:
    text = json.dumps(http.state(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    write_atomic(settings.state_path(), text)


def record_run(settings: Settings, command: str, results: list[SourceResult], commit: str) -> None:
    entry = {
        "at": iso_z(utcnow()),
        "command": command,
        "commit": commit,
        "sources": [
            {
                "source": result.source,
                "added": result.added,
                "skipped": result.skipped,
                "files": len(result.files),
                "warnings": result.warnings,
                "error": result.error,
                "duration_ms": result.duration_ms,
            }
            for result in results
        ],
    }
    path = settings.log_dir() / "runs.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")


def summarize(prefix: str, results: list[SourceResult]) -> str:
    parts = [f"{LABELS.get(r.source, r.source)} +{r.added}" for r in results]
    return f"{prefix}: {iso_z(utcnow())} (" + ", ".join(parts) + ")"


def commit_and_report(settings: Settings, logger: Logger, message: str, force: bool) -> str:
    status = gitops.commit_if_changed(settings, logger, message, force=force)
    logger.info(f"git: {status}")
    return status


def finish(
    settings: Settings,
    logger: Logger,
    command: str,
    results: list[SourceResult],
    commit: str,
) -> int:
    for result in results:
        line = result.summary()
        if result.error:
            logger.error(line)
        else:
            logger.info(line)
        for warning in result.warnings:
            logger.warn(f"{result.source}: {warning}")
    record_run(settings, command, results, commit)
    if commit == "push-failed":
        return 3
    if any(result.error for result in results):
        return 1
    return 0


def collect(ctx: Context, funcs: list) -> list[SourceResult]:
    results = []
    for func in funcs:
        try:
            results.append(func(ctx))
        except Exception as exc:  # noqa: BLE001 - keep other sources running
            ctx.logger.error(f"{func.__module__}: {exc}")
            results.append(SourceResult(func.__module__.split(".")[-1], error=str(exc)))
    return results


def cmd_bootstrap(ctx: Context, settings: Settings, do_export: bool = True) -> int:
    results = [
        three_hourly.collect_latest(ctx),
        three_hourly.collect_history(ctx),
    ]
    results.extend(
        collect(
            ctx,
            [
                observation_reports.collect,
                rainfall_grid.collect,
                rain_gauge.collect,
                lightning.collect,
            ],
        )
    )
    if do_export:
        results.extend(exporter.export_all(settings, ctx.logger))
    commit = commit_and_report(settings, ctx.logger, summarize("bootstrap: initial archive", results), force=True)
    return finish(settings, ctx.logger, "bootstrap", results, commit)


def cmd_run(ctx: Context, settings: Settings, names: list[str], do_export: bool = True) -> int:
    results = collect(ctx, [SOURCE_FUNCS[name] for name in names])
    if do_export:
        results.extend(exporter.export_all(settings, ctx.logger))
    force = any(r.added > 0 and r.source in BINARY_SOURCES for r in results)
    commit = commit_and_report(settings, ctx.logger, summarize("data", results), force=force)
    return finish(settings, ctx.logger, "run", results, commit)


def cmd_export(settings: Settings, logger: Logger) -> int:
    results = exporter.export_all(settings, logger)
    for result in results:
        message = result.summary()
        if result.error:
            logger.error(message)
        else:
            logger.info(message)
    return 1 if any(result.error for result in results) else 0


def cmd_verify(settings: Settings, logger: Logger) -> int:
    data = settings.data_dir
    errors = 0
    warnings = 0
    counts: dict[str, int] = {}

    def err(message: str) -> None:
        nonlocal errors
        errors += 1
        logger.error(message)

    def warn(message: str) -> None:
        nonlocal warnings
        warnings += 1
        logger.warn(message)

    def count(source: str, amount: int) -> None:
        counts[source] = counts.get(source, 0) + amount

    for path in sorted((data / "three-hourly").rglob("*.jsonl")):
        seen = set()
        for row in read_jsonl(path, logger):
            if not isinstance(row, dict) or not row.get("stationId") or not row.get("reportTime"):
                err(f"{path}: row missing stationId/reportTime")
                continue
            try:
                parse_iso(row["reportTime"])
            except (TypeError, ValueError):
                err(f"{path}: bad reportTime {row.get('reportTime')!r}")
            key = (row.get("stationId"), row.get("reportTime"))
            if key in seen:
                err(f"{path}: duplicate key {key}")
            seen.add(key)
        count("three-hourly", len(seen))

    for path in sorted((data / "lightning").rglob("*.jsonl")):
        seen = set()
        for record in read_jsonl(path, logger):
            if not isinstance(record, list) or len(record) < 4 or not isinstance(record[0], int):
                err(f"{path}: invalid strike record")
                continue
            key = tuple(record[:4])
            if key in seen:
                err(f"{path}: duplicate strike {key}")
            seen.add(key)
        count("lightning", len(seen))

    for path in sorted((data / "rain-gauge").rglob("*.jsonl")):
        for record in read_jsonl(path, logger):
            if not isinstance(record, dict) or not isinstance(record.get("stations"), list):
                err(f"{path}: invalid rain-gauge snapshot")
            else:
                count("rain-gauge", 1)

    index = data / "observation-reports" / "index.jsonl"
    latest: dict[str, dict] = {}
    seen_index = set()
    for entry in read_jsonl(index, logger):
        if not isinstance(entry, dict) or "_id" not in entry:
            err(f"{index}: invalid index entry")
            continue
        key = (entry.get("_id"), entry.get("revision"))
        if key in seen_index:
            err(f"{index}: duplicate index key {key}")
        seen_index.add(key)
        current = latest.get(entry["_id"])
        if current is None or int(entry.get("revision", 0)) >= int(current.get("revision", 0)):
            latest[entry["_id"]] = entry
    for report_id, entry in sorted(latest.items()):
        target = settings.repo_root / str(entry.get("path", ""))
        if not target.exists():
            err(f"report {report_id}: missing file {entry.get('path')}")
            continue
        if target.stat().st_size != int(entry.get("size", -1)):
            err(f"report {report_id}: size mismatch")
        if sha256_file(target) != entry.get("sha256"):
            err(f"report {report_id}: sha256 mismatch")
        count("observation-reports", 1)

    for path in sorted((data / "observation-reports").rglob("*.pdf")):
        if path.read_bytes()[:5] != observation_reports.PDF_MAGIC:
            err(f"{path}: missing PDF magic")

    days = read_jsonl(data / "rainfall-grid" / "days.jsonl", logger)
    for entry in days:
        if not isinstance(entry, dict) or not rainfall_grid.DATE_RE.match(str(entry.get("date", ""))):
            err(f"rainfall-grid/days.jsonl: invalid entry {entry!r}")
            continue
        target = data / "rainfall-grid" / "raster" / f"{entry['date']}.png"
        if not target.exists():
            err(f"rainfall-grid: missing raster {target.name}")
        count("rainfall-grid", 1)

    for path in sorted((data / "rainfall-grid").rglob("*.png")):
        if path.read_bytes()[:8] != rainfall_grid.PNG_MAGIC:
            err(f"{path}: missing PNG magic")

    for name in ("three-hourly-stations.json", "rain-gauge-stations.json"):
        registry = read_json(data / "meta" / name, default=None)
        if not isinstance(registry, dict):
            err(f"meta/{name}: invalid registry")

    for path in data.rglob("*.jsonl"):
        if path.stat().st_size > 5 * 1024 * 1024:
            warn(f"{path}: day file larger than 5 MB")

    summary = ", ".join(f"{key} {value}" for key, value in sorted(counts.items()))
    print(f"verify: {summary or 'no data'}; {errors} errors, {warnings} warnings")
    return 1 if errors else 0


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--repo-dir", type=Path)
    common.add_argument("--data-dir", type=Path)
    common.add_argument("--var-dir", type=Path)
    common.add_argument("--base-url")
    common.add_argument("--push", action=argparse.BooleanOptionalAction, default=None)
    common.add_argument("--git", dest="git_enabled", action=argparse.BooleanOptionalAction, default=True)
    common.add_argument("--commit-interval-min", type=int)
    common.add_argument("--request-gap", type=float)
    common.add_argument("--no-export", action="store_true", help="skip per-station CSV export")
    common.add_argument("--verbose", action="store_true")

    parser = argparse.ArgumentParser(prog="python -m collector")
    sub = parser.add_subparsers(dest="command", required=True)

    run_parent = argparse.ArgumentParser(add_help=False)
    run_parent.add_argument("--sources", help="comma-separated source names")

    sub.add_parser("bootstrap", parents=[common], help="initial backfill and archive")
    sub.add_parser("run", parents=[common, run_parent], help="poll and archive new data")
    sub.add_parser("export", parents=[common], help="write per-station CSV exports")
    sub.add_parser("verify", parents=[common], help="validate archived files")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logger = Logger(verbose=args.verbose)
    settings = make_settings(args)

    if args.command == "verify":
        return cmd_verify(settings, logger)

    if args.command == "export":
        return cmd_export(settings, logger)

    if args.command == "run":
        names = list(SOURCE_FUNCS)
        if args.sources:
            names = [name.strip() for name in args.sources.split(",") if name.strip()]
        unknown = [name for name in names if name not in SOURCE_FUNCS]
        if unknown:
            logger.error(f"unknown sources: {', '.join(unknown)}")
            return 2
    else:
        names = []

    lock = FileLock(settings.var_dir / "collector.lock")
    if not lock.acquire():
        logger.warn("another collector run holds the lock; skipping")
        return 0

    try:
        http = HttpClient(settings, logger, load_etags(settings))
        ctx = Context(settings, http, logger)
        if args.command == "bootstrap":
            code = cmd_bootstrap(ctx, settings, do_export=not args.no_export)
        else:
            code = cmd_run(ctx, settings, names, do_export=not args.no_export)
        save_state(settings, http)
        return code
    finally:
        lock.release()


if __name__ == "__main__":
    sys.exit(main())
