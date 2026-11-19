"""CLI for supplementary semantic validation (not a replacement JSON Schema)."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

from .validation import validate_match_result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check PDF-derived Nasaq v1.1 semantic rules. This is not full JSON Schema validation.")
    parser.add_argument("--result", required=True, type=Path, help="Path to a MatchResult JSON file.")
    parser.add_argument("--references", required=True, type=Path, help="Tool-only normalized JSON: service_codes array, providers id-to-record object, portfolios id-to-record object.")
    args = parser.parse_args(argv)
    try:
        result = json.loads(args.result.read_text(encoding="utf-8"))
        references = json.loads(args.references.read_text(encoding="utf-8"))
        if not isinstance(references, dict):
            raise ValueError("References must be a normalized JSON object.")
        required = {"service_codes", "providers", "portfolios"}
        if not required.issubset(references):
            raise ValueError("References must include service_codes, providers, and portfolios.")
    except (OSError, UnicodeError, ValueError) as error:
        print(json.dumps({"ok": False, "input_error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 2
    issues = validate_match_result(result, service_codes=references["service_codes"], providers=references["providers"], portfolios=references["portfolios"])
    print(json.dumps({"ok": not issues, "validation_scope": "supplementary_pdf_semantics_only", "issues": [asdict(issue) for issue in issues]}, ensure_ascii=False, indent=2))
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
