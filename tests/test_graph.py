import json
from dataclasses import replace

import networkx as nx
import httpx
import pytest

from stockpilot.data import load_sample_data, validate_sample_data
from stockpilot.documents import load_document_chunks, retrieve_document_chunks
from stockpilot.graph import build_knowledge_graph
from stockpilot.graph_rag import retrieve_graph_rag_context
from stockpilot.llama_graph import build_llama_index_graph
from stockpilot.main import app
from stockpilot.service import get_business_summary, get_item_neighborhood, get_low_stock, get_related_items


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def api_client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client


def test_loads_sample_data_and_builds_tenant_scoped_graph():
    data = load_sample_data()
    graph = build_knowledge_graph(data)

    assert len(data.businesses) == 3
    assert len(data.items) == 22
    assert len(data.item_relationships) == 14
    assert isinstance(graph, nx.MultiDiGraph)

    coffee = "item:item-coffee-001"
    filters = "item:item-filter-001"
    edges = graph.get_edge_data(coffee, filters)
    assert any(edge["relation"] == "USED_WITH" for edge in edges.values())

    northstar_mug = graph.nodes["item:item-mug-001"]["business_id"]
    harbor_mug = graph.nodes["item:item-harbor-mug-001"]["business_id"]
    assert northstar_mug != harbor_mug

    for source, target in graph.edges():
        assert graph.nodes[source]["business_id"] == graph.nodes[target]["business_id"]


def test_rejects_cross_business_item_relationship():
    data = load_sample_data()
    data.item_relationships[0]["business_id"] = "business-harbor-001"

    with pytest.raises(ValueError, match="Cross-business item reference"):
        validate_sample_data(data)


def test_graph_has_stock_and_movement_relationships():
    data = load_sample_data()
    graph = build_knowledge_graph(data)

    stock_id = "stock:business-demo-001:item-tea-001:location-shop-001"
    assert graph.nodes[stock_id]["on_hand"] == 6
    assert graph.nodes[stock_id]["is_at_or_below_threshold"] is True
    assert graph.has_edge("movement:movement-008", "item:item-tea-001")


def test_low_stock_is_computed_from_graph_without_bedrock():
    data = load_sample_data()
    graph = build_knowledge_graph(data)

    low_stock = get_low_stock(graph, "business-demo-001")
    assert len(low_stock) == 10
    assert all(row["on_hand"] <= row["threshold"] for row in low_stock)
    assert get_business_summary(data, "business-demo-001", graph)["low_stock_count"] == 10


def test_related_item_query_stays_inside_business():
    data = load_sample_data()
    graph = build_knowledge_graph(data)

    related = get_related_items(graph, "business-demo-001", "item-coffee-001")
    assert {row["item_id"] for row in related} == {"item-filter-001", "item-grinder-001"}
    with pytest.raises(KeyError):
        get_related_items(graph, "business-demo-001", "item-lamp-001")


def test_item_neighborhood_contains_stock_and_recent_movements():
    data = load_sample_data()
    graph = build_knowledge_graph(data)

    neighborhood = get_item_neighborhood(graph, "business-demo-001", "item-tea-001")
    node_types = {node["type"] for node in neighborhood["nodes"]}
    assert {"item", "stock", "location", "movement", "category"} <= node_types
    assert len([node for node in neighborhood["nodes"] if node["type"] == "movement"]) <= 5


@pytest.mark.anyio
async def test_stock_api_filters_rows_to_selected_business(api_client):
    northstar = await api_client.get("/api/stock/business-demo-001")
    harbor = await api_client.get("/api/stock/business-harbor-001")

    assert northstar.status_code == 200
    assert harbor.status_code == 200
    assert len(northstar.json()) == 24
    assert len(harbor.json()) == 12
    assert {row["business_id"] for row in northstar.json()} == {"business-demo-001"}
    assert {row["business_id"] for row in harbor.json()} == {"business-harbor-001"}


@pytest.mark.anyio
async def test_graph_api_rejects_item_outside_selected_business(api_client):
    related = await api_client.get(
        "/api/items/item-lamp-001/related",
        params={"business_id": "business-demo-001"},
    )
    neighborhood = await api_client.get(
        "/api/items/item-lamp-001/graph",
        params={"business_id": "business-demo-001"},
    )

    assert related.status_code == 404
    assert neighborhood.status_code == 404


@pytest.mark.anyio
async def test_low_stock_api_reports_deterministic_zero_bedrock_path(api_client):
    response = await api_client.get("/api/low-stock/business-demo-001")

    assert response.status_code == 200
    assert response.json()["route"] == "deterministic_knowledge_graph"
    assert response.json()["bedrock_calls"] == 0
    assert len(response.json()["results"]) == 10
    assert all(not row["item_id"].startswith(("item-lamp", "item-bulb", "item-vase")) for row in response.json()["results"])


