# StockPilot Product Requirements Document (PRD)

## 1. Goals & Objectives

### 1.1. Project Objectives
- Goal 1: Help an SMB establish and maintain a usable, accurate record of its stock.
- Goal 2: Give owners and staff timely visibility into stock by item and location, including items that may need replenishment.
- Goal 3: Reduce time spent on routine receiving, counting, lookup, and reconciliation work.

### 1.2. Measurable Outcomes & Success Criteria
The analyst brief contains no research baseline or approved numeric targets. During discovery, collect a baseline from pilot businesses and agree numeric targets before evaluating product success.
- **For Goal 1:** Measure inventory record accuracy by comparing system quantities with sampled physical counts. Report the percentage of sampled SKU-location records matching within an agreed tolerance.
- **For Goal 2:** Track stockout incidents for items managed in StockPilot and the proportion of low-stock alerts that users review or act on. Agree definitions and baseline with pilot users.
- **For Goal 3:** Compare elapsed time to complete a representative stock count and reconciliation against each pilot business's current process.
- **Adoption:** Track businesses completing core inventory workflows weekly, and repeat usage by owners/managers and stock staff.

### 1.3. Key Performance Indicators (KPIs)
- Sampled SKU-location inventory accuracy.
- Stockout incidents per pilot business for items tracked in StockPilot.
- Low-stock alert review/action rate.
- Median time to complete a representative stock count and reconciliation.
- Weekly active businesses and repeat use of receiving, counting, adjustment, and lookup workflows.
- User-reported confidence in current inventory visibility.

## 2. User Personas & Journeys

### 2.1. User Personas
- **Persona 1: Owner / Inventory Manager:** Responsible for purchasing and operational visibility. Needs a quick setup, trustworthy stock information, low-stock cues, and straightforward reporting without specialist administration.
- **Persona 2: Stock Staff Member:** Receives deliveries, checks availability, counts items, and records changes. Needs fast, clear workflows on desktop or mobile, with access limited to the work they are authorized to perform.

**MVP assumptions to validate:** Initial customers hold physical stock and have a small team. Each sellable item is represented by a stock-keeping record (SKU); product variants, units of measure, and multi-location complexity need validation during discovery. The application is responsive, but offline operation is not in MVP scope.

### 2.2. User Flow Diagrams

**Set up and maintain stock**
```mermaid
flowchart TD
    A[Owner creates business workspace] --> B[Adds locations and staff access]
    B --> C[Creates items or imports a catalog]
    C --> D[Records opening quantities]
    D --> E[Staff receives, counts, or adjusts stock]
    E --> F[Stock levels and movement history update]
    F --> G[Owner reviews availability and low-stock items]
```

**Receive and replenish stock**
```mermaid
flowchart TD
    A[Staff selects location and item] --> B[Enters received quantity]
    B --> C[Reviews and confirms receipt]
    C --> D[On-hand quantity increases]
    D --> E[Movement is recorded with user and time]
    E --> F[Owner sees updated availability]
```

## 3. Requirements Summary (MVP)

### 3.1. Functional Requirements

- **EPIC 1: Foundational Setup & Access**
  - Establish the product's working environments, delivery and test foundations, data migration process, and initial user interface shell.
  - Support a business workspace with an owner and invited staff; enforce role-appropriate access and separation between businesses.
- **EPIC 2: Catalog & Locations**
  - Create, edit, view, deactivate, and search item records. At minimum, an item has a unique SKU within a business and a name; optional barcode and description are included if confirmed during discovery.
  - Create and manage stock locations.
  - Support initial catalog entry and a validated CSV import path to reduce setup effort.
- **EPIC 3: Stock Operations & History**
  - Record opening stock, receipts, count results, adjustments, and location transfers.
  - Preserve a traceable movement history with item, location, quantity change, event type/reason, actor, and timestamp.
  - Make current quantity visible to authorized users after each confirmed operation.
