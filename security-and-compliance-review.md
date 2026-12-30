# StockPilot Security and Compliance Review

**Status:** Initial checklist; not a formal audit or legal assessment  
**Last updated:** 2026-11-04  
**Current scope:** Synthetic sample data and localhost proof of concept, including an optional model-free GraphRAG spike

This is a living build checklist. `Verified` means only that the stated evidence exists for the current prototype; it does not certify the product or its infrastructure. Record evidence and re-review each item before client demonstration, pilot data, and production use. Keep credentials and sensitive customer data out of this file and the repository.

## Current Review

| Area | Check | Status | Evidence / next action |
| --- | --- | --- | --- |
| Sample data | Demo records are synthetic, not copied from a real business. | Verified | `sample-data/` is explicitly labeled synthetic. |
| Sample data | Movement references, tenant boundaries, balances, thresholds, and transfer pairs are internally consistent. | Verified | CSV validation passed; rerun after data changes. |
| Application | Prototype binds to `127.0.0.1` and currently exposes read-only demo routes. | Verified for current run | Local server command and HTTP smoke check; this is not a security boundary and must not be exposed to a network. |
| Application | Authentication, authorization, and tenant isolation are enforced by application code. | Not implemented | Required before treating the demo as a multi-user or secure inventory system. |
| API tests | Stock, low-stock, item graph, and location routes preserve the supplied business filter. | Verified as query-scope behavior | Route tests cover foreign item/location 404s and tenant-filtered stock; they do not prove caller authorization because authentication is not implemented. |
| Knowledge graph | Query endpoints filter results by the supplied business ID. | Implemented for synthetic demo | No caller identity is verified; this is a data filter, not authorization or production tenant isolation. Add authentication and cross-tenant access tests before pilot use. |
| GraphRAG spike | Local document passages and graph context are combined without external model calls. | Verified for synthetic demo | Keyword retrieval is local; LlamaIndex graph projection, stock context, citations, and cross-business exclusion are covered by tests. This is not semantic/vector retrieval and has not been tested with real documents. |
| Evidence presentation | UI displays source file and chunk index while the API retains the retrieved excerpt for future approved synthesis. | Verified for local demo | UI check confirms concise references; API tests confirm excerpts and indexes are present. Treat source text as untrusted input if later passed to an LLM. |
| Graph highlighting | Only returned query-path nodes and edges receive the highlight style. | Verified for synthetic demo | UI walkthrough confirmed two related-item paths for coffee; tests assert exactly three selected edges for the tea/stock/location query. |
| Pipeline progress display | Stage statuses reflect actual backend events; the bar alone uses a roughly 3.4-second demo pacing. | Verified for local demo | UI labels this pacing; it does not delay retrieval, results, or change stage/model status. Bedrock remains explicitly skipped on this route. |
| Pipeline progress | UI progress comes from backend retrieval-stage events; no simulated time-based progress is used. | Verified for local demo | SSE tests verify ordered progress events; current Bedrock stage reports skipped/not invoked. Future model-call details must be populated only from real provider events. |
| Evaluation corpus | The initial evaluation uses synthetic inventory and the local PRD/sample guide only. | Verified for current run | Fifteen cases passed through the in-process API; no AWS model or external service was called. Cases are draft expectations and need stakeholder review before sales claims. |
| Bedrock baseline runner | Default mode makes no AWS requests; invocation requires explicit `--invoke` and an SSO-configured profile. | Verified by dry run | Bedrock baseline script is prepared but not invoked. An actual run sends the PRD and synthetic CSVs as full context for each case; review the model, region, data path, and expected charges first. |
| Product/location matching | An explicit product/location request without a same-tenant stock record returns no stock facts or graph path. | Verified for synthetic demo | Tests cover an absent stock relationship and a foreign-tenant location; UI shows a neutral no-match state instead of stale graph context. |
| Local services | Docker services bind only to intended local interfaces and use non-default credentials. | Not reviewed | Docker Engine is available with about 7.6 GiB exposed memory; RAGFlow was not started because this is below its 16 GB recommended starting point. Check Compose binding and credentials before startup. |
| AWS / Bedrock | Approved SSO/IAM access works without committed static credentials. | Not configured | Confirm the approved container credential path and `us-east-1` model access. |
| Data handling | Real customer data is not sent to RAGFlow, embeddings, or Bedrock without approval. | Pending | Keep synthetic data for the demo; document data classes, region, retention, and provider settings before pilot. |
| LLM behavior | Retrieved content is treated as untrusted; model output cannot perform stock mutations. | Not implemented | Add prompt-injection tests; require application authorization and validation for any future write action. |
| Secrets and logs | Tokens, credentials, and sensitive prompt content are excluded from source control and logs. | Not implemented | Review configuration, logging, and error paths; use approved secret handling. |
| Dependencies | Python packages and container images are pinned and checked for known vulnerabilities. | Not implemented | Add dependency/container scanning and patch process before client pilot. LlamaIndex core is an optional dependency in the local spike; its larger transitive dependency set requires approved OSS/security review. Bedrock integration packages are not installed. |
| Model/data path | All embedding and generation requests use approved Amazon Bedrock models and region. | Pending | Candidate GraphRAG plan uses Bedrock only; confirm embedding and Converse model entitlement in `us-east-1`, SSO/IAM credential flow, and permitted document data classes before sending content. |

