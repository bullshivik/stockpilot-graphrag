import json
from queue import Queue
from threading import Thread
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from stockpilot.data import load_sample_data
from stockpilot.documents import load_document_chunks
from stockpilot.graph import build_knowledge_graph
from stockpilot.graph_rag import retrieve_graph_rag_context
from stockpilot.service import (
    get_business_summary,
    get_item_neighborhood,
    get_low_stock,
    get_related_items,
    get_stock_rows,
)


STATIC_DIR = Path(__file__).parent / "static"
DATA = load_sample_data()
GRAPH = build_knowledge_graph(DATA)
DOCUMENT_CHUNKS = load_document_chunks()
BUSINESS_IDS = {row["business_id"] for row in DATA.businesses}

app = FastAPI(title="StockPilot Local Prototype", version="0.1.0")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class GraphRagQuery(BaseModel):
    business_id: str
    query: str = Field(min_length=3, max_length=400)


@lru_cache(maxsize=1)
def get_llama_index_store() -> Any:
    from stockpilot.llama_graph import build_llama_index_graph

    return build_llama_index_graph(GRAPH)


def require_business(business_id: str) -> None:
    if business_id not in BUSINESS_IDS:
        raise HTTPException(status_code=404, detail="Business not found")


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/businesses")
def businesses() -> list[dict[str, str]]:
    return DATA.businesses


@app.get("/api/summary/{business_id}")
def summary(business_id: str) -> dict[str, Any]:
    require_business(business_id)
    return get_business_summary(DATA, business_id, GRAPH)


@app.get("/api/stock/{business_id}")
def stock(business_id: str, search: str = Query(default="", max_length=80)) -> list[dict[str, str]]:
    require_business(business_id)
    return get_stock_rows(DATA, business_id, search)


@app.get("/api/low-stock/{business_id}")
def low_stock(business_id: str, location_id: str | None = None) -> dict[str, Any]:
    require_business(business_id)
    if location_id:
        location = next(
            (row for row in DATA.locations if row["location_id"] == location_id and row["business_id"] == business_id),
            None,
        )
        if location is None:
            raise HTTPException(status_code=404, detail="Location not found")
    return {
        "route": "deterministic_knowledge_graph",
        "bedrock_calls": 0,
        "results": get_low_stock(GRAPH, business_id, location_id),
    }


@app.post("/api/graph-rag/query")
def graph_rag_query(request: GraphRagQuery) -> dict[str, Any]:
    require_business(request.business_id)
    try:
        llama_store = get_llama_index_store()
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return retrieve_graph_rag_context(
        request.query,
        request.business_id,
        DATA,
        GRAPH,
        llama_store,
        DOCUMENT_CHUNKS,
    )


@app.post("/api/graph-rag/stream")
def graph_rag_stream(request: GraphRagQuery) -> StreamingResponse:
    require_business(request.business_id)

    def event_stream():
        events: Queue[dict[str, Any]] = Queue()

        def run_pipeline() -> None:
            try:
                events.put(
                    {
                        "type": "progress",
                        "step_id": "graph_store",
                        "label": "Prepare knowledge graph",
                        "status": "running",
                        "progress": 2,
                        "detail": "Loading the local graph projection if needed.",
                    }
                )
                llama_store = get_llama_index_store()
                events.put(
                    {
                        "type": "progress",
                        "step_id": "graph_store",
                        "label": "Prepare knowledge graph",
                        "status": "complete",
                        "progress": 8,
                        "detail": "The graph projection is ready.",
                    }
                )
                result = retrieve_graph_rag_context(
                    request.query,
                    request.business_id,
                    DATA,
                    GRAPH,
                    llama_store,
                    DOCUMENT_CHUNKS,
                    progress_callback=events.put,
                )
                events.put({"type": "result", "payload": result})
            except Exception as error:
                events.put({"type": "error", "message": str(error)})

        Thread(target=run_pipeline, daemon=True).start()
        while True:
            event = events.get()
            yield f"data: {json.dumps(event)}\n\n"
            if event["type"] in {"result", "error"}:
                break

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/items/{item_id}/related")
def related_items(item_id: str, business_id: str) -> dict[str, Any]:
    require_business(business_id)
    try:
        related = get_related_items(GRAPH, business_id, item_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Item not found") from None
    return {"route": "knowledge_graph", "bedrock_calls": 0, "results": related}


@app.get("/api/items/{item_id}/graph")
def item_graph(item_id: str, business_id: str) -> dict[str, Any]:
    require_business(business_id)
    try:
        return get_item_neighborhood(GRAPH, business_id, item_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Item not found") from None