- **EPIC 4: Inventory Visibility & Replenishment Cues**
  - Search items and view current on-hand quantities by location.
  - Configure a low-stock threshold per item and location; identify items at or below threshold.
  - Provide a basic view/report of current stock and recent movements.

#### Epic Acceptance Criteria

**EPIC 1: Foundational Setup & Access**
- A business owner can create a workspace and invite staff members.
- A user can access only business data for which they have been authorized; access to another business's data is denied.
- Owner and staff permissions are defined and tested for the MVP's supported actions.
- The team can deploy and verify the application in agreed environments, apply versioned data changes, and run automated tests in its delivery workflow.
- The application has a usable responsive shell for the inventory workflows in this PRD.

**EPIC 2: Catalog & Locations**
- An authorized user can create an item with a unique SKU and name, edit it, deactivate it, and search for it.
- The system rejects duplicate SKUs within the same business and explains the validation error.
- An authorized user can create and rename locations; stock records can be associated with a location.
- A user can import a CSV catalog, preview validation results, and correct invalid rows before committing valid records. Import results identify created, rejected, and duplicate rows without silently losing data.
- Deactivated items remain available in historical movement records and cannot be selected for new stock operations.

**EPIC 3: Stock Operations & History**
- An authorized user can record an opening quantity, receipt, count, or adjustment for an item at a location, with a reason or operation type.
- A confirmed operation updates the displayed on-hand quantity and creates a history entry containing the actor, timestamp, item, location, quantity change, and operation type.
- A user can transfer stock between two locations; the source and destination quantities and related history entries remain consistent.
- A count operation records the counted quantity and the resulting difference from the previous on-hand quantity.
- The default MVP behavior prevents an operation from reducing stock below zero and explains why it cannot be completed. Confirm this policy with pilot businesses before implementation.
- Users without permission to perform an operation cannot complete it; rejected attempts do not change stock.

**EPIC 4: Inventory Visibility & Replenishment Cues**
- An authorized user can search for an item and see its on-hand quantity at each relevant location.
- An authorized user can set or change an item's low-stock threshold for a location.
- Items at or below their configured threshold are identifiable in a low-stock view; the view distinguishes locations.
- A basic stock report shows item, location, on-hand quantity, and threshold where configured.
- A user can inspect recent movements for an item/location and reconcile the displayed quantity with the recorded operations.

### 3.2. Non-Functional Requirements
- **Performance:** Catalog search and current-stock views should meet a response-time target agreed with the Architect for the pilot's expected data volume and concurrency; no load profile has been provided.
- **Security:** Require authenticated access; enforce business-level data isolation and role authorization; protect data in transit and at rest. The Architect should define the appropriate controls and verification approach.
- **Auditability:** Stock-changing operations must be traceable. Standard users must not be able to silently alter or remove historical movement records.
- **Accessibility:** Target WCAG 2.2 AA for user-facing workflows, subject to stakeholder confirmation and test planning.
- **Responsive use:** Core lookup, receiving, and count workflows must work on supported mobile and desktop viewport sizes.
- **Reliability and recovery:** Define service availability, backup frequency, recovery objectives, and operational ownership before pilot launch; these are not specified in the brief.
- **Data handling:** Define data retention, export, deletion, and privacy requirements before launch, including any jurisdiction-specific obligations after target markets are selected.

### 3.3. Explicitly Out of Scope
- Purchase order creation, supplier management, and automated purchasing.
- Sales-order reservations, point-of-sale synchronization, and ecommerce channel integrations.
- Forecasting, demand planning, and optimization recommendations.
- Offline stock operations and background synchronization.
- Advanced warehouse workflows, lot/serial tracking, expiry tracking, and manufacturing bill-of-materials management.
- Automated external notifications; MVP replenishment cues are available in the application.
- Custom reporting beyond the basic stock and movement views.

## 4. Risks & Mitigation Strategy

Likelihood and impact are preliminary assessments based on the concept alone and must be revisited after discovery.

