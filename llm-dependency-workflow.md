# StockPilot LLM Dependency Workflow

**Status:** Living architecture and evaluation record  
**Last updated:** 2026-11-04  
**Current stage:** Planning; localhost implementation and baseline measurements pending

This document tracks routing rules, evaluation, decisions, and implementation progress. The diagram is maintained separately in [llm-dependency-flow.md](llm-dependency-flow.md). Security and compliance checks are tracked in [security-and-compliance-review.md](security-and-compliance-review.md).

## Routing Rules

- **Avoid Bedrock when code can answer directly.** Inventory quantities, threshold comparisons, movement arithmetic, authorization checks, and stable response formatting belong in application code. The graph can resolve relationships; the authoritative stock data supplies current quantities.
- **Use RAGFlow for document retrieval.** Retrieve relevant passages from the PRD and approved reference documents. Return citations or excerpts without generation when that satisfies the request.
- **Use Bedrock selectively.** Call it when the user explicitly needs synthesis, explanation, or language transformation that deterministic composition cannot provide. Send only the retrieved evidence and required stock facts, not the entire catalog and document set.
- **Do not guess.** If the question is ambiguous or sources do not contain the answer, request clarification or report that evidence is unavailable.
- **Keep model use visible.** Record whether each response used no generative model, retrieval/embedding only, or Bedrock generation. Count embedding usage separately from Bedrock generation usage.

## Baseline and Evaluation

### Comparison

Compare a fixed, versioned set of representative questions in two modes:

1. **Baseline:** Send each question to Bedrock with the full relevant sample inventory and reference-document context, using a fixed prompt and response schema.
2. **Candidate:** Route the same question through the target workflow above. Use the same answer requirements and evaluate correctness against the same expected result.

Use the synthetic files in `sample-data/` and this PRD as the initial corpus. Replace or extend the evaluation set when approved sample or pilot data becomes available. Record model ID/version, prompt version, RAGFlow configuration, graph version, and evaluation-set version for each run.

### Metrics to record

- Bedrock generation calls per question and total calls.
- Bedrock input and output tokens per question and in total.
- Embedding calls/tokens and other retrieval-model usage, reported separately.
- Questions answered directly by deterministic code, retrieval-only, and Bedrock synthesis.
- Answer correctness, required-field/schema validity, and citation/evidence correctness.
- End-to-end latency and, when usage data is available, estimated cost by provider/service.

A direct application response has **zero Bedrock generation tokens**; it does not imply zero embedding or other service usage. Report both Bedrock generation usage and total model usage so the comparison remains honest.

### Calculations

For the same evaluation set:

`Bedrock token reduction (%) = 100 * ((baseline Bedrock input + output tokens) - (candidate Bedrock input + output tokens)) / (baseline Bedrock input + output tokens)`

Also report the absolute token counts and the number of Bedrock calls. Do not use the percentage alone, and do not claim a quality-preserving reduction unless candidate correctness and evidence quality are checked against the baseline and expected answers.

No numerical reduction target is set yet. Establish the baseline first, inspect any quality or latency trade-offs, then agree on a target with stakeholders. If the baseline token total is zero, the percentage is undefined; report absolute usage instead.

## GraphRAG Candidate

**Preferred candidate for a small evaluation spike:** LlamaIndex PropertyGraphIndex/retriever components alongside the existing NetworkX graph, with Amazon Bedrock as the only model provider. LlamaIndex core is installed only through the optional `graphrag` extra for a local model-free spike; organizational package review and Bedrock access are still pending.

- Keep NetworkX and the deterministic inventory services as the authority for stock and known relationships. The documented LlamaIndex graph-store list does not include NetworkX; use a custom retriever/adapter rather than silently maintaining a second graph copy.
- The current demo is **lexical, not semantic**: it uses keyword overlap to retrieve PRD/sample-guide passages, resolve known entities, and traverse the LlamaIndex graph projection. It makes zero embedding or Bedrock calls and does not generate a prose answer. A future semantic-retrieval step may use approved Bedrock embeddings; Bedrock Converse remains optional for synthesis.
- Disable implicit LLM-based graph extraction and synonym retrieval unless a measured use case justifies their Bedrock calls. Existing CSV relationships should be loaded deterministically.
- Recheck SSO/IAM behavior with the approved profile and confirm the selected Bedrock model and embedding model are enabled in `eu-north-1` before implementation.

