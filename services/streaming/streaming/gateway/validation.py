"""Check events against the Kafka contracts in contracts/schemas."""
import json
from dataclasses import dataclass
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

# Which envelope field becomes the Kafka message key (contracts/topics.md)
KEY_FIELD = {
    "telemetry": "machine_id",
    "vision": "line_id",
    "shift-events": "line_id",
    "aligned-context": "line_id",
    "recommendations": "line_id",
    "dead-letter": "source",
}


@dataclass(frozen=True)
class Verdict:
    ok: bool
    reason_code: str | None = None
    detail: str | None = None


class ContractValidator:
    def __init__(self, schema_dir: Path, allowed_types: tuple[str, ...]):
        schemas = {
            p.name.removesuffix(".schema.json"): json.loads(p.read_text(encoding="utf-8"))
            for p in Path(schema_dir).glob("*.schema.json")
        }
        if not schemas:
            raise RuntimeError(f"No *.schema.json files found in {schema_dir}")
        registry = Registry().with_resources(
            (s["$id"], Resource.from_contents(s)) for s in schemas.values()
        )
        self.validators = {
            name: Draft202012Validator(schema, registry=registry) for name, schema in schemas.items()
        }
        self.allowed_types = allowed_types

    def check(self, event: object) -> Verdict:
        if not isinstance(event, dict):
            return Verdict(False, "schema_invalid", "event must be a JSON object")
        if "global_ts" not in event:
            return Verdict(False, "missing_global_ts", "'global_ts' is a required property")
        event_type = event.get("event_type")
        if event_type not in self.allowed_types or event_type not in self.validators:
            return Verdict(False, "unknown_event_type",
                           f"event_type {event_type!r} is not accepted by the gateway "
                           f"(allowed: {', '.join(self.allowed_types)})")
        errors = sorted(self.validators[event_type].iter_errors(event), key=lambda e: list(e.path))
        if errors:
            first = errors[0]
            where = ".".join(str(p) for p in first.path) or "(event)"
            return Verdict(False, "schema_invalid", f"{where}: {first.message}")
        return Verdict(True)

    def is_valid(self, event: dict, schema_name: str) -> bool:
        """Used by tests to check the gateway's own output (e.g. dead-letter events)."""
        return self.validators[schema_name].is_valid(event)
