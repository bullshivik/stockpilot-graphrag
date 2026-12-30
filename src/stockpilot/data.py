from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = PROJECT_ROOT / "sample-data"


@dataclass(frozen=True)
class SampleData:
    businesses: list[dict[str, str]]
    users: list[dict[str, str]]
    locations: list[dict[str, str]]
    items: list[dict[str, str]]
    movements: list[dict[str, str]]
    stock: list[dict[str, str]]
    item_relationships: list[dict[str, str]]


def _read_csv(data_dir: Path, filename: str) -> list[dict[str, str]]:
    path = data_dir / filename
    with path.open(newline="", encoding="utf-8-sig") as source:
        return list(csv.DictReader(source))


def load_sample_data(data_dir: Path = DEFAULT_DATA_DIR) -> SampleData:
    data = SampleData(
        businesses=_read_csv(data_dir, "businesses.csv"),
        users=_read_csv(data_dir, "users.csv"),
        locations=_read_csv(data_dir, "locations.csv"),
        items=_read_csv(data_dir, "items.csv"),
        movements=_read_csv(data_dir, "stock_movements.csv"),
        stock=_read_csv(data_dir, "current_stock.csv"),
        item_relationships=_read_csv(data_dir, "item_relationships.csv"),
    )
    validate_sample_data(data)
    return data


def _index(rows: list[dict[str, str]], key: str, label: str) -> dict[str, dict[str, str]]:
    indexed: dict[str, dict[str, str]] = {}
    for row in rows:
        value = row.get(key, "")
        if not value:
            raise ValueError(f"{label} row is missing {key}")
        if value in indexed:
            raise ValueError(f"Duplicate {label} identifier: {value}")
        indexed[value] = row
    return indexed


def _require_tenant(
    entity_type: str,
    entity_id: str,
    business_id: str,
    records: dict[str, dict[str, str]],
) -> None:
    entity = records.get(entity_id)
    if entity is None:
        raise ValueError(f"Unknown {entity_type}: {entity_id}")
    if entity["business_id"] != business_id:
        raise ValueError(f"Cross-business {entity_type} reference: {entity_id}")


def validate_sample_data(data: SampleData) -> None:
    businesses = _index(data.businesses, "business_id", "business")
    users = _index(data.users, "user_id", "user")
    locations = _index(data.locations, "location_id", "location")
    items = _index(data.items, "item_id", "item")
    movements = _index(data.movements, "movement_id", "movement")
    _index(data.item_relationships, "relationship_id", "item relationship")

    for records, label in (
        (data.users, "user"),
        (data.locations, "location"),
        (data.items, "item"),
        (data.movements, "movement"),
        (data.stock, "stock"),
        (data.item_relationships, "item relationship"),
    ):
        for row in records:
            if row.get("business_id") not in businesses:
                raise ValueError(f"Unknown business in {label} record")

    for user in data.users:
        if user["role"] not in {"owner", "manager", "staff"}:
            raise ValueError(f"Unsupported user role: {user['role']}")

    for movement in data.movements:
        business_id = movement["business_id"]
        _require_tenant("item", movement["item_id"], business_id, items)
        _require_tenant("location", movement["location_id"], business_id, locations)
        _require_tenant("actor", movement["actor_user_id"], business_id, users)

    for stock in data.stock:
        business_id = stock["business_id"]
        _require_tenant("item", stock["item_id"], business_id, items)
        _require_tenant("location", stock["location_id"], business_id, locations)
        int(stock["on_hand"])
        int(stock["low_stock_threshold"])

    for relationship in data.item_relationships:
        business_id = relationship["business_id"]
        _require_tenant("item", relationship["item_id"], business_id, items)
        _require_tenant("related item", relationship["related_item_id"], business_id, items)

    for movement in data.movements:
        if movement.get("transfer_group_id"):
            group = [
                row
                for row in data.movements
                if row.get("transfer_group_id") == movement["transfer_group_id"]
            ]
            if len(group) != 2 or sum(int(row["quantity_delta"]) for row in group) != 0:
                raise ValueError(f"Invalid transfer group: {movement['transfer_group_id']}")
        if movement["movement_id"] not in movements:
            raise ValueError(f"Invalid movement: {movement['movement_id']}")
