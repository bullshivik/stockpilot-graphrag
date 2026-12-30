from __future__ import annotations

import networkx as nx

from stockpilot.data import SampleData


def _node_id(entity_type: str, entity_id: str) -> str:
    return f"{entity_type}:{entity_id}"


def build_knowledge_graph(data: SampleData) -> nx.MultiDiGraph:
    graph = nx.MultiDiGraph(name="StockPilot sample inventory graph")

    for row in data.businesses:
        graph.add_node(
            _node_id("business", row["business_id"]),
            entity_type="business",
            business_id=row["business_id"],
            name=row["business_name"],
        )

    for entity_type, rows, id_key, name_key in (
        ("user", data.users, "user_id", "display_name"),
        ("location", data.locations, "location_id", "location_name"),
        ("item", data.items, "item_id", "item_name"),
    ):
        for row in rows:
            graph.add_node(
                _node_id(entity_type, row[id_key]),
                entity_type=entity_type,
                business_id=row["business_id"],
                name=row[name_key],
                **{key: value for key, value in row.items() if key not in {id_key, "business_id", name_key}},
            )

    for row in data.users:
        graph.add_edge(
            _node_id("business", row["business_id"]),
            _node_id("user", row["user_id"]),
            relation="HAS_USER",
        )
    for row in data.locations:
        graph.add_edge(
            _node_id("business", row["business_id"]),
            _node_id("location", row["location_id"]),
            relation="HAS_LOCATION",
        )
    for row in data.items:
        item_node = _node_id("item", row["item_id"])
        graph.add_edge(
            _node_id("business", row["business_id"]),
            item_node,
            relation="HAS_ITEM",
        )
        category = row["category"]
        category_id = f"category:{row['business_id']}:{category.casefold().replace(' ', '-')}"
        graph.add_node(
            category_id,
            entity_type="category",
            business_id=row["business_id"],
            name=category,
        )
        graph.add_edge(item_node, category_id, relation="IN_CATEGORY")

    for row in data.stock:
        stock_id = f"stock:{row['business_id']}:{row['item_id']}:{row['location_id']}"
        graph.add_node(
            stock_id,
            entity_type="stock",
            business_id=row["business_id"],
            on_hand=int(row["on_hand"]),
            low_stock_threshold=int(row["low_stock_threshold"]),
            is_at_or_below_threshold=row["is_at_or_below_threshold"].casefold() == "true",
        )
        graph.add_edge(_node_id("item", row["item_id"]), stock_id, relation="HAS_STOCK")
        graph.add_edge(stock_id, _node_id("location", row["location_id"]), relation="AT_LOCATION")

    for row in data.movements:
        movement_node = _node_id("movement", row["movement_id"])
        graph.add_node(
            movement_node,
            entity_type="movement",
            business_id=row["business_id"],
            quantity_delta=int(row["quantity_delta"]),
            operation_type=row["operation_type"],
            reason=row["reason"],
            event_timestamp=row["event_timestamp"],
            transfer_group_id=row["transfer_group_id"],
        )
        graph.add_edge(movement_node, _node_id("item", row["item_id"]), relation="AFFECTS_ITEM")
        graph.add_edge(movement_node, _node_id("location", row["location_id"]), relation="AT_LOCATION")
        graph.add_edge(movement_node, _node_id("user", row["actor_user_id"]), relation="RECORDED_BY")

    for row in data.item_relationships:
        graph.add_edge(
            _node_id("item", row["item_id"]),
            _node_id("item", row["related_item_id"]),
            relation=row["relationship_type"].upper(),
            relationship_id=row["relationship_id"],
        )

    return graph
