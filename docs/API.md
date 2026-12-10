# API reference

All endpoints are public `GET` requests on `https://meteo.gov.lk/api`, no authentication.
They back the site's React frontend at <https://meteo.gov.lk/observations>.

Server behaviour observed on 2026-12-10:

- `ETag` is returned; `If-None-Match` yields `304 Not Modified`.
- Rate limit: `20000` requests per `900` seconds (`RateLimit-*` headers).
- `robots.txt` disallows `/api/` for crawlers. This project polls at a low fixed cadence
  with an identifying User-Agent; see [DATA-NOTICE.md](../DATA-NOTICE.md).

## `GET /observations/three-hourly/latest`

Array of the latest 3-hourly report per synoptic station (24 stations, ~8 KB).

```json
[{
  "stationId": "43421",
  "stationName": "Anuradhapura",
  "district": "Anuradhapura",
  "lat": 8.3114, "lon": 80.4037,
  "temperature": 25.9, "rainfall": 0, "totalRfSince830": 0,
  "humidity": 89, "weatherType": "fairday", "weatherIcon": "☀️",
  "windDir": "NE", "windSpeedKmh": 6.48,
  "cloudOktas": 0, "mslp": 1013.2, "dewPoint": 23.6,
  "reportTime": "2026-12-10T03:00:00.000Z"
}]
```

## `GET /observations/three-hourly/station/{stationId}`

Up to 48 recent observations for one station (rolling ~6 days). Rows contain camelCase
fields plus snake_case duplicates; the collector keeps the camelCase form. Used for
bootstrap backfill only.

## `GET /observation-reports/public`

Array of daily observation-report records (currently 8, no pagination).

```json
[{"_id":"6b1a...","date":"2026-12-09","fileName":"2026.12.09.pdf",
  "size":352788,"title":"Daily Observations Report","updatedAt":"2026-12-10T02:44:11.224Z"}]
```

## `GET /observation-reports/{_id}/file`

Raw PDF (`application/pdf`, ~340–800 KB). The only way to fetch a report body.

## `GET /observations/rainfall-grid`

Listing of daily rainfall-grid files (currently 57 days). The referenced CSV (~9.7 MB) is
not exposed; only the rendered raster is available.

```json
{"count":57,"days":[{"date":"2026-12-08","filename":"2026-12-08_RFdata.csv",
  "size":9701545,"mtime":"2026-12-09T05:59:06.000Z"}]}
```

## `GET /observations/rainfall-grid/{YYYY-MM-DD}/raster.png`

Rendered daily rainfall map PNG (~47 KB). Returns `404` for unknown dates.

## `GET /rain-gauge/public/latest`

Snapshot of the live rain-gauge network (111 stations).

```json
{"fetchedAt":"2026-12-10T04:37:00.824Z","count":111,"invalidTimestamps":12,
 "stations":[{"id":"ARGKALU05","location":"Gilimale","district":"Rathnapura",
   "river":"Kalu Ganga","lat":6.73914,"lon":80.44607,"mm24h":57,"currentMm":0,
   "lastRecAt":"2026-12-10T04:30:00.000Z","status":""}]}
```

## `GET /lightning/public/recent`

Strikes in a sliding 60-minute window.

```json
{"now":"2026-12-10T04:46:24.819Z","since":"2026-12-10T03:46:24.819Z","windowMin":60,
 "latestStrikeAt":"2026-12-10T04:45:17.000Z","count":107,"capped":false,
 "fields":["t","lat","lon","intens","type","place"],
 "strikes":[[1796877917000,4.959,78.019,-98.6,"IC",""]]}
```

`fields` is validated on every poll; a layout change fails the source instead of writing
bad records.

## Not archived

- `/observations/station/{id}` — older Mongo archive, only covers April 2026; stale.
- `/citizen-reports/public` — citizen submissions, out of scope.
- Satellite imagery (`/satellite/*`) — too large for a git archive, out of scope.
- Radar imagery — the site says the radar pipeline is not connected yet.
