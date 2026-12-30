# StockPilot sample data

All records in this folder are synthetic demo data. They are intended for review, local prototypes, and graph/RAG demonstrations, not as a production dataset. The added item-to-item links are illustrative merchandising relationships only; they are not validated recommendations or StockPilot MVP requirements.

## Files

- `businesses.csv`: three demo tenants (Northstar Supply, Harbor Home Goods, and Summit Studio Tech) for business-isolation examples.
- `users.csv`: owners, a manager, and stock staff across both tenants.
- `locations.csv`: eight locations across three synthetic workspaces.
- `items.csv`: twenty-two active items across categories. `category` supports category-to-item graph edges; SKU uniqueness is per business, so both businesses can have an `MUG-001`.
- `stock_movements.csv`: 86 opening, receipt, count, adjustment, and paired-transfer events.
- `current_stock.csv`: a derived item/location view with thresholds and low-stock status. The movement ledger is the source for recalculating it.
- `item_relationships.csv`: explicit, synthetic item-to-item edges for graph traversal examples.

Open the CSV files directly in Excel or another spreadsheet application. Load the entity files before movements. IDs link the files and can be used as nodes and edges in a knowledge graph.

## Expected graph relationships

- Business `HAS_USER` User
- Business `HAS_LOCATION` Location
- Business `HAS_ITEM` Item
- Item `IN_CATEGORY` Category (derived from the `category` field)
- Item-to-item edges from `item_relationships.csv` using each row's `relationship_type`
- StockMovement `AFFECTS_ITEM` Item
- StockMovement `AT_LOCATION` Location
- StockMovement `RECORDED_BY` User
- The two transfer rows with the same `transfer_group_id` represent one transfer. Each transfer group must balance to zero and stay within one business.
- Never create cross-business graph edges. The repeated `MUG-001` SKU is intentional and belongs to separate tenants.

## Checks for review

- Sum `quantity_delta` by `item_id` and `location_id`; totals should equal `on_hand` in `current_stock.csv`.
- Low-stock status is true when on-hand is less than or equal to the location threshold. The data includes below-threshold and exactly-at-threshold cases.
- Count rows record `counted_quantity`, `previous_quantity`, and a delta equal to their difference.
- All six transfer groups have one matching inbound and outbound row whose deltas sum to zero.
- Relationships, users, items, locations, and movements must resolve to records in the same business.

The CSV layout keeps the initial prototype database-neutral. When persistence is introduced, the same IDs and relationships can be loaded into PostgreSQL through a repository/data-access layer without changing inventory rules or the RAGFlow integration.