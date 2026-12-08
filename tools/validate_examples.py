"""Check every example record in common/examples/ against its JSON Schema.

Rule: files named  invalid_*.json  must FAIL validation, all others must PASS.
That proves the schemas accept good records AND catch bad ones.

Run from the project folder:
    python tools/validate_examples.py
Exit code 0 = everything as expected, 1 = at least one surprise.
"""
import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
SCHEMAS = ROOT / "common" / "schemas"
EXAMPLES = ROOT / "common" / "examples"


def load(path: Path):
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def schema_for(doc) -> str:
    """Pick the schema from the record's 'kind' (a batch has 'records' instead)."""
    if isinstance(doc, dict) and "records" in doc:
        return "batch"
    if isinstance(doc, dict):
        return doc.get("kind", "unknown")
    return "unknown"


def main() -> int:
    validators = {}
    for p in SCHEMAS.glob("*.schema.json"):
        schema = load(p)
        Draft202012Validator.check_schema(schema)  # the schema itself must be valid
        validators[p.name.removesuffix(".schema.json")] = Draft202012Validator(schema)

    surprises = 0
    for path in sorted(EXAMPLES.glob("*.json")):
        doc = load(path)
        name = schema_for(doc)
        expect_valid = not path.name.startswith("invalid_")
        v = validators.get(name)
        errors = [] if v is None else sorted(v.iter_errors(doc), key=lambda e: list(e.path))
        if v is None:
            errors = [f"no schema for kind '{name}'"]
        is_valid = not errors

        if is_valid == expect_valid:
            status = "OK  "
        else:
            status = "FAIL"
            surprises += 1
        expected = "valid" if expect_valid else "invalid"
        reason = ""
        if errors:
            e = errors[0]
            reason = e if isinstance(e, str) else f"{'/'.join(map(str, e.path)) or '(top)'}: {e.message}"
        print(f"{status} {path.name:42s} expected {expected:7s} schema={name:13s} {reason}")

    print()
    print("All examples behaved as expected." if surprises == 0 else f"{surprises} example(s) did NOT behave as expected.")
    return 0 if surprises == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
