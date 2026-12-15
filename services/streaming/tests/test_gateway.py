"""Edge gateway behaviour (plan W2 'done when' + LLD §16.2 'Edge gateway' row)."""
from tests.conftest import load_example


def drain(client):
    return client.app.state.forwarder.drain_once()


def test_valid_event_is_accepted_stamped_and_sent(gateway, publisher, telemetry_event):
    r = gateway.post("/v1/events", json=telemetry_event)
    assert r.status_code == 200
    assert r.json()["accepted"] == 1
    assert drain(gateway) == 1
    topic, key, sent = publisher.sent[0]
    assert topic == "telemetry"
    assert key == "EXT_ELSW_01"                                   # key = machine_id
    assert sent["global_ts"] == telemetry_event["global_ts"]      # source time is kept
    assert sent["gateway"] == {"ingest_ts": 1_786_806_541_000_000,
                               "gateway_id": "gateway-test", "quality_flags": []}


def test_event_without_global_ts_is_rejected_and_dead_lettered(gateway, publisher, telemetry_event):
    del telemetry_event["global_ts"]
    r = gateway.post("/v1/events", json=telemetry_event)
    assert r.json()["results"][0]["reason_code"] == "missing_global_ts"
    drain(gateway)
    topics = [t for t, _, _ in publisher.sent]
    assert topics == ["dead-letter"]                              # never reaches 'telemetry'
    dead = publisher.sent[0][2]
    assert dead["payload"]["reason_code"] == "missing_global_ts"
    assert gateway.app.state.validator.is_valid(dead, "dead-letter")   # follows its own contract


def test_contract_violation_is_dead_lettered_with_reason(gateway, publisher, telemetry_event):
    telemetry_event["payload"]["machine_state"] = "RUNNING"
    r = gateway.post("/v1/events", json=telemetry_event)
    result = r.json()["results"][0]
    assert result["reason_code"] == "schema_invalid"
    assert "machine_state" in result["detail"]


def test_label_columns_are_rejected(gateway, telemetry_event):
    telemetry_event["payload"]["readings"]["health_index"] = 0.4
    r = gateway.post("/v1/events", json=telemetry_event)
    assert r.json()["results"][0]["reason_code"] == "schema_invalid"


def test_nan_is_replaced_and_flagged(gateway, publisher, telemetry_event):
    import json
    telemetry_event["payload"]["readings"]["melt_pressure_bar"] = float("nan")
    body = json.dumps(telemetry_event)            # Python writes NaN, like a sloppy sensor would
    assert "NaN" in body
    r = gateway.post("/v1/events", content=body, headers={"Content-Type": "application/json"})
    assert r.json()["accepted"] == 1
    drain(gateway)
    sent = publisher.sent[0][2]
    assert sent["payload"]["readings"]["melt_pressure_bar"] is None
    assert sent["gateway"]["quality_flags"] == ["nan_clipped:payload.readings.melt_pressure_bar"]


def test_batch_with_good_and_bad_events(gateway, publisher, telemetry_event):
    bad = load_example("telemetry-production.json")
    del bad["global_ts"]
    vision = load_example("vision-defective.json")
    r = gateway.post("/v1/events", json=[telemetry_event, bad, vision])
    assert (r.json()["accepted"], r.json()["rejected"]) == (2, 1)
    drain(gateway)
    assert [t for t, _, _ in publisher.sent] == ["telemetry", "dead-letter", "vision"]


def test_topics_not_produced_at_the_edge_are_refused(gateway):
    rec = load_example("recommendations-inspection.json")
    r = gateway.post("/v1/events", json=rec)
    assert r.json()["results"][0]["reason_code"] == "unknown_event_type"


def test_producer_cannot_fake_the_gateway_block(gateway, publisher, telemetry_event):
    telemetry_event["gateway"] = {"ingest_ts": 1, "gateway_id": "fake", "quality_flags": []}
    gateway.post("/v1/events", json=telemetry_event)
    drain(gateway)
    assert publisher.sent[0][2]["gateway"]["gateway_id"] == "gateway-test"


def test_bad_json_returns_400_and_is_dead_lettered(gateway, publisher):
    r = gateway.post("/v1/events", content="{not json", headers={"Content-Type": "application/json"})
    assert r.status_code == 400
    drain(gateway)
    assert publisher.sent[0][2]["payload"]["reason_code"] == "bad_json"


def test_kafka_outage_buffers_and_replays_in_order_without_loss(gateway, publisher):
    publisher.up = False                                          # Kafka is down
    events = []
    for i in range(5):
        e = load_example("telemetry-production.json")
        e["event_id"] = f"00000000-0000-4000-8000-00000000000{i}"
        e["global_ts"] += i * 5_000_000
        events.append(e)
    assert gateway.post("/v1/events", json=events).json()["accepted"] == 5
    assert drain(gateway) == 0                                    # nothing delivered...
    assert gateway.get("/health").json()["buffered"] == 5         # ...but nothing lost
    assert gateway.get("/health").json()["kafka_ok"] is False

    publisher.up = True                                           # Kafka is back
    assert drain(gateway) == 5
    assert [m["event_id"] for _, _, m in publisher.sent] == [e["event_id"] for e in events]
    assert gateway.get("/health").json()["buffered"] == 0


def test_full_buffer_refuses_with_503(gateway, publisher, telemetry_event):
    publisher.up = False
    batch = [load_example("telemetry-production.json") for _ in range(50)]
    assert gateway.post("/v1/events", json=batch).status_code == 200
    assert gateway.post("/v1/events", json=batch).status_code == 200      # 100 = buffer_max
    r = gateway.post("/v1/events", json=[telemetry_event])
    assert r.status_code == 503
    assert r.headers["Retry-After"] == "5"


def test_batch_too_large_returns_413(gateway, telemetry_event):
    r = gateway.post("/v1/events", json=[telemetry_event] * 51)
    assert r.status_code == 413