| Risk Category | Risk Description | Likelihood (H/M/L) | Impact (H/M/L) | Mitigation Strategy |
|---|---|---:|---:|---|
| Product / Adoption | The selected SMB segment may not share the assumed inventory workflows or find a new system worth adopting. | H | H | Interview and observe users across candidate segments; choose a beachhead segment and validate workflows before locking scope. |
| Data Quality | Incorrect setup or missed stock movements may undermine trust in reported quantities. | H | H | Make stock changes explicit and traceable; test count and reconciliation workflows with pilot users; measure sampled accuracy. |
| Scope | Integrations, variants, and complex warehouse needs may expand the MVP beyond a small-business first release. | M | H | Keep the MVP limited to the requirements above; prioritize additions using validated customer evidence. |
| Security / Privacy | Business data could be exposed across accounts or retained without clear policy. | M | H | Require authorization and tenant-isolation review; define data lifecycle and privacy requirements with the Architect before pilot. |
| Operational | Undefined availability and recovery expectations could cause unacceptable data loss or downtime. | M | H | Set pilot service and recovery expectations, operational ownership, backup, and restore verification before launch. |
| Usability | Staff may find stock operations too slow or unclear, leading to incomplete records. | M | H | Test receiving, lookup, and count flows with representative staff on mobile and desktop; simplify based on observed completion and error rates. |

## 5. Technical Considerations & Inputs for the Architect

This section defines product constraints and questions, not a system design.
- **Known Technical Constraints:** None supplied. No cloud provider, programming language, deployment platform, or existing system is mandated.
- **High-Level Platform/User Requirements:** A responsive application for desktop and mobile browsers is expected. Confirm supported browsers and whether a native mobile application is needed; no native-app requirement is established.
- **Security & Compliance Requirements:** Business data must be isolated by account and access-controlled by role. Protect data in transit and at rest, and provide traceable stock changes. Specific compliance obligations and target jurisdictions are unknown and must be established.
- **Data and domain questions:** Confirm SKU uniqueness scope, product variants, units of measure, location hierarchy, whether negative stock is ever permitted, and how concurrent updates should be handled.
- **Integration dependencies:** No POS, ecommerce, accounting, or supplier platform is confirmed. Assess CSV import and export first; select future integrations based on pilot evidence.
- **Buy / low-code / build decision:** No decision has been made. Compare viable options against core workflow fit, setup time, total cost, integrations, data portability, security, and expected growth before committing.
- **Operational inputs needed:** Expected number of businesses, users, items, locations, and peak concurrent use; availability expectations; backup and recovery objectives; support and monitoring ownership.

## 6. Epic Overview

| Business Objective | Supporting Epic(s) |
| --- | --- |
| Establish a secure, testable foundation for a pilot product. | Epic 1: Foundational Setup & Access |
| Let a business create its inventory structure with low setup friction. | Epic 2: Catalog & Locations |
| Keep stock quantities current and explain how they changed. | Epic 3: Stock Operations & History |
| Help users find available stock and identify items needing attention. | Epic 4: Inventory Visibility & Replenishment Cues |

### Epic 1: Foundational Setup & Access
- **Goal:** Establish the foundations needed to operate a secure StockPilot pilot and support the initial inventory workflows.
- **High-Level Acceptance Criteria:** Environments and delivery/test workflows are usable; the application shell supports responsive workflows; business workspaces and roles enforce access boundaries; data changes are versioned and verifiable.
- **Dependencies:** Product and security decisions from the Architect; stakeholder confirmation of account and role model.

### Epic 2: Catalog & Locations
- **Goal:** Let a business represent the items and locations it needs to track without specialist setup.
- **High-Level Acceptance Criteria:** Authorized users can manage item and location records; duplicate SKU handling is clear; CSV import reports row-level validation outcomes; historical records remain understandable when an item is deactivated.
- **Dependencies:** Epic 1; discovery decisions for item attributes, variants, and location model.

