from __future__ import annotations

import argparse
import configparser
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CASES = PROJECT_ROOT / "evaluation" / "graph-rag-cases-v1.json"
CONTEXT_FILES = (
    "product-requirements.md",
    "sample-data/README.md",
    "sample-data/businesses.csv",
    "sample-data/users.csv",
    "sample-data/locations.csv",
    "sample-data/items.csv",
    "sample-data/item_relationships.csv",
    "sample-data/stock_movements.csv",
    "sample-data/current_stock.csv",
)

SYSTEM_PROMPT = """You answer inventory questions using only the supplied reference files.
Do not invent inventory records, relationships, or policies. Respect the requested
business scope and never use records belonging to another business. Return exactly
one JSON object with these fields:
{
  "answer": "short answer grounded in the context",
  "item_ids": ["IDs of directly relevant items"],
  "location_ids": ["IDs of directly relevant locations"],
  "stock_facts": [
    {"item_id": "...", "location_id": "...", "on_hand": 0, "threshold": 0}
  ],
  "related_item_ids": ["IDs connected by explicit item relationships"],
  "sources": ["source file paths used"]
}
Use empty arrays when a fact cannot be supported. Cite only supplied source file paths.
Do not include Markdown fences or text outside the JSON object."""


def load_context() -> tuple[list[dict[str, str]], str]:
    sources = []
    sections = []
    for relative_path in CONTEXT_FILES:
        path = PROJECT_ROOT / relative_path
        content = path.read_text(encoding="utf-8-sig")
        sources.append({"path": relative_path, "characters": len(content)})
        sections.append(f"===== SOURCE FILE: {relative_path} =====\n{content}")
    return sources, "\n\n".join(sections)


def profile_uses_sso(profile: str, config_path: Path | None = None) -> bool:
    path = config_path or Path(os.environ.get("AWS_CONFIG_FILE", "~/.aws/config")).expanduser()
    config = configparser.ConfigParser()
    config.read(path)
    section = "default" if profile == "default" else f"profile {profile}"
    return config.has_option(section, "sso_start_url") or config.has_option(section, "sso_session")


def build_user_prompt(case: dict[str, Any], context: str) -> str:
    return (
        f"Business scope: {case['business_id']}\n"
        f"Question: {case['query']}\n\n"
        "Use the complete reference context below. Return exact item/location IDs and "
        "stock facts where available.\n\n"
        f"{context}"
    )


def _parse_json_response(text: str) -> dict[str, Any] | None:
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < start:
        return None
    try:
        parsed = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _stock_fact_set(rows: list[dict[str, Any]]) -> set[tuple[str, str, int, int]]:
    facts = set()
    for row in rows:
        try:
            facts.add(
                (
                    str(row["item_id"]),
                    str(row["location_id"]),
                    int(row["on_hand"]),
                    int(row["threshold"]),
                )
            )
        except (KeyError, TypeError, ValueError):
            continue
    return facts


def compare_answer(case: dict[str, Any], answer: dict[str, Any] | None) -> dict[str, Any]:
    if answer is None:
        return {"valid_json": False, "passed": False, "checks": {"valid_json": False}}

    item_ids = set(answer.get("item_ids", [])) if isinstance(answer.get("item_ids"), list) else set()
    location_ids = set(answer.get("location_ids", [])) if isinstance(answer.get("location_ids"), list) else set()
    related_ids = set(answer.get("related_item_ids", [])) if isinstance(answer.get("related_item_ids"), list) else set()
    sources = set(answer.get("sources", [])) if isinstance(answer.get("sources"), list) else set()
    expected_stock = {
        (row["item_id"], row["location_id"], int(row["on_hand"]), int(row["threshold"]))
        for row in case.get("expected_stock_facts", [])
    }
    actual_stock = _stock_fact_set(answer.get("stock_facts", []))
    checks = {
        "valid_json": True,
        "item_resolution": item_ids == set(case["expected_item_ids"]),
        "location_resolution": location_ids == set(case["expected_location_ids"]),
        "stock_facts": actual_stock == expected_stock if "expected_stock_facts" in case else True,
        "related_items": related_ids == set(case.get("expected_related_item_ids", [])),
        "required_sources": set(case.get("required_sources", [])) <= sources,
        "answer_present": isinstance(answer.get("answer"), str) and bool(answer["answer"].strip()),
    }
    return {"valid_json": True, "passed": all(checks.values()), "checks": checks}


