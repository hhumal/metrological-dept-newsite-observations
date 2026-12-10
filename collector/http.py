from __future__ import annotations

import json
import random
import time
import urllib.error
import urllib.request
from email.utils import parsedate_to_datetime

from .config import Settings
from .util import Logger, iso_z, utcnow


class SourceError(Exception):
    pass


class HttpError(SourceError):
    def __init__(self, message: str, status: int | None = None, retryable: bool = False) -> None:
        super().__init__(message)
        self.status = status
        self.retryable = retryable


RETRYABLE_STATUS = {408, 425, 429, 500, 502, 503, 504}


class HttpClient:
    def __init__(self, settings: Settings, logger: Logger, etags: dict | None = None) -> None:
        self.settings = settings
        self.logger = logger
        self.etags: dict[str, str] = etags if etags is not None else {}
        self.etags_dirty = False
        self._last_request = 0.0

    def _url(self, path: str) -> str:
        if path.startswith("http://") or path.startswith("https://"):
            return path
        return self.settings.base_url.rstrip("/") + "/" + path.lstrip("/")

    def _wait_gap(self) -> None:
        remaining = self.settings.request_gap_s - (time.monotonic() - self._last_request)
        if remaining > 0:
            time.sleep(remaining)
        self._last_request = time.monotonic()

    def get_json(self, path: str, use_etag: bool = True):
        body = self._get(path, use_etag)
        if body is None:
            return None
        try:
            return json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise SourceError(f"{path}: invalid JSON ({exc})") from exc

    def get_bytes(self, path: str, use_etag: bool = False) -> bytes | None:
        return self._get(path, use_etag)

    def _get(self, path: str, use_etag: bool) -> bytes | None:
        url = self._url(path)
        etag = self.etags.get(url) if use_etag else None
        attempts = max(1, self.settings.retries)
        last_error: Exception | None = None

        for attempt in range(attempts):
            self._wait_gap()
            headers = {
                "User-Agent": self.settings.user_agent,
                "Accept": "application/json, image/png, application/pdf, */*",
            }
            if etag:
                headers["If-None-Match"] = etag
            request = urllib.request.Request(url, headers=headers)
            try:
                with urllib.request.urlopen(request, timeout=self.settings.read_timeout) as response:
                    body = response.read()
                    new_etag = response.headers.get("ETag")
                    if use_etag and new_etag:
                        self.etags[url] = new_etag
                        self.etags_dirty = True
                    if not body:
                        raise HttpError(f"{url}: empty response body")
                    return body
            except urllib.error.HTTPError as exc:
                if exc.code == 304:
                    self.logger.debug(f"{path}: 304 not modified")
                    return None
                retryable = exc.code in RETRYABLE_STATUS
                last_error = HttpError(f"{url}: HTTP {exc.code}", status=exc.code, retryable=retryable)
                if not retryable:
                    raise last_error from exc
                delay = self._retry_delay(exc, attempt)
                self.logger.warn(f"{path}: HTTP {exc.code}, retrying in {delay:.1f}s")
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as exc:
                last_error = HttpError(f"{url}: {exc}")
                delay = self._retry_delay(None, attempt)
                self.logger.warn(f"{path}: {exc}, retrying in {delay:.1f}s")
            if attempt < attempts - 1:
                time.sleep(delay)

        raise HttpError(str(last_error or f"{url}: request failed"))

    def _retry_delay(self, exc: urllib.error.HTTPError | None, attempt: int) -> float:
        if exc is not None:
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            if retry_after:
                try:
                    return min(float(retry_after), 300.0)
                except ValueError:
                    try:
                        when = parsedate_to_datetime(retry_after)
                        return max(0.0, min((when - utcnow()).total_seconds(), 300.0))
                    except (TypeError, ValueError):
                        pass
        base = [2.0, 5.0, 10.0][min(attempt, 2)]
        return base + random.uniform(0.0, 1.0)

    def state(self) -> dict:
        return {"etags": self.etags, "savedAt": iso_z(utcnow())}
