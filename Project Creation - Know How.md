# Project Creation: Know How

**Project:** StockPilot local prototype  
**Last updated:** 2026-11-04  
**Purpose:** Evolving build journal: what was done, why this path was chosen, what was created, what was verified, and what remains. Update this document at each meaningful implementation, architecture, security, or validation milestone.

## Current Snapshot

- A read-only FastAPI app and dashboard can run on localhost. The server is currently stopped. The UI has four client-side page views with hash-based navigation; it does not load separate HTML pages or add a routing framework.
- The app loads synthetic CSVs, validates their references, and builds an in-memory NetworkX graph.
- Deterministic stock and graph queries are implemented. The low-stock and related-item API responses report `bedrock_calls: 0`.
- Twenty-one tests pass, including GraphRAG API/SSE progress, missing product/location relationship, separate page-view markup, and UI asset checks. They do not prove authentication or production tenant isolation.
- RAGFlow, Bedrock, authentication, and PostgreSQL are not integrated.
- LlamaIndex core is installed in `.venv` through the optional `graphrag` extra for a model-free spike. It is not part of the base install; its package/security approval remains pending. Bedrock integration packages are not installed.
- The current GraphRAG spike is **lexical, not semantic**: it uses keyword overlap, makes zero embedding or Bedrock calls, and does not generate a prose answer. It retrieves local PRD/sample-guide excerpts and augments them with matching graph relationships and stock facts.
- The current local evaluation has 15/15 cases passing and 9/9 required-source checks hitting; it uses only the synthetic dataset and PRD. It is not a baseline comparison or token-savings claim.
- A full-context Bedrock baseline harness is prepared in dry-run-first mode. It has not invoked AWS; actual calls require `--invoke`, a model ID, an SSO profile, and review of expected charges/data transfer.
- Local container memory was budgeted conservatively (~8 GiB) so the prototype runs smoothly on standard developer laptops. This is Docker's reported container memory, not a measurement of free host memory. RAGFlow was not started because its current recommended starting allocation is 16 GB and RAM use is a concern.

## Why This Architecture Path

1. **Keep the first slice local and inspectable.** The PRD expects a responsive browser application, but its core risks are trustworthy stock records, traceable movements, and tenant boundaries. A local Python API, a small dashboard, and synthetic CSVs let us demonstrate these behaviors without a cloud account or deployment pipeline.
2. **Use a graph where relationships are the point.** NetworkX builds an actual in-memory graph from businesses, users, items, categories, locations, stock levels, movements, and explicit item links. The graph supports relationship exploration; it is not the authority for stock arithmetic or permissions.
3. **Avoid Bedrock for deterministic questions.** Low-stock checks and explicit related-item traversals use application code and graph lookups. Their endpoints report zero Bedrock calls. This is a working route, not a measured token-savings claim; baseline evaluation remains future work.
4. **Separate retrieval from the inventory application.** RAGFlow is not a Python library that can be imported into this app. It is a separately operated retrieval service. The app can remain independent of it until the retrieval contract, resource plan, and approved data path are ready.
5. **Add heavier infrastructure only when justified.** PostgreSQL, RAGFlow, Bedrock, authentication, and Docker Compose are later milestones. This keeps the current local demo small and avoids starting services before their resource and security requirements are understood.

## Docker and RAGFlow Decision

Docker is **not currently in the StockPilot application's runtime path**. The app runs with Python, FastAPI, NetworkX, and CSV files. The existing graph and deterministic API remain usable if RAGFlow and Docker are deferred.

RAGFlow retrieval itself still needs a RAGFlow service somewhere. The options are:

| Option | What it means | Trade-offs / prerequisites |
| --- | --- | --- |
| Defer RAGFlow | Continue the graph and deterministic app work; keep a retrieval-provider boundary as a future task. | No RAG document Q&A yet; lowest local resource use and the current recommendation. |
| Use an approved hosted RAGFlow endpoint | Keep this app local and call a remote RAGFlow service through a configured adapter. | Requires an approved account, endpoint, credential handling, network access, and confirmation that the PRD/sample documents may be sent to that service and region. No hosted account is configured. |
| Self-host RAGFlow later | Run RAGFlow in its supported service stack, normally through Docker Compose, and connect the app to its API. | Requires enough Docker memory/storage, local port and credential review, and service configuration. The current Docker allocation is below the documented 16 GB recommended starting point, so do not start it yet. |