@pytest.mark.anyio
async def test_unknown_or_foreign_location_is_not_returned_for_business(api_client):
    response = await api_client.get(
        "/api/low-stock/business-demo-001",
        params={"location_id": "location-showroom-001"},
    )

    assert response.status_code == 404


@pytest.mark.anyio
async def test_graph_rag_api_returns_cited_context_without_model_calls(api_client):
    response = await api_client.post(
        "/api/graph-rag/query",
        json={
            "business_id": "business-demo-001",
            "query": "What is the stock of Breakfast Tea 100 bags at Main Shop?",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["route"] == "local_lexical_graph_rag"
    assert payload["bedrock_calls"] == 0
    assert payload["embedding_calls"] == 0
    assert payload["sources"]
    assert all(isinstance(source["chunk_index"], int) and source["excerpt"] for source in payload["sources"])
    assert payload["stock_facts"][0]["on_hand"] == 6
    assert payload["related_items"][0]["item_id"] == "item-tea-002"
    assert {edge["relation"] for edge in payload["graph_highlights"]["edges"]} == {
        "HAS_STOCK",
        "AT_LOCATION",
        "ALTERNATIVE_TO",
    }
    assert len(payload["graph_highlights"]["edges"]) == 3


@pytest.mark.anyio
async def test_graph_rag_api_does_not_resolve_foreign_tenant_entities(api_client):
    response = await api_client.post(
        "/api/graph-rag/query",
        json={
            "business_id": "business-demo-001",
            "query": "What is the stock of Desk Lamp at Harbor Showroom?",
        },
    )

    assert response.status_code == 200
    assert response.json()["stock_facts"] == []
    assert response.json()["resolved_items"] == []
    assert response.json()["graph_neighborhood"] is None
    assert response.json()["graph_highlights"] == {"nodes": [], "edges": []}
    assert "No matching product/location" in response.json()["graph_message"]


@pytest.mark.anyio
async def test_graph_rag_stream_reports_real_pipeline_stages_and_skips_bedrock(api_client):
    response = await api_client.post(
        "/api/graph-rag/stream",
        json={
            "business_id": "business-demo-001",
            "query": "What is the stock of Breakfast Tea 100 bags at Main Shop?",
        },
    )
    events = [
        json.loads(line.removeprefix("data: "))
        for line in response.text.splitlines()
        if line.startswith("data: ")
    ]
    progress = [event for event in events if event["type"] == "progress"]
    result = next(event["payload"] for event in events if event["type"] == "result")

    assert response.status_code == 200
    assert [event["step_id"] for event in progress[::2]] == [
        "graph_store",
        "documents",
        "entities",
        "stock",
        "relationships",
        "context",
        "bedrock",
    ]
    assert [event["status"] for event in progress[-2:]] == ["complete", "skipped"]
    assert progress[-1]["progress"] == 100
    assert result["bedrock_calls"] == 0
    assert result["stock_facts"][0]["on_hand"] == 6


@pytest.mark.anyio
async def test_dashboard_serves_graph_rag_query_and_local_assets(api_client):
    page = await api_client.get("/")
    script = await api_client.get("/static/app.js")
    styles = await api_client.get("/static/app.css")

    assert page.status_code == script.status_code == styles.status_code == 200
    assert "graph-rag-form" in page.text
    assert 'id="pipeline-progress"' in page.text
    assert 'id="pipeline-steps"' in page.text
    assert 'id="pipeline-model-status"' in page.text
    assert "Live stage updates; progress bar paced for demo readability." in page.text
    assert ".pipeline-pacing-note" in styles.text
    assert "/api/graph-rag/stream" in script.text
    assert "event.type === 'model_call'" in script.text
    assert "graph-edge.is-context" in styles.text


@pytest.mark.anyio
async def test_dashboard_has_distinct_views_for_each_navigation_tab(api_client):
    page = await api_client.get("/")
    html = page.text

    assert page.status_code == 200
    for view in ("overview", "inventory", "knowledge-graph", "routing"):
        assert f'data-page-view="{view}"' in html
        assert f'href="#{view}"' in html
    assert 'id="inventory" data-page-view="inventory"' in html
    assert 'id="knowledge-graph" data-page-view="knowledge-graph"' in html


def test_llama_index_projection_reuses_networkx_relationships_without_model_calls():
    pytest.importorskip("llama_index.core")
    from stockpilot.llama_graph import build_llama_index_graph, get_related_items_from_llama_index

    data = load_sample_data()
    networkx_graph = build_knowledge_graph(data)
    llama_store = build_llama_index_graph(networkx_graph)

    related = get_related_items_from_llama_index(
        llama_store,
        "business-demo-001",
        "item-coffee-001",
    )

    assert {row["item_id"] for row in related} == {"item-filter-001", "item-grinder-001"}
    with pytest.raises(KeyError):
        get_related_items_from_llama_index(
            llama_store,
            "business-demo-001",
            "item-lamp-001",
        )


def test_document_retrieval_returns_relevant_cited_prd_chunks():
    chunks = load_document_chunks()

    results = retrieve_document_chunks("low stock threshold location", chunks)

    assert results
    assert any(result["source"] == "product-requirements.md" for result in results)
    assert all(result["chunk_id"].startswith(result["source"]) for result in results)
    assert all(isinstance(result["chunk_index"], int) for result in results)
    assert all(result["excerpt"] for result in results)


def test_document_retrieval_is_deterministic_and_model_free():
    chunks = load_document_chunks()

    first = retrieve_document_chunks("stock movement actor timestamp", chunks)
    second = retrieve_document_chunks("stock movement actor timestamp", chunks)

    assert first == second


def test_graph_rag_context_combines_cited_prd_and_tenant_stock_facts():
    pytest.importorskip("llama_index.core")
    data = load_sample_data()
    graph = build_knowledge_graph(data)
    llama_store = build_llama_index_graph(graph)
    chunks = load_document_chunks()

    result = retrieve_graph_rag_context(
        "What is the stock of Breakfast Tea 100 bags at Main Shop?",
        "business-demo-001",
        data,
        graph,
        llama_store,
        chunks,
    )

    assert result["route"] == "local_lexical_graph_rag"
    assert result["bedrock_calls"] == 0
    assert result["embedding_calls"] == 0
    assert result["sources"]
    assert result["resolved_items"][0]["item_id"] == "item-tea-001"
    assert result["resolved_locations"][0]["location_id"] == "location-shop-001"
    assert result["stock_facts"][0]["on_hand"] == 6
    assert result["stock_facts"][0]["threshold"] == 7
    assert {row["item_id"] for row in result["related_items"]} == {"item-tea-002"}
    assert result["graph_highlights"]["nodes"] == [
        "item:item-tea-001",
        "item:item-tea-002",
        "location:location-shop-001",
        "stock:business-demo-001:item-tea-001:location-shop-001",
    ]
    assert {edge["relation"] for edge in result["graph_highlights"]["edges"]} == {
        "HAS_STOCK",
        "AT_LOCATION",
        "ALTERNATIVE_TO",
    }


def test_graph_rag_context_never_resolves_another_business_item():
    pytest.importorskip("llama_index.core")
    data = load_sample_data()
    graph = build_knowledge_graph(data)
    llama_store = build_llama_index_graph(graph)

    result = retrieve_graph_rag_context(
        "What is the stock of Desk Lamp at Harbor Showroom?",
        "business-demo-001",
        data,
        graph,
        llama_store,
        load_document_chunks(),
    )

    assert result["resolved_items"] == []
    assert result["resolved_locations"] == []
    assert result["stock_facts"] == []
    assert result["related_items"] == []
    assert result["graph_neighborhood"] is None
    assert result["graph_highlights"] == {"nodes": [], "edges": []}


def test_graph_rag_context_clears_graph_when_product_has_no_stock_at_requested_location():
    pytest.importorskip("llama_index.core")
    data = load_sample_data()
    data = replace(
        data,
        stock=[
            row
            for row in data.stock
            if not (row["item_id"] == "item-tea-001" and row["location_id"] == "location-shop-001")
        ],
    )
    graph = build_knowledge_graph(load_sample_data())
    llama_store = build_llama_index_graph(graph)

    result = retrieve_graph_rag_context(
        "What is the stock of Breakfast Tea 100 bags at Main Shop?",
        "business-demo-001",
        data,
        graph,
        llama_store,
        load_document_chunks(),
    )

    assert result["stock_facts"] == []
    assert result["related_items"] == []
    assert result["graph_neighborhood"] is None
    assert result["graph_highlights"] == {"nodes": [], "edges": []}
    assert "No matching product/location" in result["graph_message"]


def test_all_stock_rows_reconcile_with_movement_ledger_deltas():
    data = load_sample_data()
    ledger_totals: dict[tuple[str, str, str], int] = {}
    for mv in data.movements:
        key = (mv["business_id"], mv["item_id"], mv["location_id"])
        delta = int(mv["quantity_delta"])
        ledger_totals[key] = ledger_totals.get(key, 0) + delta
        if mv["operation_type"] == "count":
            assert int(mv["counted_quantity"]) - int(mv["previous_quantity"]) == delta

    assert len(data.stock) == 60
    for row in data.stock:
        key = (row["business_id"], row["item_id"], row["location_id"])
        on_hand = int(row["on_hand"])
        threshold = int(row["low_stock_threshold"])
        assert ledger_totals[key] == on_hand
        assert (row["is_at_or_below_threshold"] == "true") == (on_hand <= threshold)


def test_all_transfer_groups_balance_to_zero_within_single_business():
    data = load_sample_data()
    groups: dict[str, list[dict[str, str]]] = {}
    for mv in data.movements:
        tg = mv.get("transfer_group_id", "")
        if tg:
            groups.setdefault(tg, []).append(mv)

    assert len(groups) == 6
    for tg, rows in groups.items():
        assert len(rows) == 2, f"Transfer {tg} must have 2 legs"
        assert sum(int(r["quantity_delta"]) for r in rows) == 0
        assert len({r["business_id"] for r in rows}) == 1
        assert len({r["item_id"] for r in rows}) == 1
        assert {r["operation_type"] for r in rows} == {"transfer_out", "transfer_in"}


@pytest.mark.anyio
async def test_duplicate_sku_across_tenants_remains_strictly_isolated(api_client):
    harbor_lmp = await api_client.get("/api/stock/business-harbor-001", params={"search": "LMP-001"})
    summit_lmp = await api_client.get("/api/stock/business-summit-001", params={"search": "LMP-001"})

    assert harbor_lmp.status_code == summit_lmp.status_code == 200
    assert {r["item_name"] for r in harbor_lmp.json()} == {"Desk Lamp"}
    assert {r["item_name"] for r in summit_lmp.json()} == {"GaN Travel Charger 65W"}


@pytest.mark.anyio
async def test_summit_zero_stock_stockout_is_flagged_in_low_stock_api(api_client):
    resp = await api_client.get("/api/low-stock/business-summit-001")
    assert resp.status_code == 200
    body = resp.json()
    assert body["bedrock_calls"] == 0
    zero_rows = [r for r in body["results"] if r["item_id"] == "item-mon-001" and r["location_id"] == "location-kiosk-001"]
    assert len(zero_rows) == 1
    assert zero_rows[0]["on_hand"] == 0


def test_summit_exact_threshold_items_are_flagged_at_or_below():
    data = load_sample_data()
    graph = build_knowledge_graph(data)
    low_pairs = {(r["item_id"], r["location_id"]): r for r in get_low_stock(graph, "business-summit-001")}

    assert low_pairs[("item-kbd-001", "location-kiosk-001")]["on_hand"] == 4
    assert low_pairs[("item-kbd-001", "location-kiosk-001")]["threshold"] == 4
    assert low_pairs[("item-mic-001", "location-downtown-001")]["on_hand"] == 4
    assert low_pairs[("item-mic-001", "location-downtown-001")]["threshold"] == 4


@pytest.mark.anyio
async def test_summit_location_scoped_low_stock_filters_only_airport_kiosk(api_client):
    resp = await api_client.get(
        "/api/low-stock/business-summit-001",
        params={"location_id": "location-kiosk-001"},
    )
    assert resp.status_code == 200
    results = resp.json()["results"]
    assert len(results) == 5
    assert {r["location_id"] for r in results} == {"location-kiosk-001"}


@pytest.mark.anyio
async def test_summit_dock_multi_relation_graph_traversal(api_client):
    resp = await api_client.get(
        "/api/items/item-dock-001/related",
        params={"business_id": "business-summit-001"},
    )
    assert resp.status_code == 200
    rels = {(r["item_id"], r["relationship_type"]) for r in resp.json()["results"]}
    assert rels == {("item-mon-001", "COMPATIBLE_WITH"), ("item-chg-001", "POWERED_BY")}


@pytest.mark.anyio
async def test_summit_graph_rag_resolves_audio_mic_and_xlr_cable(api_client):
    resp = await api_client.post(
        "/api/graph-rag/query",
        json={
            "business_id": "business-summit-001",
            "query": "What is the stock of Podcast Condenser Mic at Downtown Store?",
        },
    )
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["bedrock_calls"] == 0
    assert payload["stock_facts"][0]["on_hand"] == 4
    assert {r["item_id"] for r in payload["related_items"]} == {"item-xlr-001"}


@pytest.mark.anyio
async def test_summit_rejects_foreign_northstar_and_harbor_queries(api_client):
    r1 = await api_client.post(
        "/api/graph-rag/query",
        json={"business_id": "business-summit-001", "query": "What is the stock of Breakfast Tea 100 bags at Main Shop?"},
    )
    r2 = await api_client.post(
        "/api/graph-rag/query",
        json={"business_id": "business-summit-001", "query": "What is the stock of Indoor Fern at Harbor Showroom?"},
    )
    assert r1.json()["stock_facts"] == []
    assert r2.json()["stock_facts"] == []
