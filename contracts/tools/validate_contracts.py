"""Check every schema in contracts/schemas and every example in contracts/examples.

Examples are matched to a schema by file name prefix:
  examples/valid/telemetry-normal.json  -> schemas/telemetry.schema.json
Files in examples/valid must pass; files in examples/invalid must fail.
"""
import json
import pathlib
import sys

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError
from referencing import Registry, Resource

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCHEMA_DIR = ROOT / "schemas"
EXAMPLE_DIR = ROOT / "examples"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


schemas = {
    p.name.removesuffix(".schema.json"): load(p)
    for p in sorted(SCHEMA_DIR.glob("*.schema.json"))
}
registry = Registry().with_resources(
    (s["$id"], Resource.from_contents(s)) for s in schemas.values()
)
failures = 0

# 1. Each schema must itself be a valid JSON Schema
for name, schema in schemas.items():
    try:
        Draft202012Validator.check_schema(schema)
        print(f"schema OK      {name}")
    except SchemaError as e:
        print(f"schema BROKEN  {name}: {e.message}")
        failures += 1


def schema_for(filename):
    for name in sorted(schemas, key=len, reverse=True):
        if filename.startswith(name + "-"):
            return name
    return None


# 2. Valid examples must pass, invalid examples must fail
for kind in ("valid", "invalid"):
    for path in sorted((EXAMPLE_DIR / kind).glob("*.json")):
        name = schema_for(path.name)
        if name is None:
            print(f"NO SCHEMA      {kind}/{path.name}")
            failures += 1
            continue
        validator = Draft202012Validator(schemas[name], registry=registry)
        errors = list(validator.iter_errors(load(path)))
        if kind == "valid" and errors:
            print(f"SHOULD PASS    {kind}/{path.name}: {errors[0].message}")
            failures += 1
        elif kind == "invalid" and not errors:
            print(f"SHOULD FAIL    {kind}/{path.name}")
            failures += 1
        else:
            reason = f"  ({errors[0].message})" if errors else ""
            print(f"ok             {kind}/{path.name}{reason}")

print("\nFAILED" if failures else "\nALL CONTRACTS OK")
sys.exit(1 if failures else 0)