Adding Docker later for the StockPilot app's own packaging is independent of adding RAGFlow. Docker Compose can make the app and supporting services easier to start together, but Compose alone does not provide RAG retrieval: a RAGFlow service and an application adapter are still required. Keep RAGFlow optional in development configuration so the deterministic demo can still run when it is unavailable.

## Step Ledger

### 2026-11-04: PRD Review and Feasibility

- **Action:** Read `product-requirements.md` and assessed a lightweight Python application with graph, retrieval, and an AWS-hosted model.
- **Why this route:** The PRD centers on structured stock operations and auditability. A relational source of truth and deterministic rules are better for quantities; graph/RAG/model services can supplement lookups and document answers.
- **Outcome:** Agreed to begin with synthetic data, keep PostgreSQL available as a later persistence option, use RAGFlow for document retrieval in the intended demo, and use Bedrock selectively after approved access is configured.

### 2026-11-04: Synthetic Data Pack

- **Action:** Created the first CSV set for businesses, users, locations, catalog items, movement history, and a derived current-stock view.
- **Why this route:** A reviewable dataset makes entity and relationship decisions concrete before choosing a database or operating on real data.
- **Outcome:** Expanded to 2 synthetic businesses, 5 users, 5 locations, 14 items, 55 movements, 36 stock rows, and 8 explicit item relationships. Added categories and same-tenant links to provide more graph paths; merchandising edges are examples, not product recommendations.
- **Validation:** References, tenant consistency, movement totals, count deltas, thresholds, transfer pairs, and relationship endpoints were checked. Dataset remains synthetic and is not production input.

### 2026-11-04: Workflow, Measurement, and Security Records

- **Action:** Split the LLM dependency material into a diagram-only file and a workflow/evaluation record; created a security and compliance checklist.
- **Why this route:** A compact diagram is easier to review separately from evolving implementation notes and measurement criteria. Security claims need to distinguish evidence from pending controls.
- **Outcome:** Defined code-first inventory queries, RAGFlow retrieval, optional Bedrock synthesis, and a baseline comparison before claiming token reductions. The security file clearly labels missing authentication, authorization, privacy, and infrastructure review as incomplete.

### 2026-11-04: Python Project Scaffold and Graph

- **Action:** Added `pyproject.toml`, `src/stockpilot/`, test configuration, `.gitignore`, and VS Code Python extension recommendations. Implemented CSV loading/validation and a NetworkX `MultiDiGraph` builder.
- **Why this route:** A `src/` layout and package metadata give the prototype a clean module boundary and leave room for a repository/data-access layer and future PostgreSQL adapter.
- **Outcome:** Graph nodes and edges represent business, user, location, item, category, stock, movement, and explicit item relationships. Tenant IDs are carried on nodes and validation rejects cross-business links.
- **Validation:** Initial graph tests passed; the project was moved into an isolated `.venv` for subsequent work. An earlier dependency-install check used the user Python environment because system site-packages were not writable; use `.venv` for future project commands.

### 2026-11-04: Deterministic API and Local UI

- **Action:** Added FastAPI read-only endpoints, a dashboard, stock search, low-stock view, item relationship query, and item-neighborhood graph visualization.
- **Why this route:** It turns the graph/data foundation into a demonstrable local workflow. It also exposes a genuine zero-Bedrock path for structured questions without pretending RAGFlow or Bedrock is already integrated.
- **Outcome:** Business summaries and stock search are deterministic reads. Low-stock results come from graph traversal and explicitly report `bedrock_calls: 0`; related-item traversal explicitly reports `bedrock_calls: 0`; item-neighborhood graph queries are deterministic. The UI can select either synthetic business and visualize its graph neighborhood.
- **Validation:** Six unit tests passed, then localhost smoke checks returned the UI, health endpoint, two businesses, ten low-stock records, zero Bedrock calls, and an item neighborhood. HTML, CSS, and JavaScript were served successfully. No external browser was opened.
- **Safety action:** The Uvicorn process was explicitly stopped at the user's request. Do not leave it running unless asked.

### 2026-11-04: API Query-Scope Tests and RAGFlow Resource Check

