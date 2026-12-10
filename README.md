# metrological-dept-newsite-observations

Unofficial, continuous archive of the public weather observations published by the
**Department of Meteorology, Sri Lanka** at <https://meteo.gov.lk/observations>.

The collector polls the site's public JSON endpoints and commits new data here, so the
archive grows in git history. It is not affiliated with or endorsed by the Department.

## Datasets

| Dataset | Source endpoint | Cadence | Archive path |
|---|---|---|---|
| 3-hourly station observations (24 stations) | `/api/observations/three-hourly/latest` | every 10 min | `data/three-hourly/YYYY/MM/YYYY-MM-DD.jsonl` |
| Station backfill (rolling ~6 days) | `/api/observations/three-hourly/station/{id}` | once at bootstrap | same as above |
| Daily observation-report PDFs | `/api/observation-reports/public` | daily | `data/observation-reports/YYYY/YYYY-MM-DD.pdf` + `index.jsonl` |
| 24-hour rainfall map PNGs | `/api/observations/rainfall-grid` | daily | `data/rainfall-grid/raster/YYYY-MM-DD.png` + `days.jsonl` |
| Rain-gauge network snapshots (111 stations) | `/api/rain-gauge/public/latest` | every 10 min, changes only | `data/rain-gauge/YYYY/MM/YYYY-MM-DD.jsonl` |
| Lightning strikes (60-min window) | `/api/lightning/public/recent` | every 10 min | `data/lightning/YYYY/MM/YYYY-MM-DD.jsonl` |

Station metadata lives in `data/meta/`. Every JSONL row is compact JSON on one line;
see [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md).

## Quickstart

```bash
python -m collector bootstrap --no-push   # one-time backfill, ~90 requests
python -m collector run --no-push         # poll for new data
python -m collector verify                # validate every archived file
python -m unittest discover -s tests -v   # unit tests, no network
```

Requires Python 3.10+ and git. No third-party packages.

## How it works

- **Append-only.** Each source dedupes against keys already on disk, so re-running is safe.
- **Hourly commits.** Runs accumulate files; the collector commits at most once an hour, and
  immediately when a new PDF or rainfall PNG arrives. `git` history is the ingestion log.
- **Per-source isolation.** A failing endpoint is logged and skipped; other sources continue.
- **Polite polling.** Identifying User-Agent, 0.5 s gap between requests, ETag conditional
  requests, and a fixed 10-minute cadence. The server allows 20,000 requests per 15 minutes.
- **VPS-ready.** `scripts/install.sh` provisions a Debian/Ubuntu host with a systemd timer.
  See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Growth

Structured data is roughly 1–2 MB per month; PDFs add ~350 KB/day and rainfall PNGs
~50 KB/day. A year of archiving is on the order of 150–200 MB.

## Documentation

- [API reference](docs/API.md)
- [Data dictionary](docs/DATA_DICTIONARY.md)
- [Deployment](docs/DEPLOYMENT.md)
- [Caveats and known gaps](docs/CAVEATS.md)
- [Data notice](DATA-NOTICE.md)

The MIT [licence](LICENSE) covers the collector code only; the archived data remains the
property of the Department of Meteorology, Sri Lanka. Do not use this archive for
safety-of-life decisions.
