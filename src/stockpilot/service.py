from __future__ import annotations

from typing import Any

import networkx as nx

from stockpilot.data import SampleData


def get_low_stock(
    graph: nx.MultiDiGraph,
    business_id: str,
    location_id: str | None = None,
) -> list[dict[str, Any]]:
    results = []
    for stock_id, stock in graph.nodes(data=True):
        if stock.get("entity_type") != "stock" or stock["business_id"] != business_id:
            continue
        if not stock["is_at_or_below_threshold"]:
            continue

        item_id = next(
            source
            for source, _, edge in graph.in_edges(stock_id, data=True)
            if edge["relation"] == "HAS_STOCK"
        )
        location_id_node = next(
            target
            for _, target, edge in graph.out_edges(stock_id, data=True)
            if edge["relation"] == "AT_LOCATION"
        )
        item = graph.nodes[item_id]
        location = graph.nodes[location_id_node]
        if location_id and location_id_node != f"location:{location_id}":
            continue
        results.append(
            {
                "item_id": item_id.removeprefix("item:"),
                "sku": item["sku"],
                "item_name": item["name"],
                "location_id": location_id_node.removeprefix("location:"),
                "location_name": location["name"],
                "on_hand": stock["on_hand"],
                "threshold": stock["low_stock_threshold"],
            }
        )
    return sorted(results, key=lambda row: (row["location_name"], row["sku"]))


def get_related_items(
    graph: nx.MultiDiGraph,
    business_id: str,
    item_id: str,
) -> list[dict[str, str]]:
    node_id = f"item:{item_id}"
    if node_id not in graph or graph.nodes[node_id]["business_id"] != business_id:
        raise KeyError(item_id)

    related = []
    for _, target, edge in graph.out_edges(node_id, data=True):
        if graph.nodes[target]["entity_type"] != "item":
            continue
        related.append(
            {
                "item_id": target.removeprefix("item:"),
                "sku": graph.nodes[target]["sku"],
                "item_name": graph.nodes[target]["name"],
                "relationship_type": edge["relation"],
            }
        )
    return sorted(related, key=lambda row: (row["relationship_type"], row["sku"]))


def get_item_neighborhood(
    graph: nx.MultiDiGraph,
    business_id: str,
    item_id: str,
) -> dict[str, Any]:
    selected_id = f"item:{item_id}"
    if selected_id not in graph or graph.nodes[selected_id]["business_id"] != business_id:
        raise KeyError(item_id)

    included_nodes = {selected_id}
    included_edges: dict[tuple[str, str, str], dict[str, str]] = {}

    def include_node(node_id: str) -> None:
        if graph.nodes[node_id]["business_id"] == business_id:
            included_nodes.add(node_id)

    def include_edge(source: str, target: str, relation: str) -> None:
        if graph.nodes[source]["business_id"] == business_id and graph.nodes[target]["business_id"] == business_id:
            include_node(source)
            include_node(target)
            included_edges[(source, target, relation)] = {
                "source": source,
                "target": target,
                "relation": relation,
            }

    for _, target, edge in graph.out_edges(selected_id, data=True):
        relation = edge["relation"]
        include_edge(selected_id, target, relation)

        if graph.nodes[target]["entity_type"] == "stock":
            for _, location_id, location_edge in graph.out_edges(target, data=True):
                include_edge(target, location_id, location_edge["relation"])

        if graph.nodes[target]["entity_type"] == "category":
            for peer_id, _, peer_edge in graph.in_edges(target, data=True):
                if peer_id != selected_id:
                    include_edge(peer_id, target, peer_edge["relation"])

    movements = [
        source
        for source, _, edge in graph.in_edges(selected_id, data=True)
        if edge["relation"] == "AFFECTS_ITEM"
    ]
    movements.sort(key=lambda node: graph.nodes[node]["event_timestamp"], reverse=True)
    for movement_id in movements[:5]:
        include_edge(movement_id, selected_id, "AFFECTS_ITEM")
        for _, target, edge in graph.out_edges(movement_id, data=True):
            if target != selected_id:
                include_edge(movement_id, target, edge["relation"])

    nodes = []
    for node_id in sorted(included_nodes):
        attributes = graph.nodes[node_id]
        entity_type = attributes["entity_type"]
        if entity_type == "stock":
            label = f"On hand: {attributes['on_hand']}"
        elif entity_type == "movement":
            label = f"{attributes['operation_type']}: {attributes['quantity_delta']:+}"
        else:
            label = attributes.get("name", node_id)
        nodes.append(
            {
                "id": node_id,
                "type": entity_type,
                "label": label,
                "business_id": attributes["business_id"],
            }
        )

    return {
        "selected_item_id": item_id,
        "nodes": nodes,
        "edges": sorted(included_edges.values(), key=lambda edge: (edge["source"], edge["relation"])),
    }


def get_business_summary(data: SampleData, business_id: str, graph: nx.MultiDiGraph) -> dict[str, int | str]:
    business = next((row for row in data.businesses if row["business_id"] == business_id), None)
    if business is None:
        raise KeyError(business_id)
    return {
        "business_id": business_id,
        "business_name": business["business_name"],
        "item_count": sum(row["business_id"] == business_id for row in data.items),
        "location_count": sum(row["business_id"] == business_id for row in data.locations),
        "movement_count": sum(row["business_id"] == business_id for row in data.movements),
        "low_stock_count": len(get_low_stock(graph, business_id)),
    }


def get_stock_rows(data: SampleData, business_id: str, search: str = "") -> list[dict[str, str]]:
    query = search.casefold().strip()
    rows = [row for row in data.stock if row["business_id"] == business_id]
    items = {row["item_id"]: row for row in data.items if row["business_id"] == business_id}
    locations = {row["location_id"]: row for row in data.locations if row["business_id"] == business_id}
    results = []
    for row in rows:
        item = items[row["item_id"]]
        location = locations[row["location_id"]]
        if query and query not in " ".join((item["sku"], item["item_name"], location["location_name"])).casefold():
            continue
        results.append({**row, "sku": item["sku"], "item_name": item["item_name"], "location_name": location["location_name"]})
    return sorted(results, key=lambda row: (row["location_name"], row["sku"]))