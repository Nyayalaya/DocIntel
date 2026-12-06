"""Unit tests for deterministic validation engine, classifier DI, and SKIP LOCKED outbox."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, MagicMock

from docintel.application.services.extraction.validation_engine import validate_extraction_result
from docintel.config.settings import Settings
from docintel.domain.interfaces.document_classifier import IDocumentClassifier
from docintel.infrastructure.adapters.postgres_job_queue import PostgresBackgroundJobQueue
from docintel.infrastructure.di import get_document_classifier


def test_validation_engine_evaluates_schema_and_cross_field_rules() -> None:
    schema_def = {
        "fields": [
            {"path": "document_metadata.invoice_no", "required": True, "regex": r"^INV-\d+$"},
            {"path": "financials.grand_total", "required": True, "min_value": 0},
        ]
    }

    status_invalid, issues_invalid = validate_extraction_result({}, schema_def)
    assert status_invalid == "invalid"
    assert len(issues_invalid) == 2
    assert {i["code"] for i in issues_invalid} == {"REQUIRED_FIELD_MISSING"}

    status_warn, issues_warn = validate_extraction_result(
        {
            "document_metadata": {"invoice_no": "BAD-FORMAT"},
            "financials": {"grand_total": 100.0},
            "line_items": [{"amount": 80.0}, {"amount": 50.0}],
        },
        schema_def,
    )
    assert status_warn == "warning"
    assert {i["code"] for i in issues_warn} == {
        "REGEX_MISMATCH",
        "LINE_ITEM_SUM_EXCEEDS_TOTAL",
    }

    status_ok, issues_ok = validate_extraction_result(
        {
            "document_metadata": {"invoice_no": "INV-2026"},
            "financials": {"grand_total": 130.0},
            "line_items": [{"amount": 80.0}, {"amount": 50.0}],
        },
        schema_def,
    )
    assert status_ok == "valid"
    assert issues_ok == []


def test_document_classifier_di_resolves_port() -> None:
    classifier = get_document_classifier(Settings(app_env="test"))
    assert isinstance(classifier, IDocumentClassifier)


async def test_postgres_job_queue_uses_skip_locked_and_dead_letter() -> None:
    mock_session = MagicMock()
    mock_result = MagicMock()
    mock_result.mappings.return_value.all.return_value = []
    mock_session.execute = AsyncMock(return_value=mock_result)
    mock_session.commit = AsyncMock()
    mock_session.__aenter__ = AsyncMock(return_value=mock_session)
    mock_session.__aexit__ = AsyncMock(return_value=False)

    factory = MagicMock(return_value=mock_session)
    queue = PostgresBackgroundJobQueue(factory)

    claimed = await queue.claim_next_batch(worker_id="worker-1", batch_size=3)
    assert claimed == []
    sql_text = str(mock_session.execute.call_args[0][0])
    assert "FOR UPDATE SKIP LOCKED" in sql_text

    await queue.mark_failed(str(uuid.uuid4()), "boom", attempts=5, max_attempts=5)
    fail_params = mock_session.execute.call_args[0][1]
    assert fail_params["status"] == "dead_letter"