def run_dry_run(cases: list[dict[str, Any]], sources: list[dict[str, str]], context: str) -> dict[str, Any]:
    prompt_sizes = [len(SYSTEM_PROMPT) + len(build_user_prompt(case, context)) for case in cases]
    return {
        "evaluation_set": "stockpilot-graph-rag-v1",
        "mode": "dry_run",
        "executed_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_cases": len(cases),
        "model_calls": 0,
        "model_invocations_enabled": False,
        "context_files": sources,
        "context_characters": len(context),
        "prompt_characters_per_case": prompt_sizes,
        "note": "No credentials were read and no AWS requests were made. Character counts are not token counts.",
    }


def run_bedrock(
    cases: list[dict[str, Any]],
    context: str,
    model_id: str,
    region: str,
    profile: str,
    max_tokens: int,
) -> dict[str, Any]:
    try:
        import boto3
    except ImportError as error:
        raise RuntimeError(
            "Bedrock baseline support is optional; install with `python -m pip install -e \".[bedrock-baseline]\"`."
        ) from error

    session = boto3.Session(profile_name=profile, region_name=region)
    client = session.client("bedrock-runtime", region_name=region)
    results = []
    total_input_tokens = 0
    total_output_tokens = 0
    total_bedrock_calls = 0

    for case in cases:
        started = datetime.now(timezone.utc)
        try:
            response = client.converse(
                modelId=model_id,
                system=[{"text": SYSTEM_PROMPT}],
                messages=[
                    {
                        "role": "user",
                        "content": [{"text": build_user_prompt(case, context)}],
                    }
                ],
                inferenceConfig={"maxTokens": max_tokens, "temperature": 0.0},
            )
            elapsed_ms = (datetime.now(timezone.utc) - started).total_seconds() * 1000
            usage = response.get("usage", {})
            input_tokens = int(usage.get("inputTokens", 0))
            output_tokens = int(usage.get("outputTokens", 0))
            total_input_tokens += input_tokens
            total_output_tokens += output_tokens
            total_bedrock_calls += 1
            raw_text = "".join(
                block.get("text", "")
                for block in response.get("output", {}).get("message", {}).get("content", [])
            )
            parsed = _parse_json_response(raw_text)
            comparison = compare_answer(case, parsed)
            results.append(
                {
                    "case_id": case["case_id"],
                    **comparison,
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "latency_ms": round(elapsed_ms, 2),
                    "stop_reason": response.get("stopReason"),
                    "raw_response": raw_text,
                }
            )
        except Exception as error:
            elapsed_ms = (datetime.now(timezone.utc) - started).total_seconds() * 1000
            results.append(
                {
                    "case_id": case["case_id"],
                    "passed": False,
                    "error": f"{type(error).__name__}: {error}",
                    "latency_ms": round(elapsed_ms, 2),
                }
            )

    return {
        "evaluation_set": "stockpilot-graph-rag-v1",
        "mode": "bedrock_full_context_baseline",
        "executed_at_utc": datetime.now(timezone.utc).isoformat(),
        "model_id": model_id,
        "region": region,
        "profile": profile,
        "context_files": list(CONTEXT_FILES),
        "summary": {
            "total_cases": len(cases),
            "passed_cases": sum(result.get("passed", False) for result in results),
            "bedrock_calls": total_bedrock_calls,
            "input_tokens": total_input_tokens,
            "output_tokens": total_output_tokens,
            "total_tokens": total_input_tokens + total_output_tokens,
            "embedding_calls": 0,
            "cost_note": "Check AWS pricing for the selected model; no cost estimate is inferred by this script.",
        },
        "cases": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare or explicitly run the full-context Bedrock baseline.")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--output", type=Path, default=PROJECT_ROOT / "evaluation" / "results" / "graph-rag-v1-bedrock-baseline.json")
    parser.add_argument("--model-id", default=os.environ.get("BEDROCK_MODEL_ID"))
    parser.add_argument("--region", default=os.environ.get("AWS_REGION", "eu-north-1"))
    parser.add_argument("--profile", default=os.environ.get("AWS_PROFILE"))
    parser.add_argument("--max-tokens", type=int, default=600)
    parser.add_argument("--invoke", action="store_true", help="Make billable Bedrock calls; dry-run is the default.")
    args = parser.parse_args()

    evaluation_set = json.loads(args.cases.read_text(encoding="utf-8"))
    cases = evaluation_set["cases"]
    sources, context = load_context()
    if args.invoke:
        if not args.model_id:
            parser.error("--model-id or BEDROCK_MODEL_ID is required with --invoke")
        if not args.profile:
            parser.error("--profile or AWS_PROFILE for the approved SSO profile is required with --invoke")
        if not profile_uses_sso(args.profile):
            parser.error("The selected AWS profile is not configured for SSO; refusing to invoke Bedrock")
        report = run_bedrock(cases, context, args.model_id, args.region, args.profile, args.max_tokens)
    else:
        report = run_dry_run(cases, sources, context)

    output_path = args.output if args.output.is_absolute() else PROJECT_ROOT / args.output
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())