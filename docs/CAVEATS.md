# Caveats and known gaps

- **3-hourly history is rolling.** The station-history endpoint returns ~48 observations
  (about 6 days). Anything older is only in this archive if the collector was running.
- **First-seen wins.** If the source revises a 3-hourly report after ingestion, the archive
  keeps the first version; later versions are ignored by the dedupe key.
- **Lightning starts at first run.** The API exposes only a 60-minute window; strikes
  before the first poll are not recoverable. `capped: true` in a response means the server
  truncated the list — the archive records what it received and logs a warning.
- **Rain gauge values are rolling.** `mm24h` is recomputed by the server; snapshots are
  stored when the network state changes, with one baseline per UTC day.
- **Rainfall-grid CSV is not public.** Only the rendered PNG is exposed; the listing's
  advertised CSV (~9.7 MB/day) cannot be downloaded.
- **Observation-report list is short.** The endpoint currently returns 8 records and does
  not paginate; older PDFs are not retrievable.
- **Timezones.** All timestamps are partitioned by UTC date. `totalRfSince830` refers to
  08:30 local time (LKT, UTC+05:30); this is documented from the field name and not
  confirmed with the Department.
- **Site under construction.** The frontend displays an under-construction notice and an
  older endpoint (`/observations/station/{id}`) already returns stale April-2026 data.
  Endpoints can change without notice; each source is isolated so one breakage does not
  stop the others.
- **Not archived:** satellite imagery, citizen reports, radar (pipeline not connected).
- **Not for safety-of-life use.** See [DATA-NOTICE.md](../DATA-NOTICE.md).
