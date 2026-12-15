"""Edge gateway: the single door from the factory floor into Kafka (LLD §4.3, §9.1).

POST /v1/events  one envelope or a list of envelopes (a batch)
  1. drop any 'gateway' block the producer sent (only the gateway may write it)
  2. replace NaN / Infinity with null and flag them
  3. reject events without global_ts, with an unknown event_type, or that break the contract
     -> they go to the dead-letter topic with the reason
  4. add gateway.ingest_ts (factory clock, no skew), gateway_id and quality_flags
  5. write everything to the outbox; the forwarder sends it to Kafka
GET /health      liveness, buffer depth and whether Kafka deliveries are succeeding

Run with:  uvicorn --factory streaming.gateway.app:create_app
"""
import json
import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from ..settings import GatewaySettings
from .cleaning import clean_non_finite
from .clock_client import ClockServiceClient, FactoryClock, WallClock
from .outbox import Outbox
from .publisher import Forwarder, KafkaPublisher, Publisher
from .validation import KEY_FIELD, ContractValidator

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("gateway")

PROVENANCES = {"mvtec", "synthetic", "elsewedy", "mixed", "unknown"}
MAX_RAW_CHARS = 10_000


def _dumps(obj: dict) -> bytes:
    return json.dumps(obj, allow_nan=False, separators=(",", ":")).encode("utf-8")


def make_dead_letter(original: object, reason_code: str, detail: str,
                     ingest_us: int, gateway_id: str) -> dict:
    """Wrap a rejected event so it is itself a valid dead-letter event."""
    src = original if isinstance(original, dict) else {}
    ts = src.get("global_ts")
    line_id = src.get("line_id")
    machine_id = src.get("machine_id")
    scenario_id = src.get("scenario_id")
    return {
        "event_id": str(uuid.uuid4()),
        "event_type": "dead-letter",
        "schema_version": "1.0",
        "global_ts": ts if isinstance(ts, int) and 946684800000000 <= ts <= 4102444800000000 else ingest_us,
        "source": gateway_id,
        "scenario_id": scenario_id if isinstance(scenario_id, str) and len(scenario_id) <= 100 else None,
        "provenance": src.get("provenance") if src.get("provenance") in PROVENANCES else "unknown",
        "line_id": line_id if isinstance(line_id, str) and 0 < len(line_id) <= 50 else "unknown",
        "machine_id": machine_id if isinstance(machine_id, str) and len(machine_id) <= 50 else None,
        "payload": {
            "reason_code": reason_code,
            "reason_detail": detail,
            "original_topic": src.get("event_type") if isinstance(src.get("event_type"), str) else None,
            "original": original,
        },
        "gateway": {"ingest_ts": ingest_us, "gateway_id": gateway_id, "quality_flags": []},
    }


def create_app(settings: GatewaySettings | None = None, publisher: Publisher | None = None,
               clock: FactoryClock | None = None, start_forwarder: bool = True) -> FastAPI:
    settings = settings or GatewaySettings.from_env()
    validator = ContractValidator(settings.contracts_dir, settings.allowed_types)
    outbox = Outbox(settings.buffer_path)
    publisher = publisher or KafkaPublisher(settings.kafka_bootstrap)
    clock = clock or (ClockServiceClient(settings.clock_url) if settings.clock_url else WallClock())
    forwarder = Forwarder(outbox, publisher)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if start_forwarder:
            forwarder.start()
        logger.info("gateway %s started, %d events already buffered", settings.gateway_id, outbox.count())
        yield
        forwarder.stop()

    app = FastAPI(title="Factory Eyes Edge Gateway", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.validator = validator
    app.state.outbox = outbox
    app.state.forwarder = forwarder

    def dead_letter_row(original: object, code: str, detail: str, ingest_us: int):
        dl = make_dead_letter(original, code, detail, ingest_us, settings.gateway_id)
        return ("dead-letter", settings.gateway_id, _dumps(dl))

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "gateway_id": settings.gateway_id,
                "buffered": outbox.count(), "kafka_ok": forwarder.kafka_ok}

    @app.post("/v1/events")
    async def ingest(request: Request):
        raw = await request.body()
        ingest_us = clock.now_us()
        try:
            body = json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            text = raw.decode("utf-8", errors="replace")[:MAX_RAW_CHARS]
            outbox.add_many([dead_letter_row(text, "bad_json", str(exc), ingest_us)])
            raise HTTPException(status_code=400, detail=f"Body is not valid JSON: {exc}") from exc

        events = body if isinstance(body, list) else [body]
        if len(events) > settings.batch_max:
            raise HTTPException(status_code=413, detail=f"Batch too large (max {settings.batch_max} events)")
        if outbox.count() + len(events) > settings.buffer_max:
            # Back-pressure: refuse instead of silently dropping. The sender should retry later.
            return JSONResponse(status_code=503, headers={"Retry-After": "5"},
                                content={"detail": "Gateway buffer is full, retry later"})

        rows, results = [], []
        for index, event in enumerate(events):
            if isinstance(event, dict):
                event.pop("gateway", None)
            cleaned, flags = clean_non_finite(event)
            verdict = validator.check(cleaned)
            if verdict.ok:
                cleaned["gateway"] = {"ingest_ts": ingest_us, "gateway_id": settings.gateway_id,
                                      "quality_flags": flags}
                key = cleaned.get(KEY_FIELD[cleaned["event_type"]])
                rows.append((cleaned["event_type"], key, _dumps(cleaned)))
                results.append({"index": index, "status": "accepted", "event_id": cleaned["event_id"]})
            else:
                rows.append(dead_letter_row(cleaned, verdict.reason_code, verdict.detail, ingest_us))
                results.append({"index": index, "status": "rejected",
                                "reason_code": verdict.reason_code, "detail": verdict.detail})
                logger.info("rejected event %d: %s %s", index, verdict.reason_code, verdict.detail)

        outbox.add_many(rows)
        accepted = sum(r["status"] == "accepted" for r in results)
        return {"accepted": accepted, "rejected": len(results) - accepted, "results": results}

    return app
