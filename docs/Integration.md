# Integration.md — DocIntel™ Integration Framework

## 1. Integration philosophy
DocIntel™ is a reusable processing service, not a replacement for consuming applications. Each external system keeps its own UI/UX, user experience, business database and transaction rules.

## 2. Supported integration patterns
1. REST API: primary integration.
2. Webhooks: asynchronous status/result notifications.
3. SDKs: thin .NET, Python or Java wrappers around REST APIs.
4. Connectors: adapt authentication, payloads, metadata and result mapping for a particular system.
5. Watched-folder ingestion: optional controlled on-premises adapter.
6. Event broker: optional for high-volume or event-driven deployments.

## 3. Example: NexMed
- User uploads medical purchase invoice from NexMed's existing Angular UI.
- NexMed sends file and tenant/company/branch/supplier context to DocIntel™.
- DocIntel™ extracts invoice fields and returns evidence, validation issues and suggestions.
- NexMed UI displays results using its own purchase-invoice UX.
- NexMed remains authoritative for product/supplier masters, tax policy, purchase invoice and stock.
- NexMed validates and posts the purchase invoice only through its own workflow.

## 4. Example: Smart factory / MES
- Operator uploads production logbook, inspection sheet or quality report through MES UI.
- MES submits document with plant/area/line/equipment context.
- DocIntel™ extracts fields, tables, readings and observations using the selected document schema.
- MES receives structured data and evidence.
- MES validates tag mappings, process rules and record ownership before updating its records.

## 5. Example: Judiciary / legal system
- User uploads petition, affidavit, court order or judgment through legal application UI.
- DocIntel™ classifies document and extracts configured metadata, dates, parties and references.
- Legal application receives result and evidence.
- Legal application controls case association, legal review and official records.

## 6. Example: Water / utility system
- User uploads water-quality report, sample sheet or inspection document through utility UI.
- DocIntel™ extracts sample identifiers, parameters, readings, units and dates using the configured schema.
- Utility/LIMS system validates units, limits, sample identity and authoritative records.

## 7. Generic connector contract
A connector may implement:
- Authentication/token acquisition.
- Source metadata mapping.
- Upload/submission.
- Callback verification.
- Result mapping.
- External master-data lookup.
- Error translation and retry classification.

Keep connector logic isolated under `connectors/<system_name>`.

## 8. Ownership boundaries
DocIntel™ owns processing artifacts, extraction candidates, provenance and its workflow state. The consuming system owns business master data, official records, permissions for its business domain and final transactions.

## 9. Reliability
Use idempotency, outbox, signed webhooks, bounded retries, replay protection, correlation IDs and reconciliation after uncertain timeouts. Never blindly retry non-idempotent downstream operations.

## 10. First integration
Use NexMed as the first reference connector, but implement it as an adapter. The core platform must not depend on NexMed assemblies, database tables or domain types.
