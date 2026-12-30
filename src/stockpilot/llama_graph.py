from __future__ import annotations

from typing import Any

import networkx as nx


def build_llama_index_graph(graph: nx.MultiDiGraph) -> Any:
    """Create an in-memory LlamaIndex projection of the canonical NetworkX graph."""
    try:
        from llama_index.core.graph_stores import EntityNode, Relation, SimplePropertyGraphStore
    except ImportError as error:
        raise RuntimeError(
            "LlamaIndex graph support is optional; install the 'graphrag' extra to use it"
        ) from error

    store = SimplePropertyGraphStore()
    nodes = []
    for node_id, attributes in graph.nodes(data=True):
        nodes.append(
            EntityNode(
                name=node_id,
                label=attributes["entity_type"],
                properties=dict(attributes),
            )
        )
    store.upsert_nodes(nodes)

    relations = []
    for source, target, edge in graph.edges(data=True):
        properties = {key: value for key, value in edge.items() if key != "relation"}
        properties["business_id"] = graph.nodes[source]["business_id"]
        relations.append(
            Relation(
                label=edge["relation"],
                source_id=source,
                target_id=target,
                properties=properties,
            )
        )
    store.upsert_relations(relations)
    return store


def get_related_items_from_llama_index(
    store: Any,
    business_id: str,
    item_id: str,
) -> list[dict[str, str]]:
    """Traverse explicit item edges in the LlamaIndex graph projection."""
    item_node_id = f"item:{item_id}"
    matches = store.get(ids=[item_node_id])
    if not matches or matches[0].properties.get("business_id") != business_id:
        raise KeyError(item_id)

    relationships = store.get_rel_map(matches, depth=1, limit=100)
    results = []
    for source, relation, target in relationships:
        if source.id != item_node_id or target.label != "item":
            continue
        if target.properties.get("business_id") != business_id:
            continue
        results.append(
            {
                "source_item_id": item_id,
                "item_id": target.name.removeprefix("item:"),
                "sku": target.properties["sku"],
                "item_name": target.properties["name"],
                "relationship_type": relation.label,
            }
        )
    return sorted(results, key=lambda row: (row["relationship_type"], row["sku"]))