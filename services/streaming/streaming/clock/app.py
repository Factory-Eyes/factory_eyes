"""Simulated global factory clock (LLD §4.3).

- One clock for the whole rig: start time + elapsed real time x speed.
  speed 1 = real time (live demos), 10-60 = faster tests,
  0 = frozen at the start time (fast-forward evaluation runs, where the simulator
  computes global_ts = start + SimPy time on its own).
- Every source gets a small, fixed clock error (skew) so the Time Alignment
  Service has real skew to correct. The skew depends only on the seed and the
  source name, so the same seed always gives the same skews (reproducible runs).

Run with:  uvicorn --factory streaming.clock.app:create_app
"""
import hashlib
import threading
import time

from fastapi import FastAPI
from pydantic import BaseModel, Field

from ..settings import ClockSettings


def skew_us(source: str, seed: int, min_ms: float, max_ms: float) -> int:
    """Deterministic skew in microseconds, magnitude between min_ms and max_ms, random sign."""
    digest = hashlib.sha256(f"{seed}:{source}".encode()).digest()
    fraction = int.from_bytes(digest[:8], "big") / 2**64          # 0 <= fraction < 1
    magnitude_ms = min_ms + fraction * (max_ms - min_ms)
    sign = 1 if digest[8] % 2 == 0 else -1
    return sign * round(magnitude_ms * 1000)


class FactoryClockState:
    def __init__(self, start_us: int | None, speed: float):
        self._lock = threading.Lock()
        self.reset(start_us, speed)

    def reset(self, start_us: int | None, speed: float) -> None:
        with self._lock:
            self.start_us = start_us if start_us is not None else time.time_ns() // 1000
            self.speed = speed
            self._mono0 = time.monotonic()

    def now_us(self) -> int:
        with self._lock:
            return self.start_us + int((time.monotonic() - self._mono0) * self.speed * 1_000_000)


class ControlRequest(BaseModel):
    start_us: int | None = Field(default=None, description="New start time (µs). Omit to restart from 'now'.")
    speed: float | None = Field(default=None, ge=0, description="New speed. Omit to keep the current one.")


def create_app(settings: ClockSettings | None = None) -> FastAPI:
    settings = settings or ClockSettings.from_env()
    state = FactoryClockState(settings.start_us, settings.speed)
    app = FastAPI(title="Factory Eyes Simulated Clock", version="0.1.0")
    app.state.clock = state

    def config() -> dict:
        return {"start_us": state.start_us, "speed": state.speed, "seed": settings.seed,
                "skew_ms_range": [settings.skew_min_ms, settings.skew_max_ms]}

    def source_skew(source: str) -> int:
        return skew_us(source, settings.seed, settings.skew_min_ms, settings.skew_max_ms)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/v1/now")
    def now(source: str | None = None) -> dict:
        """Factory time now. With ?source=..., also that source's skew and skewed time."""
        now_us = state.now_us()
        result = {"now_us": now_us, "speed": state.speed}
        if source:
            s = source_skew(source)
            result |= {"source": source, "skew_us": s, "source_now_us": now_us + s}
        return result

    @app.get("/v1/config")
    def get_config() -> dict:
        return config()

    @app.get("/v1/skew/{source}")
    def get_skew(source: str) -> dict:
        return {"source": source, "skew_us": source_skew(source), "seed": settings.seed}

    @app.post("/v1/control")
    def control(body: ControlRequest) -> dict:
        """Restart the clock at a scenario's start time and/or change its speed."""
        state.reset(body.start_us if body.start_us is not None else state.now_us(),
                    body.speed if body.speed is not None else state.speed)
        return config()

    return app
