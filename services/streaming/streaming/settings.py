"""Settings read from environment variables, with safe defaults for local runs and tests.

An empty variable counts as "not set" (compose passes missing .env values as "").
"""
import os
from dataclasses import dataclass
from pathlib import Path


def _default_contracts_dir() -> str:
    """Find contracts/schemas by walking up from this file.

    Works both in the repo (Factory_Eyes/contracts/schemas) and in the image
    (/app/contracts/schemas), whose folder depths differ.
    """
    for parent in Path(__file__).resolve().parents:
        candidate = parent / "contracts" / "schemas"
        if candidate.is_dir():
            return str(candidate)
    return "/app/contracts/schemas"


def _env(name: str, default: str) -> str:
    return os.environ.get(name) or default


@dataclass(frozen=True)
class GatewaySettings:
    gateway_id: str
    kafka_bootstrap: str
    contracts_dir: Path
    buffer_path: str
    buffer_max: int
    batch_max: int
    allowed_types: tuple[str, ...]
    clock_url: str | None

    @classmethod
    def from_env(cls) -> "GatewaySettings":
        return cls(
            gateway_id=_env("GATEWAY_ID", "gateway-01"),
            kafka_bootstrap=_env("KAFKA_BOOTSTRAP", "kafka:9092"),
            contracts_dir=Path(_env("CONTRACTS_DIR", _default_contracts_dir())),
            buffer_path=_env("GATEWAY_BUFFER_PATH", "/data/buffer.db"),
            buffer_max=int(_env("GATEWAY_BUFFER_MAX", "1000000")),
            batch_max=int(_env("GATEWAY_BATCH_MAX", "5000")),
            allowed_types=tuple(
                t.strip() for t in _env("GATEWAY_ALLOWED_TYPES", "telemetry,shift-events,vision").split(",")
                if t.strip()
            ),
            clock_url=os.environ.get("CLOCK_URL") or None,
        )


@dataclass(frozen=True)
class ClockSettings:
    start_us: int | None
    speed: float
    seed: int
    skew_min_ms: float
    skew_max_ms: float

    @classmethod
    def from_env(cls) -> "ClockSettings":
        start = os.environ.get("CLOCK_START_US")
        return cls(
            start_us=int(start) if start else None,
            speed=float(_env("CLOCK_SPEED", "1")),
            seed=int(_env("CLOCK_SEED", "42")),
            skew_min_ms=float(_env("CLOCK_SKEW_MIN_MS", "20")),
            skew_max_ms=float(_env("CLOCK_SKEW_MAX_MS", "300")),
        )