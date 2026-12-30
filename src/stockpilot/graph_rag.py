from __future__ import annotations

import re
from typing import Any, Callable

import networkx as nx

from stockpilot.data import SampleData
from stockpilot.documents import DocumentChunk, retrieve_document_chunks
from stockpilot.llama_graph import get_related_items_from_llama_index
from stockpilot.service import get_item_neighborhood, get_low_stock


def _resolve_items(data: SampleData, business_id: str, query: str) -> list[dict[str, str]]:
    normalized_query = query.casefold()
    query_tokens = set(normalized_query.replace("?", " ").split())
    items = [row for row in data.items if row["business_id"] == business_id]
    direct_matches = [
        row
        for row in items
        if row["sku"].casefold() in normalized_query
        or row["item_name"].casefold() in normalized_query
    ]
    if direct_matches:
        return direct_matches[:3]

    categories = {
        row["category"].casefold()
        for row in items
        if row["category"].casefold() in query_tokens
    }
    if categories:
        return [row for row in items if row["category"].casefold() in categories][:3]

    return []


def _resolve_location_request(
    data: SampleData,
    business_id: str,
    query: str,
) -> tuple[bool, list[dict[str, str]]]:
    normalized_query = query.casefold()
    all_matches = [
        row
        for row in data.locations
        if row["location_name"].casefold() in normalized_query
        or row["location_id"].casefold() in normalized_query
    ]
    if all_matches:
        return True, [row for row in all_matches if row["business_id"] == business_id]

    phrase_match = re.search(
        r"\b(?:at|in|within)\s+(.+?)(?:\s+(?:and|with|where|when|that|if)\b|[?!.;,]|$)",
        query,
        flags=re.IGNORECASE,
    )
    if phrase_match:
        phrase = phrase_match.group(1).strip().casefold()
        if phrase and not phrase.startswith(("or ", "least", "most")):
            return True, []
    return False, []


def _build_graph_highlights(
    business_id: str,
    selected_item_id: str | None,
    stock_facts: list[dict[str, Any]],
    related_items: list[dict[str, str]],
) -> dict[str, Any]:
    if not selected_item_id:
        return {"nodes": [], "edges": []}

    item_node = f"item:{selected_item_id}"
    nodes = {item_node}
    edges: dict[tuple[str, str, str], dict[str, str]] = {}

    for fact in stock_facts:
        if fact["item_id"] != selected_item_id:
            continue
        stock_node = f"stock:{business_id}:{selected_item_id}:{fact['location_id']}"
        location_node = f"location:{fact['location_id']}"
        nodes.update((stock_node, location_node))
        edges[(item_node, stock_node, "HAS_STOCK")] = {
            "source": item_node,
            "target": stock_node,
            "relation": "HAS_STOCK",
        }
        edges[(stock_node, location_node, "AT_LOCATION")] = {
            "source": stock_node,
            "target": location_node,
            "relation": "AT_LOCATION",
        }

    for related in related_items:
        if related["source_item_id"] != selected_item_id:
            continue
        related_node = f"item:{related['item_id']}"
        relation = related["relationship_type"]
        nodes.add(related_node)
        edges[(item_node, related_node, relation)] = {
            "source": item_node,
            "target": related_node,
            "relation": relation,
        }

    return {
        "nodes": sorted(nodes),
        "edges": sorted(edges.values(), key=lambda edge: (edge["source"], edge["relation"], edge["target"])),
    }


