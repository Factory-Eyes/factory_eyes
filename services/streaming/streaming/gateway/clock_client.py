"""The gateway's view of the factory clock, used for gateway.ingest_ts.

The gateway asks the clock service for the time once, then counts forward
locally (at the clock's speed) and re-syncs every 30 s, like NTP does.
If no clock service is configured or it can't be reached, it uses the wall clock.
"""
import logging
import time
from typing import Protocol

import httpx

logger = logging.getLogger("gateway.clock")


class FactoryClock(Protocol):
    def now_us(self) -> int: ...


class WallClock:
    def now_us(self) -> int:
        return time.time_ns() // 1000


class ClockServiceClient:
    RESYNC_S = 30.0

    def __init__(self, url: str):
        self.url = url.rstrip("/")
        self._base_us: int | None = None
        self._base_mono = 0.0
        self._speed = 1.0

    def _sync(self) -> None:
        try:
            data = httpx.get(f"{self.url}/v1/now", timeout=2.0).json()
            self._base_us = int(data["now_us"])
            self._speed = float(data["speed"])
            self._base_mono = time.monotonic()
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:  # keep the last sync, or fall back to the wall clock
            logger.warning("clock service not reachable (%s)", exc)
            if self._base_us is None:
                self._base_us = WallClock().now_us()
                self._base_mono = time.monotonic()
                self._speed = 1.0

    def now_us(self) -> int:
        if self._base_us is None or time.monotonic() - self._base_mono > self.RESYNC_S:
            self._sync()
        elapsed = time.monotonic() - self._base_mono
        return self._base_us + int(elapsed * self._speed * 1_000_000)
