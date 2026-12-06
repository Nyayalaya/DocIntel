"""Unit tests for hierarchical Parent->Child feature entitlement & subscription plans."""

from __future__ import annotations

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from docintel.application.services.platform.entitlement_service import evaluate_feature_hierarchy
from docintel.infrastructure.database.models.platform import Feature


async def test_hierarchical_feature_denies_child_when_parent_disabled() -> None:
    parent_id = uuid.uuid4()
    child_id = uuid.uuid4()
    tenant_id = uuid.uuid4()

    parent = Feature(
        id=parent_id,
        code="ai_chat",
        name="AI Chat",
        category="AI",
        status="disabled",
        default_enabled=True,
    )
    child = Feature(
        id=child_id,
        code="ai_copilot_chat",
        name="Single & Multi-Doc Chat",
        category="AI",
        parent_id=parent_id,
        status="active",
        default_enabled=True,
    )
    tenant = SimpleNamespace(
        id=tenant_id,
        is_active=True,
        settings_json={"features": {"ai_copilot_chat": True}},
    )

    r_features = MagicMock()
    r_features.scalars.return_value.all.return_value = [parent, child]
    r_tenant = MagicMock()
    r_tenant.scalar_one_or_none.return_value = tenant

    db = MagicMock()
    db.execute = AsyncMock(side_effect=[r_features, r_tenant])

    allowed = await evaluate_feature_hierarchy(
        db, tenant_id=tenant_id, feature_code="ai_copilot_chat"
    )
    assert allowed is False


async def test_hierarchical_feature_allows_when_parent_and_child_active_and_entitled() -> None:
    parent_id = uuid.uuid4()
    child_id = uuid.uuid4()
    tenant_id = uuid.uuid4()
    plan_id = uuid.uuid4()

    parent = Feature(
        id=parent_id,
        code="ai_chat",
        name="AI Chat",
        category="AI",
        status="active",
        default_enabled=False,
    )
    child = Feature(
        id=child_id,
        code="ai_copilot_chat",
        name="Single & Multi-Doc Chat",
        category="AI",
        parent_id=parent_id,
        status="active",
        default_enabled=False,
    )
    tenant = SimpleNamespace(id=tenant_id, is_active=True, settings_json={})
    sub = SimpleNamespace(tenant_id=tenant_id, plan_id=plan_id, status="active")

    r_features = MagicMock()
    r_features.scalars.return_value.all.return_value = [parent, child]
    r_tenant = MagicMock()
    r_tenant.scalar_one_or_none.return_value = tenant
    r_sub = MagicMock()
    r_sub.scalar_one_or_none.return_value = sub
    r_pf = MagicMock()
    r_pf.scalars.return_value.all.return_value = ["ai_chat", "ai_copilot_chat"]

    db = MagicMock()
    db.execute = AsyncMock(side_effect=[r_features, r_tenant, r_sub, r_pf])

    allowed = await evaluate_feature_hierarchy(
        db, tenant_id=tenant_id, feature_code="ai_copilot_chat"
    )
    assert allowed is True