- **Action:** Added asynchronous API tests for business-filtered stock results, foreign item/location rejection, and the zero-Bedrock low-stock route. Updated workflow and diagram labels to match the implemented API slice.
- **Why this route:** Validate that supplied business filters constrain current demo queries before introducing retrieval. These are query-scope tests, not authentication tests.
- **Outcome:** Ten tests pass. No login identity exists, so a caller can choose either sample business ID; do not describe the current endpoint filter as secure tenant authorization.
- **Resource check:** Docker reported about 7.6 GiB available to containers. RAGFlow was not started because this is below its recommended 16 GB starting point and the user wants to limit RAM consumption.

### 2026-11-04: AWS-Only GraphRAG Candidate Review

- **Action:** Compared AWS Bedrock Knowledge Bases GraphRAG with LlamaIndex PropertyGraphIndex and Bedrock integrations using current official documentation.
- **Why this route:** Architecture goals prioritize deterministic zero-LLM routing first, keeping NetworkX as the canonical graph, targeting `us-east-1` for optional cloud model benchmarks, and keeping local container memory lightweight.
- **Finding: AWS-managed GraphRAG:** It is managed and would avoid local Docker, but AWS currently lists GraphRAG regions as Frankfurt, London, Ireland, Oregon, N. Virginia, Tokyo, and Singapore; `us-east-1` is not listed. It currently uses S3 as its only GraphRAG data source and builds/uses a Neptune Analytics graph, so it would not directly reuse the in-memory NetworkX graph. Do not select it without revisiting region/data-location requirements.
- **Finding: LlamaIndex:** Its PropertyGraphIndex supports in-memory property graph storage and custom retrievers; official LlamaIndex integrations exist for Bedrock Converse and Bedrock embeddings. The documented built-in graph-store list does not include NetworkX, so the proposed low-change route is a custom retriever/adapter over the existing NetworkX graph rather than maintaining a second graph authority.
- **Decision:** LlamaIndex is the preferred local GraphRAG spike candidate, pending package/license/security review and successful approved Bedrock SSO access. Do not enable default LLM path extraction or LLM synonym retrieval implicitly; those can add Bedrock calls. Begin with deterministic graph links, Bedrock embeddings for document chunks if approved, and optional Bedrock synthesis only when needed.
- **Sources:** [AWS Bedrock GraphRAG with Neptune Analytics](https://docs.aws.amazon.com/bedrock/latest/userguide/knowledge-base-build-graphs.html), [LlamaIndex PropertyGraphIndex](https://developers.llamaindex.ai/python/framework/module_guides/indexing/lpg_index_guide/), [LlamaIndex Bedrock Converse](https://developers.llamaindex.ai/python/framework/integrations/llm/bedrock_converse/), [LlamaIndex Bedrock embeddings](https://developers.llamaindex.ai/python/framework/integrations/embeddings/bedrock/).

### 2026-11-04: Model-Free LlamaIndex GraphRAG Spike

- **Action:** Added `llama-index-core` as an optional extra, projected the existing NetworkX graph into an in-memory `SimplePropertyGraphStore`, and combined local keyword retrieval over the PRD/sample guide with tenant-scoped stock and graph context.
- **Why this route:** It exercises the chosen graph/retrieval path without Docker, AWS credentials, hidden LLM extraction, embedding calls, or generation calls. NetworkX remains the canonical inventory graph; the LlamaIndex graph is a disposable in-memory projection.
- **Outcome:** The API returns source citations, matching entities, stock facts, related items, and a graph neighborhood; the UI presents the evidence and highlights the matching graph context. This is lexical retrieval, not semantic search: it uses keyword overlap, makes zero embedding or Bedrock calls, and does not generate a prose answer.
- **Dependency note:** The `llama-index-core` wheel is 11.9 MB and installed roughly 40 transitive packages in the optional environment. It remains outside the base install. Bedrock integrations are declared separately but have not been installed or invoked.
- **Validation:** Eighteen tests pass, including deterministic document retrieval, graph/stock augmentation, zero model-call accounting, cross-business query exclusion, and UI/API asset checks through ASGI. The FastAPI server remains stopped; no browser was opened.

### 2026-11-04: First GraphRAG Evaluation Run

- **Action:** Added `evaluation/graph-rag-cases-v1.json` with 14 cases and `scripts/evaluate_graph_rag.py`, which exercises the FastAPI GraphRAG route through an in-process ASGI client and saves a JSON result.
- **Why this route:** It creates a repeatable, model-free checkpoint for document citations, item/location resolution, stock facts, related-item links, tenant scoping, latency, and provider-call counts before configuring AWS access.
- **Observed result:** 14/14 cases passed; 9/9 cases with required source files returned those sources. The run recorded 0 Bedrock calls and 0 embedding calls. The initial request took about 1.76 seconds; median warm request latency was about 2.66 ms in the in-process run. A separate live localhost smoke test returned UI/CSS/JS with HTTP 200 and a tea-stock query with 3 citations, on-hand quantity 6, and zero model calls. These figures are local and synthetic-data-only.
- **Limitation:** The expected outcomes are draft, author-defined cases, not stakeholder-approved acceptance criteria. This is not a Bedrock baseline comparison, not semantic retrieval, and not evidence of production quality or token savings.
- **Safety:** Uvicorn was stopped after the live HTTP smoke test. No external browser was opened.

### 2026-11-04: Interactive UI Walkthrough and Evaluation Rerun

- **Action:** Opened the local UI in the integrated browser, switched from Northstar to Harbor, searched for `Desk Lamp`, and submitted a GraphRAG query for its Harbor Showroom stock.
- **Observed behavior:** Harbor showed 6 items, 2 locations, 20 movements, and 1 low-stock pair. The stock search returned exactly the two Desk Lamp location rows. The GraphRAG result showed 5 on hand against threshold 4, linked the compatible Warm LED Bulb, displayed three document citations, and highlighted Desk Lamp's graph neighborhood. The request panel showed evidence-only mode, 0 Bedrock calls, and 0 embedding calls.
- **Validation:** Reran the suite (18/18 pass) and 14-case evaluation (14/14 pass, 9/9 required source checks, zero model calls). The new evaluation recorded about 1.39 s first-request latency and 2.35 ms median warm latency in-process. The live server was stopped after the walkthrough.
- **Safety:** Only `127.0.0.1` and synthetic data were used; no external browser was opened.

### 2026-11-04: GraphRAG Prompt and Evidence UI Refinement

- **Action:** Clarified that the item dropdown chooses the graph center, added tenant-aware example prompts, changed visible document citations to `source file · chunk index`, and scoped graph highlighting to the returned item/stock/location/related-item path. Separated graph entity columns to avoid overlap.
- **Why this route:** Make the graph's navigation purpose explicit, lower demo friction, keep document content compact on screen, and show which relationships actually support a response rather than highlighting the whole neighborhood.
- **Outcome:** The API still returns full retrieved excerpts; only the UI presentation is reduced, so a future Bedrock prompt can consume the full relevant excerpt without losing context. Graph response metadata identifies the exact highlighted nodes/edges.
- **Validation:** The Northstar coffee prompt displayed source/chunk citations and highlighted only the two `used_with` edges to filters and grinder. Tests confirmed the Breakfast Tea query highlights its item-to-stock, stock-to-Main-Shop, and alternative-to-Green-Tea edges. The final run passed 18/18 tests and 14/14 evaluation cases; the local app remains available for review.

### 2026-11-04: No-Matching Product/Location Behavior

- **Action:** Added explicit location-request resolution and a neutral UI state when a product/location combination has no stock relationship in the selected workspace.
- **Why this route:** Do not imply that a product is stocked at a location merely because either entity exists, and do not leave a previous item's graph displayed after a nonmatching query.
- **Outcome:** The API returns no stock facts, no related-item paths, empty highlight metadata, and a clear no-match message. The UI clears the graph-center selection and displays a neutral message. Foreign-tenant locations use the same non-disclosing result.
- **Validation:** Added tests for a missing same-tenant stock relationship and a cross-tenant product/location request. The suite passes 19/19; the 15-case evaluation passes 15/15 with 9/9 source hits and zero model calls. The live UI mismatch query showed the no-match state and cleared graph.

### 2026-11-04: Bedrock Baseline Harness Preparation

- **Action:** Added `scripts/evaluate_bedrock_baseline.py` and a separate `bedrock-baseline` optional dependency. The runner assembles the complete PRD and synthetic sample context for each of the 15 evaluation questions and asks for structured JSON with facts and source filenames.
- **Why this route:** Reuse the same cases for a fair full-context Bedrock comparison while keeping model use, expected charges, and AWS data transfer explicitly opt-in. The local GraphRAG candidate remains runnable without this dependency.
- **Safety:** Default execution is dry-run only. `--invoke` requires an approved model ID and a profile explicitly configured for SSO. No credentials were requested, read, or committed; no Bedrock call was made.
- **Dry-run result:** 15 prompts prepared; 9 source files; 37,416 context characters per case before the question/system instructions. Character counts are not token estimates. The script does not infer AWS cost.

### 2026-11-04: Separate UI Page Views

- **Action:** Split the browser UI into Overview, Stock Register, Knowledge Graph, and LLM Routing views with hash-based client navigation, active-tab state, and browser back/forward support. Overview now has its own replenishment-watch preview and a route to the full low-stock register.
- **Why this route:** Each tab should feel like a distinct page without duplicating HTML, reloading the application, adding a client-side routing framework, or increasing model/backend use.
- **Outcome:** Only the selected view is visible; switching views changes the URL hash. The existing workspace state and dashboard logic are reused.
- **Validation:** Twenty tests pass. A local UI walkthrough visited Overview, Stock Register, Knowledge Graph, and LLM Routing, then used browser back to return to the prior view. FastAPI was stopped after the walkthrough.

### 2026-11-04: Live Pipeline Progress and LLM Status

- **Action:** Added a streaming `/api/graph-rag/stream` endpoint and a Knowledge Graph view progress panel with a percentage bar, sequential step statuses, and a separate LLM activity/call list.
- **Why this route:** Show actual retrieval work as it occurs instead of a timer-based animation. The UI can display provider/model/operation/status/token details from future `model_call` events.
- **Observed stages:** Prepare knowledge graph, retrieve document passages, resolve workspace entities, read stock facts, traverse knowledge graph, assemble cited evidence, and Bedrock generation.
- **Current model state:** Bedrock generation is marked skipped/not invoked because this local path returns evidence only. The UI must not imply model work or progress until an actual model integration emits those events.
- **Validation:** SSE test verifies event order and final 100% completion. Twenty-one tests pass; live UI showed each stage and the explicit skipped Bedrock status. No AWS request was made.

### 2026-11-04: Demo-Paced Progress Bar

- **Action:** Added a client-side queue that eases the progress bar through backend-reported milestones over approximately 3.4 seconds.
- **Why this route:** Make a lightweight pipeline legible in a client demo while keeping actual retrieval and stage-status events live.
- **Outcome:** The backend and result delivery are not delayed. The step list updates immediately; only the percentage bar is paced and labeled accordingly. The Bedrock stage remains explicitly skipped until a real invocation is integrated.
- **Validation:** UI smoke showed progress reaching 100% with completed stage statuses and no LLM calls. Test suite remains 21/21; server is stopped after the walkthrough.

## GraphRAG Options: Observed Comparison

This is not a performance bake-off. LlamaIndex behavior below was exercised in the local synthetic-data prototype. RAGFlow was not installed or run; its column describes documented capabilities and deployment trade-offs only.

| Dimension | LlamaIndex spike: observed | RAGFlow: documented, not observed here |
| --- | --- | --- |
| Application fit | Optional Python dependency runs in the app process and projects the existing NetworkX graph into an in-memory LlamaIndex property graph. | Separate retrieval service with its own UI, ingestion pipeline, APIs, and service dependencies. The StockPilot app would call it over an API. |
| Current retrieval | Keyword overlap over the PRD and sample-data guide, followed by tenant-scoped entity/stock lookup and graph traversal. | Supports configurable document parsing/chunking, embeddings, retrieval/reranking, citations, and APIs; its indexing settings and answer quality have not been tested with this dataset. |
| Model use | Observed GraphRAG query: 0 embedding calls, 0 Bedrock calls, and no generated prose. | Not measured. A configured RAGFlow pipeline may call Bedrock for embeddings, reranking, parsing, or generation depending on configuration. |
| Graph reuse | Existing NetworkX graph remains canonical; LlamaIndex gets a disposable in-memory projection. The adapter is 62 lines. | RAGFlow can create/use document graph artifacts, but reuse of this app's existing NetworkX graph would require a tested integration path; that was not evaluated. |
| Code/dependencies | Three GraphRAG-specific modules total 259 lines: graph adapter (62), document retrieval (97), query orchestration (100). LlamaIndex core is optional and brought about 40 transitive packages. | No RAGFlow integration code was written, so a line-count comparison would be speculative. Its UI may reduce custom ingestion/interface code, while the separate service still needs deployment and app integration. |
| Local operations | No Docker service is needed; the graph projection is in process. | Local self-hosting requires a separate Docker-based stack. The current Docker allocation (about 7.6 GiB) is below the project's documented 16 GB recommended starting point. |

### Advantages and Disadvantages

**LlamaIndex advantages observed or directly supported by this spike:** it can sit in the Python app, reuse the existing graph through a small projection, keep routine questions model-free, and return local document citations plus graph facts. It avoids starting a separate retrieval service.

**LlamaIndex disadvantages observed:** the local retriever is lexical, not semantic; it cannot yet understand paraphrases, generate a prose answer, or use Bedrock embeddings. The 259 lines are custom retrieval/integration code, and the optional core package adds a sizeable dependency set. Package approval remains pending.

**RAGFlow advantages documented but not tested:** it offers a ready-made ingestion and administration UI, configurable parsing/chunking, retrieval controls, citations, and an API that can reduce custom document-pipeline work.

**RAGFlow disadvantages for this project:** local deployment adds a separate service stack and is currently blocked by Docker memory headroom. It would still need integration with the StockPilot app and a verified way to incorporate the canonical NetworkX graph. No local latency, quality, model-call, or code-size comparison exists yet.

**Conclusion:** LlamaIndex is currently the better fit for a low-resource, code-owned prototype; this is not evidence that it is universally better than RAGFlow. RAGFlow may be preferable if its managed ingestion/UI is more valuable than keeping the prototype entirely in-process and local.

## Recommended Next Step

Create a small, versioned evaluation set from the existing synthetic data and PRD before adding Bedrock embeddings or answer generation. Start with about 10-15 questions covering exact stock lookup, low-stock thresholds, related-item traversal, PRD policy lookup, and mixed document-plus-stock questions. For every case, record the expected route, tenant, entities/relationships, expected stock facts, expected citation source, and whether a generated answer is actually required.

Run the current lexical GraphRAG path first and measure retrieval hit rate, entity/relationship correctness, stock-fact correctness, citation correctness, latency, and model calls. This requires no AWS access. Once approved SSO is available, run the same cases against a Bedrock full-context baseline with a matching structured response contract, then compare correctness and Bedrock input/output tokens separately from embedding usage. Do not claim a token reduction until that comparison is complete.

## Project File Inventory

### Existing Input

| File | Origin / purpose |
| --- | --- |
| `product-requirements.md` | Existing user-provided PRD; defines MVP workflows, acceptance criteria, constraints, and open questions. |

### Project and Documentation

| File | Purpose |
| --- | --- |
| `README.md` | Setup, test, and localhost run instructions; current feature and limitation summary. |
| `pyproject.toml` | Python package metadata, runtime/dev dependencies, package data, and pytest configuration. |
| `.gitignore` | Excludes virtual environments, caches, build artifacts, and local environment files. |
| `.vscode/extensions.json` | Recommends Python and Python environment extensions in VS Code. |
| `llm-dependency-flow.md` | Diagram-only use-case view of deterministic, retrieval, and optional generation paths. |
| `llm-dependency-workflow.md` | Routing rules, baseline/token evaluation, GraphRAG candidate assessment, decision log, and current implementation progress. |
| `security-and-compliance-review.md` | Evidence-based security/compliance checklist; distinguishes demo checks from missing production controls. |
| `Project Creation - Know How.md` | This chronological build journal, architecture rationale, decisions, and file inventory. |

### Sample Data

| File | Purpose |
| --- | --- |
| `sample-data/README.md` | Dataset definitions, expected relationships, validation checks, and synthetic-data caveats. |
| `sample-data/businesses.csv` | Synthetic business/tenant records. |
| `sample-data/users.csv` | Synthetic owner, manager, and staff records linked to businesses. |
| `sample-data/locations.csv` | Synthetic stock locations linked to businesses. |
| `sample-data/items.csv` | Synthetic catalog items with business-scoped SKUs and categories. |
| `sample-data/item_relationships.csv` | Eight illustrative same-business item-to-item graph edges. |
| `sample-data/stock_movements.csv` | Synthetic opening stock, receipt, count, adjustment, and transfer events. |
| `sample-data/current_stock.csv` | Derived on-hand/threshold view; the movement ledger is used to validate its totals. |

### Application and Tests

| File | Purpose |
| --- | --- |
| `src/stockpilot/__init__.py` | Declares the Python package. |
| `src/stockpilot/data.py` | Loads CSVs and validates identifiers, required references, roles, and tenant-consistent relationships. |
| `src/stockpilot/graph.py` | Builds the in-memory NetworkX graph from sample entities and events. |
| `src/stockpilot/service.py` | Deterministic tenant-filtered stock, low-stock, summary, graph-neighborhood, and related-item query logic. |
| `src/stockpilot/documents.py` | Splits the PRD and sample-data guide into cited chunks and retrieves them by local keyword overlap. |
| `src/stockpilot/llama_graph.py` | Builds an in-memory LlamaIndex graph projection from the canonical NetworkX graph and traverses explicit item links. |
| `src/stockpilot/graph_rag.py` | Combines local document hits with business-scoped graph relationships and stock facts; does not call a model. |
| `src/stockpilot/main.py` | FastAPI app, read-only API routes, and local static-file serving. |
| `src/stockpilot/static/index.html` | Dashboard structure and accessible UI labels. |
| `src/stockpilot/static/app.css` | Responsive visual design and graph/table presentation. |
| `src/stockpilot/static/app.js` | Local API calls, stock search/filtering, graph drawing, and route trace. Uses text nodes for sample data labels. |
| `tests/test_graph.py` | Graph/data, deterministic document retrieval, GraphRAG context assembly, missing product/location relationship, low-stock, relationship, neighborhood, and API query-scope tests. |
| `evaluation/graph-rag-cases-v1.json` | Versioned 14-case evaluation set with expected entities, facts, related items, and citations. |
| `scripts/evaluate_graph_rag.py` | Calls the local FastAPI route in-process and reports per-case correctness, source hits, latency, and model-call counts. |
| `scripts/evaluate_bedrock_baseline.py` | Builds a local dry-run report or, only with explicit `--invoke`, sends the same evaluation cases with full context to Bedrock and records usage tokens. |
| `evaluation/results/graph-rag-v1-local.json` | Recorded result from the first local synthetic/PRD evaluation run. |

### Local-Only Generated Artifacts

- `.venv/`: isolated Python environment; ignored by Git and not part of the source deliverable.
- `.pytest_cache/`, `__pycache__/`: generated test/interpreter caches; ignored or should remain untracked.

## Current Limits and Safety Notes

- The app is read-only and binds to `127.0.0.1` when run with the documented command. It has no authentication; the business selector/query parameter is not authorization.
- Only synthetic data should be used. Do not expose the app or RAGFlow ports to a network without review.
- The current graph is in memory and rebuilt from CSV at application startup. No PostgreSQL integration or persistence exists.
- RAGFlow and Bedrock are not configured. The GraphRAG spike uses local keyword overlap rather than embeddings. No LLM token reduction has been measured; the current local path makes zero embedding and Bedrock generation calls.
- Docker's reported memory is not host free memory. Recheck resource allocation before any container stack startup.
- The security checklist is not a formal audit, compliance certification, or legal advice.

## Next Steps and Rationale

1. **Keep the FastAPI server stopped by default.** Restart only for an explicitly requested local test/demo; use the documented loopback address.
2. **Review the 15-case evaluation set with stakeholders.** Confirm the client questions, tenant scope, expected facts, related items, and citation sources; current pass results only confirm author-defined synthetic expectations. Do not start a Bedrock baseline until these expectations are accepted.
3. **Review the LlamaIndex extra.** Check package provenance, licenses, and the larger transitive dependency set through the approved OSS/security process before client distribution.
4. **Confirm the approved Bedrock SSO path and `us-east-1` model access.** Verify the Converse model and an embedding model are enabled; no credentials belong in the repository.
5. **Compare against the Bedrock baseline.** Use the same questions and structured response contract; record correctness, citations, input/output tokens, and calls before claiming savings.
6. **Add semantic retrieval or synthesis only if the results justify it.** Install the separate Bedrock embedding extra after approval, measure its calls, keep lexical/evidence-only fallback available, and do not enable implicit LLM extraction or synonym expansion.
7. **Before real pilot data, implement authentication and authorization.** Derive tenant scope from authenticated identity, add cross-tenant denial tests, and complete the security/compliance gates.
8. **Add PostgreSQL and Docker Compose when persistence or repeatable environment setup is needed.** Keep optional services out of the default graph-only startup. Reassess AWS-managed GraphRAG only if its region and Neptune/S3 constraints become acceptable.

## Update Protocol

After each meaningful project step, append a dated ledger entry with the action, rationale, files affected, validation evidence, and known limitations. Update the file inventory when files are added, removed, or repurposed. Change status only when backed by a test, configuration, or other concrete evidence. Keep credentials and real customer data out of this report.
