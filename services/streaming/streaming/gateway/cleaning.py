"""Replace NaN and Infinity with None.

JSON has no NaN, but Python's json module accepts it, so a sensor that sends NaN
would otherwise reach Kafka as invalid JSON and break every consumer.
"""
import math
from typing import Any


def clean_non_finite(value: Any, path: str = "") -> tuple[Any, list[str]]:
    """Return (cleaned copy, flags). One flag per replaced value, e.g. 'nan_clipped:payload.readings.x'."""
    flags: list[str] = []

    def walk(v: Any, p: str) -> Any:
        if isinstance(v, float) and not math.isfinite(v):
            flags.append(f"nan_clipped:{p}")
            return None
        if isinstance(v, dict):
            return {k: walk(item, f"{p}.{k}" if p else str(k)) for k, item in v.items()}
        if isinstance(v, list):
            return [walk(item, f"{p}[{i}]") for i, item in enumerate(v)]
        return v

    return walk(value, path), flags
