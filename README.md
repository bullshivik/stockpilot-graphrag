# StockPilot ? Multi-Tenant Inventory Knowledge Graph & GraphRAG Engine

[![Live Interactive Demo](https://img.shields.io/badge/Live_Demo-Open_in_Browser-0f766e?style=for-the-badge)](https://bullshivik.github.io/stockpilot-graphrag/)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12+-2563eb?style=for-the-badge)](./pyproject.toml)
[![FastAPI + LlamaIndex](https://img.shields.io/badge/Stack-FastAPI_%7C_NetworkX_%7C_LlamaIndex-1e293b?style=for-the-badge)](./src/stockpilot)

> **Try the Live Interactive Demo directly in your browser (no login or install needed):**  
> **[https://bullshivik.github.io/stockpilot-graphrag/](https://bullshivik.github.io/stockpilot-graphrag/)**

**StockPilot** is an evidence-first inventory intelligence and **GraphRAG** web application combining a **tenant-isolated NetworkX + LlamaIndex Knowledge Graph** with **deterministic lexical document retrieval** and **Server-Sent Events (SSE) pipeline telemetry**?answering operational inventory and policy questions with cited evidence while avoiding unnecessary LLM calls and cross-tenant data leaks.

---

## Key Engineering Highlights

- **Smart Query Routing (Zero-LLM Where Deterministic Rules Suffice):** Low-stock threshold checks, SKU lookups, and explicit item-relationship traversals execute directly over the in-memory Knowledge Graph (`0` LLM calls, `0` embedding calls, deterministic accuracy).
- **Hybrid LlamaIndex GraphRAG + Lexical Document Evidence:** Projects validated `NetworkX` entity/stock/movement graphs into a `LlamaIndex` graph store alongside section-chunked policy documents, returning cited facts, related entities, and highlighted SVG neighborhood subgraphs.
- **Strict Multi-Tenant Boundary Enforcement:** Every node, edge, SKU, warehouse location, and movement event is validated and scoped by `business_id`?preventing cross-workspace entity resolution even under adversarial prompts.
- **Real-Time SSE Retrieval Telemetry:** Streams step-by-step retrieval progress (`graph_store` -> `documents` -> `entities` -> `stock` -> `relationships`) to an animated browser pipeline inspector.
- **Built-In 22-Case Automated GraphRAG Evaluation Suite:** Includes a reproducible evaluation harness (`scripts/evaluate_graph_rag.py`) and `30` `pytest` unit/integration tests verifying tenant isolation, graph traversal, and cited retrieval.

---

## Interactive Views

1. **Overview:** Multi-workspace KPI summary (`Catalog Items`, `Locations`, `At/Below Threshold`, `Movement Events`) and live replenishment watch table.
2. **Stock Register:** Instant SKU / item / warehouse search and deterministic graph-backed low-stock filtering.
3. **Knowledge Graph & GraphRAG Studio:** Interactive SVG entity-relationship graph explorer (`User`, `Movement`, `Item`, `Category`, `Stock`, `Location`) paired with live streaming GraphRAG query execution and cited source chunks.
4. **LLM Routing Architecture:** Visual breakdown showing which operational queries resolve deterministically via graph rules vs. hybrid retrieval vs. optional foundation-model synthesis.

---

## Run Locally (FastAPI + LlamaIndex)

```bash
python -m venv .venv
# Windows: .\.venv\Scripts\Activate.ps1   |   macOS/Linux: source .venv/bin/activate
pip install -e ".[dev,graphrag]"

# Run the 30-test suite
pytest -v

# Run the 22-case GraphRAG benchmark suite
python scripts/evaluate_graph_rag.py --output evaluation/results/graph-rag-v1-local.json

# Start the FastAPI server at http://127.0.0.1:8000 (OpenAPI docs at /docs)
uvicorn stockpilot.main:app --host 127.0.0.1 --port 8000
```

## Run with Docker

```bash
docker build -t stockpilot-graphrag .
docker run --rm -p 7860:7860 stockpilot-graphrag
# Open http://localhost:7860
```

---

## Repository Structure

- `src/stockpilot/main.py` ? FastAPI routes, OpenAPI schema, and SSE streaming `/api/graph-rag/stream` endpoint
- `src/stockpilot/graph.py` & `llama_graph.py` ? Tenant-validated `NetworkX` knowledge graph & `LlamaIndex` projection
- `src/stockpilot/graph_rag.py` & `documents.py` ? Hybrid entity-linking, graph neighborhood extraction, and cited document chunking
- `src/stockpilot/static/` ? Zero-build vanilla JS/CSS/SVG multi-view browser client
- `docs/` ? Pre-compiled interactive browser demo auto-deployed to GitHub Pages
- `tests/test_graph.py` ? `30` automated unit, API, and tenant-isolation tests
- `evaluation/` & `scripts/` ? Versioned `22`-case GraphRAG evaluation benchmark and optional AWS Bedrock baseline comparator
- `sample-data/` ? Synthetic multi-tenant retail & showroom inventory datasets
