from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from stockpilot.main import app


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CASES = PROJECT_ROOT / "evaluation" / "graph-rag-cases-v1.json"


def _item_ids(payload: dict[str, Any]) -> set[str]:
    return {row["item_id"] for row in payload["resolved_items"]}


def _location_ids(payload: dict[str, Any]) -> set[str]:
    return {row["location_id"] for row in payload["resolved_locations"]}


def _stock_facts(payload: dict[str, Any]) -> set[tuple[str, str, int, int]]:
    return {
        (row["item_id"], row["location_id"], int(row["on_hand"]), int(row["threshold"]))
        for row in payload["stock_facts"]
    }


def _evaluate_case(case: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    expected_sources = set(case.get("required_sources", []))
    actual_sources = {source["source"] for source in payload["sources"]}
    expected_stock_facts = {
        (
            row["item_id"],
            row["location_id"],
            int(row["on_hand"]),
            int(row["threshold"]),
        )
        for row in case.get("expected_stock_facts", [])
    }
    actual_stock_facts = _stock_facts(payload)
    expected_related = set(case.get("expected_related_item_ids", []))
    actual_related = {row["item_id"] for row in payload["related_items"]}

    stock_facts_match = (
        expected_stock_facts == actual_stock_facts
        if "expected_stock_facts" in case
        else True
    )
    checks = {
        "item_resolution": _item_ids(payload) == set(case["expected_item_ids"]),
        "location_resolution": _location_ids(payload) == set(case["expected_location_ids"]),
        "stock_facts": stock_facts_match,
        "related_items": expected_related == actual_related,
        "required_sources": expected_sources <= actual_sources,
        "zero_embedding_calls": payload["embedding_calls"] == 0,
        "zero_bedrock_calls": payload["bedrock_calls"] == 0,
    }
    return {
        "case_id": case["case_id"],
        "passed": all(checks.values()),
        "checks": checks,
        "observed": {
            "source_files": sorted(actual_sources),
            "item_ids": sorted(_item_ids(payload)),
            "location_ids": sorted(_location_ids(payload)),
            "stock_fact_count": len(actual_stock_facts),
            "related_item_ids": sorted(actual_related),
            "bedrock_calls": payload["bedrock_calls"],
            "embedding_calls": payload["embedding_calls"],
        },
    }


async def evaluate(cases_path: Path) -> dict[str, Any]:
    evaluation_set = json.loads(cases_path.read_text(encoding="utf-8"))
    if len({case["case_id"] for case in evaluation_set["cases"]}) != len(evaluation_set["cases"]):
        raise ValueError("Evaluation case IDs must be unique")

    case_results = []
    latencies = []
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://stockpilot.local",
    ) as client:
        for case in evaluation_set["cases"]:
            started = time.perf_counter()
            response = await client.post(
                "/api/graph-rag/query",
                json={"business_id": case["business_id"], "query": case["query"]},
            )
            latency_ms = (time.perf_counter() - started) * 1000
            latencies.append(latency_ms)
            if response.status_code != 200:
                case_results.append(
                    {
                        "case_id": case["case_id"],
                        "passed": False,
                        "error": f"HTTP {response.status_code}: {response.text}",
                        "latency_ms": round(latency_ms, 2),
                    }
                )
                continue
            result = _evaluate_case(case, response.json())
            result["latency_ms"] = round(latency_ms, 2)
            case_results.append(result)

    total_cases = len(case_results)
    passed_cases = sum(result["passed"] for result in case_results)
    source_cases = [case for case in evaluation_set["cases"] if case.get("required_sources")]
    source_results = {
        result["case_id"]: result
        for result in case_results
        if "required_sources" in result.get("checks", {})
    }
    source_hits = sum(
        source_results.get(case["case_id"], {}).get("checks", {}).get("required_sources", False)
        for case in source_cases
    )
    total_bedrock_calls = sum(
        result.get("observed", {}).get("bedrock_calls", 0)
        for result in case_results
    )
    total_embedding_calls = sum(
        result.get("observed", {}).get("embedding_calls", 0)
        for result in case_results
    )
    return {
        "evaluation_set": evaluation_set["evaluation_set"],
        "description": evaluation_set["description"],
        "executed_at_utc": datetime.now(timezone.utc).isoformat(),
        "execution_mode": "in-process FastAPI ASGI; no server or external service",
        "summary": {
            "total_cases": total_cases,
            "passed_cases": passed_cases,
            "failed_cases": total_cases - passed_cases,
            "case_pass_rate": round(passed_cases / total_cases, 4) if total_cases else 0,
            "required_source_cases": len(source_cases),
            "required_source_hits": source_hits,
            "required_source_hit_rate": round(source_hits / len(source_cases), 4) if source_cases else None,
            "median_latency_ms": round(statistics.median(latencies), 2) if latencies else 0,
            "first_request_latency_ms": round(latencies[0], 2) if latencies else 0,
            "median_warm_latency_ms": round(statistics.median(latencies[1:]), 2) if len(latencies) > 1 else None,
            "total_bedrock_calls": total_bedrock_calls,
            "total_embedding_calls": total_embedding_calls,
            "quality_claim": "Retrieval checks only; not a baseline comparison or token-savings claim.",
        },
        "cases": case_results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate the local model-free GraphRAG route.")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    report = asyncio.run(evaluate(args.cases))
    serialized = json.dumps(report, indent=2)
    if args.output:
        output_path = args.output if args.output.is_absolute() else PROJECT_ROOT / args.output
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(serialized + "\n", encoding="utf-8")
    print(serialized)
    return 0 if report["summary"]["failed_cases"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