def retrieve_graph_rag_context(
    query: str,
    business_id: str,
    data: SampleData,
    graph: nx.MultiDiGraph,
    llama_store: Any,
    document_chunks: list[DocumentChunk],
    progress_callback: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Retrieve local document evidence and augment it with scoped graph facts."""
    def report(step_id: str, label: str, status: str, progress: int, detail: str) -> None:
        if progress_callback:
            progress_callback(
                {
                    "type": "progress",
                    "step_id": step_id,
                    "label": label,
                    "status": status,
                    "progress": progress,
                    "detail": detail,
                }
            )

    report("documents", "Retrieve document passages", "running", 10, "Searching local PRD and sample-data chunks.")
    sources = retrieve_document_chunks(query, document_chunks, top_k=3)
    report("documents", "Retrieve document passages", "complete", 25, f"Retrieved {len(sources)} source chunk(s).")

    report("entities", "Resolve workspace entities", "running", 32, "Matching products and locations within the selected workspace.")
    items = _resolve_items(data, business_id, query)
    location_requested, locations = _resolve_location_request(data, business_id, query)
    location_ids = {row["location_id"] for row in locations}
    item_ids = {row["item_id"] for row in items}
    report(
        "entities",
        "Resolve workspace entities",
        "complete",
        45,
        f"Resolved {len(items)} product(s) and {len(locations)} location(s).",
    )

    report("stock", "Read stock facts", "running", 52, "Checking scoped on-hand quantities and thresholds.")
    if location_requested and not locations:
        stock_facts = []
    elif {"low", "stock"} <= set(query.casefold().replace("?", " ").split()) and not item_ids:
        low_stock_rows = get_low_stock(graph, business_id, next(iter(location_ids), None))
        stock_facts = low_stock_rows[:10]
    else:
        stock_facts = [
            {
                "business_id": row["business_id"],
                "item_id": row["item_id"],
                "sku": next(item["sku"] for item in data.items if item["item_id"] == row["item_id"]),
                "item_name": next(item["item_name"] for item in data.items if item["item_id"] == row["item_id"]),
                "location_id": row["location_id"],
                "location_name": next(location["location_name"] for location in data.locations if location["location_id"] == row["location_id"]),
                "on_hand": int(row["on_hand"]),
                "threshold": int(row["low_stock_threshold"]),
                "is_at_or_below_threshold": row["is_at_or_below_threshold"].casefold() == "true",
            }
            for row in data.stock
            if row["business_id"] == business_id
            and row["item_id"] in item_ids
            and (not location_ids or row["location_id"] in location_ids)
        ][:10]
    report("stock", "Read stock facts", "complete", 65, f"Found {len(stock_facts)} matching stock fact(s).")

    report("relationships", "Traverse knowledge graph", "running", 72, "Following matching item and location relationships.")
    graph_item = items[0] if items else None
    if graph_item is None and stock_facts:
        graph_item = next(
            (row for row in data.items if row["business_id"] == business_id and row["item_id"] == stock_facts[0]["item_id"]),
            None,
        )

    no_matching_stock_location = location_requested and not stock_facts
    graph_context_item = graph_item if not no_matching_stock_location else None
    related_items = []
    items_to_traverse = [graph_context_item] if graph_context_item else []
    for item in items_to_traverse:
        related_items.extend(
            get_related_items_from_llama_index(llama_store, business_id, item["item_id"])
        )
    report("relationships", "Traverse knowledge graph", "complete", 83, f"Found {len(related_items)} related item path(s).")

    report("context", "Assemble cited evidence", "running", 90, "Preparing source references and graph path highlights.")
    neighborhood = None
    selected_item_id = graph_item["item_id"] if graph_item else None
    if selected_item_id and not no_matching_stock_location:
        neighborhood = get_item_neighborhood(graph, business_id, selected_item_id)
    graph_highlights = _build_graph_highlights(
        business_id,
        selected_item_id if not no_matching_stock_location else None,
        stock_facts,
        related_items,
    )
    report("context", "Assemble cited evidence", "complete", 96, "Evidence context is ready.")
    report("bedrock", "Bedrock generation", "skipped", 100, "Not invoked: this route returns evidence without model generation.")

    return {
        "route": "local_lexical_graph_rag",
        "answer_mode": "retrieval_only",
        "retrieval_method": "keyword_overlap",
        "bedrock_calls": 0,
        "embedding_calls": 0,
        "sources": sources,
        "resolved_items": [
            {"item_id": row["item_id"], "sku": row["sku"], "item_name": row["item_name"]}
            for row in items
        ],
        "resolved_locations": [
            {"location_id": row["location_id"], "location_name": row["location_name"]}
            for row in locations
        ],
        "stock_facts": stock_facts,
        "related_items": related_items,
        "graph_neighborhood": neighborhood,
        "graph_highlights": graph_highlights,
        "graph_message": (
            "No matching product/location stock record was found in the selected workspace."
            if no_matching_stock_location
            else "No inventory item was resolved from this question."
            if not selected_item_id
            else None
        ),
    }