# Feature Development — DocIntel™

## Standard workflow
1. Define the user/business problem and acceptance criteria.
2. Identify whether the feature belongs to core, industry pack, connector or optional Angular UI.
3. Inspect existing implementation and documents.
4. Ask Antigravity for a file-level plan.
5. Review architecture, API, schema, security and migration impact.
6. Implement interfaces/contracts first.
7. Implement service and provider adapter.
8. Add API/connector/UI only as required.
9. Add tests for success, failure, edge and authorization cases.
10. Run checks and review diff.
11. Update documentation.

## Core vs extension decision
Put a capability in **core** only if it is industry-neutral and reusable (upload, PDF/OCR, extraction orchestration, schema registry, optional RAG infrastructure, validation framework, workflow, audit, API).

Put domain terminology, field schemas, industry-specific prompts, validation rules and workflows in an **industry pack**.

Put system-specific authentication, payload translation and field mapping in a **connector**.

Put user-facing presentation in the consuming application's UI or optional DocIntel™ Angular UI; do not couple the core to one frontend.

## Suggested backlog
1. Foundation and configuration.
2. Authentication and tenant context.
3. Document intake and storage.
4. PDF engine.
5. OCR engine.
6. Table/layout extraction.
7. Per-page routing.
8. Common extraction result.
9. Document classification.
10. Schema registry.
11. LLM structured extraction.
12. Validation/rules engine.
13. Review workflow.
14. Webhooks/outbox.
15. Generic connector framework.
16. NexMed reference connector.
17. Optional RAG knowledge ingestion and retrieval.
18. Industry packs.
19. Optional DocIntel™ Angular portal.
20. Production readiness.

## Antigravity task prompt
```text
You are the senior engineer working in the DocIntel™ repository.

Read Agents.md and the relevant project documentation first.
Inspect existing code before proposing changes.

Task:
[One scoped feature or bug]

Context:
DocIntel™ (Intelligent Document Processing and Understanding Platform) is a generic, industry-independent, API-first document intelligence platform. Consuming systems may use their own UI. Keep industry-specific behavior in industry packs and system-specific behavior in connectors. RAG and the standalone Angular UI are optional.

Acceptance criteria:
[List measurable outcomes]

Constraints:
- Change only files required for this task.
- Preserve existing architecture and interfaces.
- Do not hard-code any industry or consuming system into core.
- Enforce tenant/workspace/source-application security.
- Do not let AI/RAG bypass validation or approval.
- Add tests and update affected documentation.
- Do not hard-code secrets.
- Do not claim tests passed unless executed.

Before coding, report existing code, files to change, plan, risks and tests.
After coding, report changed files, actual test results, documentation updates and limitations.
```