### Epic 3: Stock Operations & History
- **Goal:** Let staff record stock changes and trust that quantities reflect those recorded operations.
- **High-Level Acceptance Criteria:** Opening stock, receiving, counting, adjustments, and transfers update location quantities; each change is attributable and reviewable; invalid or unauthorized operations do not change stock; concurrent and below-zero policies are defined.
- **Dependencies:** Epic 1 and Epic 2; confirmed stock and negative-quantity policies.

### Epic 4: Inventory Visibility & Replenishment Cues
- **Goal:** Give owners and staff a timely view of stock and a simple way to spot items at or below a replenishment threshold.
- **High-Level Acceptance Criteria:** Users can search stock by item and location, configure thresholds, identify low-stock records, and inspect basic stock and movement views.
- **Dependencies:** Epics 1-3; validated definition of on-hand quantity and threshold behavior.

## 7. Future Ideas & Potential Enhancements
- Barcode scanning, if research confirms it materially improves daily workflows.
- Purchase orders, supplier records, and receiving against expected deliveries.
- POS, ecommerce, accounting, and shipping integrations selected by the initial customer segment.
- Notifications for low-stock conditions, with user-configurable channels and frequency.
- Forecasting and demand planning after sufficient reliable historical data exists.
- Lot, serial, expiry, and advanced warehouse capabilities for validated segments.
- Offline counting and synchronization for locations with unreliable connectivity.
- Advanced analytics and custom reports.

## 8. Key Reference Documents
- Analyst Product Brief: [analyst-product-brief.md](analyst-product-brief.md)
- User research, market validation, and competitive analysis: not yet available.
- Architecture and design documents: to be created after requirements and constraints are reviewed.

## Checklist Results Report

**Status: Draft; suitable for stakeholder and discovery review, not yet implementation-baselined.**
- Goals and outcome measures trace to the analyst brief: Pass with caveat; numeric targets require baselines and approval.
- Personas and user journeys are identified: Pass with caveat; personas and workflows are hypotheses awaiting user research.
- MVP boundaries and future scope are explicit: Pass; integrations and advanced inventory scenarios are deferred.
- Epics include goals, dependencies, and testable acceptance criteria: Pass for high-level planning; detailed stories and technical estimates remain outstanding.
- Risks and architect inputs are documented: Pass with caveat; security, data, performance, deployment, and recovery specifics need stakeholder/architect decisions.
- Research validation and business constraints: Open; no external research, budget, schedule, target segment, or launch geography was provided.
- Accessibility and quality targets: Proposed, not approved; confirm WCAG target and measurable performance/reliability objectives.

## Design Architect Prompt

Design the StockPilot MVP experience for small-business owners, inventory managers, and stock staff. Use the requirements and assumptions in this PRD, particularly the catalog setup, stock lookup, receiving, counting, adjustment, transfer, movement history, and low-stock review journeys. Explore responsive desktop and mobile-browser workflows; prioritize fast, error-resistant daily operations, accessible interaction, clear quantity/location context, and transparent confirmation of stock changes. Do not assume offline support, barcode scanning, external integrations, or unvalidated warehouse complexity. Return user flows, key screens/states, interaction details, accessibility considerations, and unresolved product questions. Validate assumptions with representative users before treating the design as final.

## Initial Architect Prompt

Create an architecture proposal for the StockPilot MVP described in this PRD. Address business-level data isolation and roles, catalog and location data, consistent stock operations and movement history, CSV import validation, search and low-stock views, responsive web access, security, auditability, data lifecycle, testing, deployment, monitoring, backup, and recovery. Do not assume a cloud provider, implementation stack, or third-party integration. Identify options and trade-offs, clarify concurrency and negative-stock behavior, and recommend measurable performance, availability, and recovery targets based on an agreed pilot scale. Separate confirmed requirements from assumptions and open decisions.

## 9. Change Log

| Change | Date | Version | Description | Author |
| --- | --- | --- | --- | --- |
| Initial draft | 2026-10-29 | 0.1 | Created from the StockPilot analyst product brief; assumptions and research gaps are identified. | Pam / Product Manager |