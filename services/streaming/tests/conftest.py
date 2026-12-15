import copy
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from streaming.gateway.app import create_app
from streaming.settings import GatewaySettings

REPO_ROOT = Path(__file__).resolve().parents[3]
EXAMPLES = REPO_ROOT / "contracts" / "examples" / "valid"


class FakePublisher:
    """Stands in for Kafka. Set .up = False to simulate an outage."""

    def __init__(self):
        self.up = True
        self.sent: list[tuple[str, str | None, dict]] = []

    def send_batch(self, messages, timeout_s):
        if not self.up:
            return [False] * len(messages)
        for topic, key, value in messages:
            self.sent.append((topic, key, json.loads(value)))
        return [True] * len(messages)


class FixedClock:
    def __init__(self, now_us: int = 1_786_806_541_000_000):
        self.value = now_us

    def now_us(self) -> int:
        return self.value


def load_example(name: str) -> dict:
    return copy.deepcopy(json.loads((EXAMPLES / name).read_text(encoding="utf-8")))


@pytest.fixture
def publisher():
    return FakePublisher()


@pytest.fixture
def gateway(publisher):
    settings = GatewaySettings(
        gateway_id="gateway-test",
        kafka_bootstrap="unused:9092",
        contracts_dir=REPO_ROOT / "contracts" / "schemas",
        buffer_path=":memory:",
        buffer_max=100,
        batch_max=50,
        allowed_types=("telemetry", "shift-events", "vision"),
        clock_url=None,
    )
    app = create_app(settings, publisher=publisher, clock=FixedClock(), start_forwarder=False)
    with TestClient(app) as client:
        yield client


@pytest.fixture
def telemetry_event():
    return load_example("telemetry-production.json")
