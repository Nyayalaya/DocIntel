"""Idempotent seeder for hierarchical Platform Features and Subscription Plans."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.infrastructure.database.models.platform import (
    Feature,
    PlanFeature,
    SubscriptionPlan,
)

# (code, name, category, parent_code, icon, route, default_enabled)
DEFAULT_HIERARCHICAL_FEATURES: list[tuple[str, str, str, str | None, str, str | None, bool]] = [
    ("document_processing", "Document Processing", "Document Processing", None, "description", "/documents", True),
    ("ocr_multilingual", "OCR Engine", "Document Processing", "document_processing", "document_scanner", "/documents", True),
    ("classification", "Document Classification", "Document Processing", "document_processing", "category", "/documents", True),
    ("llm_extraction", "Structured Extraction", "Document Processing", "document_processing", "schema", "/extraction-schemas", True),
    ("hitl_review_queue", "Review Queue", "Document Processing", "document_processing", "rate_review", "/document-review", True),
    ("search", "Search", "Search", None, "search", "/knowledge-base", False),
    ("knowledge_base", "Semantic Search (BGE-M3)", "Search", "search", "manage_search", "/knowledge-base", False),
    ("hybrid_search", "Hybrid Search (Vector + FTS)", "Search", "search", "saved_search", "/knowledge-base", False),
    ("ai_chat", "AI Chat & Copilot", "AI", None, "auto_awesome", "/knowledge-base", False),
    ("ai_copilot_chat", "Single & Multi-Doc Chat", "AI", "ai_chat", "chat", "/knowledge-base", False),
    ("kb_auto_index", "Auto-Index on Ingest", "AI", "ai_chat", "bolt", None, False),
    ("integration", "Integrations", "Integration", None, "hub", "/integrations", True),
    ("api_ingest", "REST API Access", "Integration", "integration", "api", "/integrations", True),
    ("watched_folders", "Watched Scanner Folders", "Integration", "integration", "folder_open", "/watched-folders", False),
    ("byos_storage", "BYOS Storage Connectors", "Integration", "integration", "cloud_upload", "/storage-settings", True),
    ("administration", "Tenant Administration", "Administration", None, "admin_panel_settings", None, True),
    ("team_management", "Team & Role Management", "Administration", "administration", "group", "/users", True),
    ("audit_logs", "Audit Logs", "Administration", "administration", "history", "/audit-logs", True),
]

DEFAULT_PLANS: list[dict] = [
    {
        "code": "starter",
        "name": "Starter",
        "description": "Core OCR, classification, and REST API ingestion for small teams.",
        "tier_order": 1,
        "limits_json": {"max_users": 5, "max_storage_mb": 2048, "max_api_rpm": 60, "max_ocr_pages": 5000},
        "features": ["document_processing", "ocr_multilingual", "classification", "llm_extraction", "integration", "api_ingest", "byos_storage", "administration", "team_management", "audit_logs"],
    },
    {
        "code": "professional",
        "name": "Professional",
        "description": "Adds HITL Review Queue, Watched Folders, and BGE-M3 Hybrid Search.",
        "tier_order": 2,
        "limits_json": {"max_users": 25, "max_storage_mb": 20480, "max_api_rpm": 300, "max_ocr_pages": 50000},
        "features": ["document_processing", "ocr_multilingual", "classification", "llm_extraction", "hitl_review_queue", "search", "knowledge_base", "hybrid_search", "integration", "api_ingest", "watched_folders", "byos_storage", "administration", "team_management", "audit_logs"],
    },
    {
        "code": "enterprise",
        "name": "Enterprise",
        "description": "Full platform suite including AI Chat Copilot, Auto-Indexing, and high-throughput quotas.",
        "tier_order": 3,
        "limits_json": {"max_users": None, "max_storage_mb": 512000, "max_api_rpm": 2000, "max_ocr_pages": 1000000},
        "features": [f[0] for f in DEFAULT_HIERARCHICAL_FEATURES],
    },
    {
        "code": "custom",
        "name": "Custom",
        "description": "Bespoke contract plan with per-tenant feature and quota overrides.",
        "tier_order": 4,
        "limits_json": {"max_users": 50, "max_storage_mb": 102400, "max_api_rpm": 1000, "max_ocr_pages": 250000},
        "features": [f[0] for f in DEFAULT_HIERARCHICAL_FEATURES],
    },
]


async def seed_platform_catalog(db: AsyncSession) -> None:
    """Idempotently seed hierarchical features and default subscription plans."""
    existing_features = {
        f.code: f for f in (await db.execute(select(Feature))).scalars().all()
    }
    for idx, (code, name, category, parent_code, icon, route, default_enabled) in enumerate(
        DEFAULT_HIERARCHICAL_FEATURES
    ):
        parent_id = existing_features[parent_code].id if parent_code and parent_code in existing_features else None
        if code not in existing_features:
            feat = Feature(
                code=code,
                name=name,
                category=category,
                parent_id=parent_id,
                icon=icon,
                route=route,
                status="active",
                is_visible=True,
                default_enabled=default_enabled,
                sort_order=idx,
            )
            db.add(feat)
            await db.flush()
            existing_features[code] = feat

    existing_plans = {
        p.code: p for p in (await db.execute(select(SubscriptionPlan))).scalars().all()
    }
    for plan_def in DEFAULT_PLANS:
        plan = existing_plans.get(plan_def["code"])
        if plan is None:
            plan = SubscriptionPlan(
                code=plan_def["code"],
                name=plan_def["name"],
                description=plan_def["description"],
                tier_order=plan_def["tier_order"],
                status="active",
                limits_json=plan_def["limits_json"],
                security_policy_json={},
            )
            db.add(plan)
            await db.flush()
            for f_code in plan_def["features"]:
                feat = existing_features.get(f_code)
                if feat is not None:
                    db.add(PlanFeature(plan_id=plan.id, feature_id=feat.id, is_enabled=True))
    await db.commit()
