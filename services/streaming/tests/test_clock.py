from fastapi.testclient import TestClient

from streaming.clock.app import create_app, skew_us
from streaming.settings import ClockSettings

START = 1_786_806_540_000_000


def make_client(speed: float = 0.0, seed: int = 42) -> TestClient:
    return TestClient(create_app(ClockSettings(start_us=START, speed=speed, seed=seed,
                                               skew_min_ms=20, skew_max_ms=300)))


def test_same_seed_same_skew_and_within_range():
    sources = [f"sim.telemetry.EXT_ELSW_0{i}" for i in range(1, 5)] + ["vision.edge-01"]
    first = [skew_us(s, 42, 20, 300) for s in sources]
    assert first == [skew_us(s, 42, 20, 300) for s in sources]     # reproducible
    assert all(20_000 <= abs(v) <= 300_000 for v in first)           # tens to hundreds of ms
    assert len(set(first)) == len(first)                             # each source different


def test_different_seed_gives_different_skews():
    assert skew_us("vision.edge-01", 42, 20, 300) != skew_us("vision.edge-01", 7, 20, 300)


def test_speed_zero_freezes_the_clock_at_start():
    client = make_client(speed=0)
    assert client.get("/v1/now").json()["now_us"] == START


def test_now_with_source_adds_that_source_skew():
    client = make_client(speed=0)
    data = client.get("/v1/now", params={"source": "vision.edge-01"}).json()
    assert data["skew_us"] == skew_us("vision.edge-01", 42, 20, 300)
    assert data["source_now_us"] == START + data["skew_us"]


def test_clock_moves_at_its_speed():
    import time
    client = make_client(speed=60)
    t0 = client.get("/v1/now").json()["now_us"]
    time.sleep(0.2)
    t1 = client.get("/v1/now").json()["now_us"]
    assert 0.2 * 60 * 1e6 * 0.8 < t1 - t0 < 0.2 * 60 * 1e6 * 2      # about 12 s of factory time


def test_control_restarts_the_clock_for_a_scenario():
    client = make_client(speed=1)
    cfg = client.post("/v1/control", json={"start_us": START + 3_600_000_000, "speed": 0}).json()
    assert cfg["speed"] == 0
    assert client.get("/v1/now").json()["now_us"] == START + 3_600_000_000
