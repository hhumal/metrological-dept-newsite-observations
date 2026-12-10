# Data notice

The files under `data/` are weather observations published by the
**Department of Meteorology, Sri Lanka** (https://meteo.gov.lk). They are
archived here for public-interest preservation, research and education.

- The data remains the property of the Department of Meteorology, Sri Lanka.
  No licence is granted or implied over the data by this repository.
- This project is unofficial and is not affiliated with or endorsed by the
  Department of Meteorology.
- Archived observations are raw and unverified. Do not use them for
  safety-of-life, aviation, marine or emergency decisions. Always consult the
  Department's official warnings and forecasts.
- The collector reads endpoints under `https://meteo.gov.lk/api/`. The site's
  `robots.txt` disallows `/api/` for crawlers; this project accesses those
  endpoints at a low, fixed cadence (10 minutes) with an identifying
  User-Agent and a request gap, because they are the same public endpoints the
  site's own frontend uses. If the Department asks for changes or removal,
  the maintainers will comply.
- To request removal of any archived data, open an issue in this repository.

The MIT licence in `LICENSE` covers the collector code only, not the data.
