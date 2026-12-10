# Data dictionary

Every JSONL row is one compact JSON object per line. `_v` is the record-format version.
Timestamps are ISO-8601 UTC strings unless stated otherwise. Null is preserved from the
source; no units are converted.

## `data/three-hourly/YYYY/MM/YYYY-MM-DD.jsonl`

One row per station per 3-hourly synoptic report.

| Field | Type | Unit / values | Notes |
|---|---|---|---|
| `_v` | int | `1` | format version |
| `stationId` | string | e.g. `43421` | synoptic station number |
| `stationName` | string | | |
| `district` | string | | |
| `lat`, `lon` | number | degrees | |
| `reportTime` | string | ISO UTC | observation time, `HH:00` or `HH:30` offsets |
| `temperature` | number | °C | dry bulb |
| `rainfall` | number | mm | rainfall in the reporting period |
| `totalRfSince830` | number | mm | cumulative rainfall since 08:30 local time (presumed LKT) |
| `humidity` | number | % | relative humidity |
| `weatherType` | string | e.g. `fairday`, `drizzling`, `cloudy` | opaque source vocabulary |
| `weatherIcon` | string | emoji | presentation value from the source |
| `windDir` | string | compass (`NE`) | |
| `windDirDeg` | number | degrees | present in history rows only |
| `windSpeedKmh` | number | km/h | |
| `cloudOktas` | number | 0–8 | eighths of sky covered |
| `cloudCoverPct` | number | % | present when supplied |
| `mslp` | number | hPa | mean sea-level pressure; null at some stations |
| `dewPoint` | number | °C | |

Dedupe key: `(stationId, reportTime)`. First version seen is kept; later revisions of the
same report are ignored (archive semantics).

## `data/lightning/YYYY/MM/YYYY-MM-DD.jsonl`

Compact arrays in the source order `["t","lat","lon","intens","type","place"]`:

| Index | Field | Type | Notes |
|---|---|---|---|
| 0 | `t` | integer | epoch milliseconds UTC; determines the day file |
| 1 | `lat` | number | degrees |
| 2 | `lon` | number | degrees |
| 3 | `intens` | number | source intensity (negative/positive values; sign carries meaning) |
| 4 | `type` | string | `CG` (cloud-to-ground) or `IC` (intra-cloud) |
| 5 | `place` | string | usually empty |

Dedupe key: `(t, lat, lon, intens)`.

## `data/rain-gauge/YYYY/MM/YYYY-MM-DD.jsonl`

One full-network snapshot per line, written only when the network state changes, plus the
first snapshot of each UTC day.

| Field | Type | Notes |
|---|---|---|
| `_v` | int | `1` |
| `fetchedAt` | string | when the server generated the snapshot |
| `count` | int | stations in the snapshot |
| `stations[]` | array | source station objects, unchanged |

Station object: `id`, `location`, `district`, `river`, `lat`, `lon`, `mm24h` (rolling
24-hour rainfall, mm), `currentMm` (current reading), `lastRecAt` (last record time),
`status` (source status string).

Change signal: sorted `(id, lastRecAt, status)` plus `count`. Values such as `mm24h` that
drift without new records are captured by the daily baseline.

## `data/observation-reports/index.jsonl`

One line per downloaded report revision.

| Field | Notes |
|---|---|
| `_id` | source record id |
| `date` | report date (`YYYY-MM-DD`) used for the filename |
| `fileName` | original server filename |
| `path` | repo-relative path of the PDF |
| `size` | bytes actually downloaded |
| `reportedSize` | size advertised by the listing |
| `sha256` | hash of the PDF |
| `updatedAt` | source updated timestamp |
| `revision` | incrementing integer per `_id` |
| `revisionKey` | `reportedSize:updatedAt`; change triggers re-download |
| `fetchedAt` | ingestion time |

Filename convention: `data/observation-reports/YYYY/YYYY-MM-DD.pdf`. If two records claim
the same date, the second gets `-<id8>.pdf`.

## `data/rainfall-grid/days.jsonl`

Delta log of the daily rainfall-grid listing.

| Field | Notes |
|---|---|
| `date` | `YYYY-MM-DD` |
| `filename` | server CSV name (CSV body is not exposed) |
| `size` | advertised CSV size |
| `mtime` | server modification time |
| `seenAt` | when this listing version was observed |

Raster: `data/rainfall-grid/raster/YYYY-MM-DD.png`.

## `data/meta/three-hourly-stations.json`

`stationId -> {name, district, lat, lon}`, rewritten only when the metadata changes.

## `data/meta/rain-gauge-stations.json`

`id -> {location, district, river, lat, lon}`, rewritten only when the metadata changes.