## Security Gates

### Before a Client Demo

- Use synthetic data only unless the data owner and project security checklist approve otherwise.
- Keep the app and RAGFlow local; do not expose ports to the network without an explicit need and review.
- Do not commit AWS credentials, SSO cache files, API keys, or `.env` secrets.
- Confirm which model provider and region receive prompts, retrieved passages, and telemetry.
- Ensure the demo makes clear that item relationships and inventory records are fictional.
- Review logs, screenshots, and displayed errors for secrets or personal data.

### Before a Pilot with Business Data

- Implement and test authentication, role authorization, and server-side tenant isolation across API, graph, RAG retrieval, exports, and logs.
- Define data classification, allowed model inputs, retention, deletion, export, backup, restore, and incident ownership with stakeholders.
- Threat-model document ingestion and retrieval, including malicious instructions in documents, cross-tenant retrieval, unsafe file types, and excessive permissions.
- Keep stock mutations deterministic, authorized, transactional, and auditable; the LLM must not be the authority for quantities or permissions.
- Verify TLS in transit, encryption at rest, least-privilege AWS access, approved region/model access, and credential rotation or SSO expiry behavior.
- Add automated access-control, tenant-isolation, input-validation, dependency, and recovery tests.
- Complete a security review through the standard security review process and document any required privacy/legal review for the selected jurisdiction.

## Compliance and Quality Checks

| Requirement | Status | Evidence / decision needed |
| --- | --- | --- |
| Business data isolation and role authorization | Required by PRD; not implemented | Verify owner/staff permissions and cross-business denial with automated tests. |
| Data in transit and at rest protection | Required by PRD; not verified | Confirm local and eventual deployed configuration, including databases, backups, and providers. |
| Auditability of stock changes | Required by PRD; not implemented | Preserve actor, timestamp, operation, reason, and immutable movement history. |
| Data retention, export, deletion, and privacy | Open in PRD | Agree policies and target markets before any real business data is used. |
| Jurisdiction-specific obligations | Unknown | Determine after target geography and data types are selected; obtain appropriate legal/privacy review. |
| WCAG 2.2 AA | Proposed in PRD; not tested | Confirm stakeholder target and test responsive workflows with accessibility checks. |
| Availability, backup, and recovery objectives | Open in PRD | Set pilot expectations and verify backup restoration before launch. |
| Performance and concurrency targets | Open in PRD | Agree expected data volumes and load profile, then measure. |
| Third-party and open-source licensing | Not reviewed | Review RAGFlow, model, and dependency terms for the intended demo and deployment. |

## Review Log

| Date | Scope | Result / follow-up |
| --- | --- | --- |
| 2026-11-04 | Synthetic CSV dataset and planned local prototype | Dataset integrity and tenant references validated. No application, Docker, AWS, privacy, or formal compliance audit has been performed. |
| 2026-11-04 | Local dashboard and read-only API | Loopback binding, UI response, business list, low-stock route, and graph endpoint passed a localhost smoke check. No browser automation or security audit has been performed. |
| 2026-11-04 | Tenant-scoped API query tests | Route-level query-scope tests pass for current synthetic data. Authentication, authorization, and production tenant isolation remain unimplemented. |
| 2026-11-04 | Model-free GraphRAG spike | Local keyword retrieval, LlamaIndex graph projection, stock/relationship augmentation, and UI/API asset checks pass in the test suite. No Bedrock or embedding calls are configured; package approval and security review remain pending. |
| 2026-11-04 | Local GraphRAG evaluation | Fifteen synthetic/PRD cases passed; 9/9 required source checks hit; zero embedding and Bedrock calls. This is not a Bedrock baseline comparison and does not establish a token-savings claim. |
| 2026-11-04 | Prompt, citation, and graph-path UI refinement | Prompt preloads and focused graph-path highlights were exercised in the local UI. Evidence display is compact; full excerpts remain available in API payloads. |
| 2026-11-04 | Interactive localhost walkthrough | Switched to the Harbor synthetic tenant, searched Desk Lamp, and verified stock/threshold, citations, related bulb, highlighted graph, and zero model-call indicators. The app remained loopback-only and was stopped afterward. |
| 2026-11-04 | Product/location no-match handling | Live UI and tests confirmed a product/location mismatch shows no stock/related results and clears the prior graph context; cross-tenant details are not exposed. |
| 2026-11-04 | Bedrock baseline harness preparation | Full-context prompt dry run prepared for 15 cases; 0 AWS calls. Invocation is guarded by explicit opt-in and SSO-profile validation; model/cost approval remains pending. |