AWS-managed Bedrock GraphRAG is not the first choice for the current plan: AWS documents it as using S3 as its GraphRAG data source and Neptune Analytics for the graph, and its listed regions do not include `eu-north-1`. This would not directly reuse the current in-memory NetworkX graph.

References: [AWS Bedrock GraphRAG](https://docs.aws.amazon.com/bedrock/latest/userguide/knowledge-base-build-graphs.html), [LlamaIndex PropertyGraphIndex](https://developers.llamaindex.ai/python/framework/module_guides/indexing/lpg_index_guide/), [Bedrock Converse integration](https://developers.llamaindex.ai/python/framework/integrations/llm/bedrock_converse/), [Bedrock embeddings integration](https://developers.llamaindex.ai/python/framework/integrations/embeddings/bedrock/).

## Decision Log

| Date | Decision / observation | Status |
| --- | --- | --- |
| 2026-11-04 | Keep Bedrock out of deterministic inventory lookups and calculations. | Proposed for prototype |
| 2026-11-04 | Use RAGFlow for document retrieval; return cited evidence directly when synthesis is unnecessary. | Proposed for prototype |
| 2026-11-04 | Build sample-data graph relationships deterministically; do not require an LLM to create the initial graph. | Proposed for prototype |
| 2026-11-04 | Measure against a full-context Bedrock baseline before claiming token reduction. Track embeddings separately. | Required evaluation rule |

## Progress Record

| Stage | Status | Evidence / next update |
| --- | --- | --- |
| Synthetic sample data | Complete | `sample-data/` contains 2 tenants, 5 users, 5 locations, 14 items, 55 movements, 36 stock rows, and 8 explicit item relationships; tenant boundaries, ledger totals, thresholds, and transfers validated. |
| Local dashboard and API | Initial version | Responsive read-only UI has separate Overview, Stock Register, Knowledge Graph, and LLM Routing views using client-side hash navigation. GraphRAG progress is streamed from actual backend stages; Bedrock is explicitly skipped on the current evidence-only path. No user authentication is implemented. |
| Routing workflow | Initial routes implemented | Business summaries and stock search are deterministic data reads. Low-stock results use graph traversal and explicitly report `bedrock_calls: 0`; related-item traversal explicitly reports `bedrock_calls: 0`; item-neighborhood graph queries are deterministic. Natural-language routing is not implemented. |
| Knowledge graph | In-memory version implemented | NetworkX graph is built from sample entities, categories, movements, stock rows, and item links; the complete suite passes (19 tests). |
| Tenant-scoped API checks | Route tests added | Tests verify selected-business stock filtering and reject foreign-business item/location queries. These are query-scope checks only; without authentication they do not prove authorization or production tenant isolation. |
| GraphRAG retrieval | Model-free spike implemented | Optional LlamaIndex core projects the canonical NetworkX graph in memory; deterministic keyword retrieval returns PRD/sample-guide citations and augments them with scoped stock/relationship facts. Current path uses zero embedding and Bedrock calls. AWS-managed Bedrock GraphRAG is not listed in `eu-north-1`; Bedrock integration remains pending. |
| Bedrock integration | Not started | Configure approved SSO/IAM access for `eu-north-1`; do not commit credentials. |
| Candidate evaluation | Local run complete; stakeholder review pending | `graph-rag-cases-v1.json`: 15/15 cases passed; 9/9 required source checks hit; 0 embedding and Bedrock calls. This validates only the local lexical path against author-defined expectations, not semantic quality or a baseline reduction. Review expected answers before baseline comparison. |
| Bedrock baseline harness | Prepared; not invoked | `scripts/evaluate_bedrock_baseline.py` assembles the full-context prompts. Default dry run makes zero AWS requests; `--invoke` requires explicit opt-in, model ID, and an SSO-configured profile. |
| Bedrock baseline | Pending case/model/cost approval and SSO access | After the 15 cases and expected spend are accepted and SSO/model access is confirmed, run the same question set with the structured response contract; record input/output tokens, quality, latency, and cost. |
