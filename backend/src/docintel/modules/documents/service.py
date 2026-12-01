"""Document processing orchestration for preview-extract and confirmed persistence."""

import hashlib
import json
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pymupdf
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from docintel.core.config import Settings
from docintel.core.exceptions import NotFoundError, ValidationDomainError
from docintel.core.security.context import TenantContext
from docintel.infrastructure.database.models.documents import (
    Document,
    DocumentPage,
    ProcessingJob,
    ProcessingStageRun,
)
from docintel.infrastructure.providers import (
    EasyOcrProcessor,
    LocalDocumentStorage,
    OpenCvLayoutProcessor,
    PdfPlumberTableExtractor,
    PyMuPdfProcessor,
    RapidOcrProcessor,
)
from docintel.infrastructure.providers.easy_ocr_processor import strip_scanner_watermarks
from docintel.modules.identity.service import record_audit_event

ALLOWED_CONTENT_TYPES = frozenset({"application/pdf", "image/png", "image/jpeg"})


def validate_upload_file(
    *,
    filename: str,
    content_type: str,
    data: bytes,
    max_upload_mb: int,
) -> str:
    """Validate file size, extension, content type, and magic bytes."""
    if not data:
        raise ValidationDomainError(code="FILE_INVALID", message="Uploaded file is empty.")

    max_bytes = max_upload_mb * 1024 * 1024
    if len(data) > max_bytes:
        raise ValidationDomainError(
            code="FILE_TOO_LARGE",
            message=f"File exceeds maximum allowed size of {max_upload_mb} MB.",
        )

    ext = Path(filename).suffix.lower()
    if content_type not in ALLOWED_CONTENT_TYPES:
        if ext == ".pdf":
            content_type = "application/pdf"
        elif ext == ".png":
            content_type = "image/png"
        elif ext in (".jpg", ".jpeg"):
            content_type = "image/jpeg"
        else:
            raise ValidationDomainError(
                code="FILE_TYPE_UNSUPPORTED",
                message="Only PDF, PNG, and JPEG files are supported.",
            )

    if content_type == "application/pdf" and not data.startswith(b"%PDF-"):
        raise ValidationDomainError(code="FILE_INVALID", message="Invalid PDF file signature.")
    if content_type == "image/png" and not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValidationDomainError(code="FILE_INVALID", message="Invalid PNG file signature.")
    if content_type == "image/jpeg" and not data.startswith(b"\xff\xd8\xff"):
        raise ValidationDomainError(code="FILE_INVALID", message="Invalid JPEG file signature.")

    return content_type


async def preview_extract_document(
    *,
    filename: str,
    content_type: str,
    data: bytes,
    settings: Settings,
    language_hint: str | None = None,
) -> dict[str, Any]:
    """Run PDF/table/OCR/layout providers without persisting database records."""
    resolved_type = validate_upload_file(
        filename=filename,
        content_type=content_type,
        data=data,
        max_upload_mb=settings.max_upload_mb,
    )
    sha256 = hashlib.sha256(data).hexdigest()

    pdf_processor = PyMuPdfProcessor()
    table_extractor = PdfPlumberTableExtractor()
    ocr_processor = (
        RapidOcrProcessor()
        if settings.ocr_provider.lower() == "rapidocr"
        else EasyOcrProcessor(
            default_languages=[
                lang.strip() for lang in settings.ocr_languages.split(",") if lang.strip()
            ]
        )
    )
    layout_processor = OpenCvLayoutProcessor()
    effective_lang = language_hint or settings.ocr_languages

    pages_out: list[dict[str, Any]] = []

    if resolved_type == "application/pdf":
        raw_pages = await pdf_processor.extract_pages(data)
        doc = pymupdf.open(stream=data, filetype="pdf")
        try:
            for page_info in raw_pages:
                pno = int(page_info["page_number"])
                tables = await table_extractor.extract_tables(data, pno)
                text = strip_scanner_watermarks(str(page_info.get("text") or ""))
                engine = "pymupdf"
                layout: dict[str, Any] | None = None

                if page_info.get("needs_ocr"):
                    pix = doc[pno - 1].get_pixmap(dpi=300)
                    png_bytes = pix.tobytes("png")
                    ocr_res = await ocr_processor.recognize_page(
                        png_bytes, language_hint=effective_lang
                    )
                    layout = await layout_processor.analyze_layout(png_bytes)
                    ocr_text = strip_scanner_watermarks(str(ocr_res.get("text") or ""))
                    if ocr_text:
                        text = (
                            f"{text}\n\n[OCR]\n{ocr_text}".strip()
                            if text and len(text) >= 20 and ocr_text not in text
                            else ocr_text
                        )
                        engine = str(ocr_res.get("engine") or "easyocr")

                pages_out.append(
                    {
                        "page_number": pno,
                        "detected_content_type": "scanned" if page_info.get("needs_ocr") else "digital",
                        "selected_engine": engine,
                        "text": text,
                        "tables": tables,
                        "layout": layout,
                        "width": page_info.get("width"),
                        "height": page_info.get("height"),
                    }
                )
        finally:
            doc.close()
    else:
        ocr_res = await ocr_processor.recognize_page(data, language_hint=effective_lang)
        layout = await layout_processor.analyze_layout(data)
        pages_out.append(
            {
                "page_number": 1,
                "detected_content_type": "image",
                "selected_engine": str(ocr_res.get("engine") or "easyocr"),
                "text": strip_scanner_watermarks(str(ocr_res.get("text") or "")),
                "tables": ocr_res.get("tables") or [],
                "layout": layout,
                "width": layout.get("width"),
                "height": layout.get("height"),
            }
        )

    combined_text = "\n\n".join(
        f"--- Page {p['page_number']} ---\n{p['text']}" for p in pages_out if p.get("text")
    )

    return {
        "original_file_name": filename,
        "content_type": resolved_type,
        "file_size": len(data),
        "sha256": sha256,
        "page_count": len(pages_out),
        "pages": pages_out,
        "combined_text": combined_text,
    }


async def confirm_document_upload(
    db: AsyncSession,
    *,
    context: TenantContext,
    settings: Settings,
    filename: str,
    content_type: str,
    data: bytes,
    extracted_pages_json: str | None,
    document_type_hint: str | None,
    external_document_id: str | None,
    correlation_id: str,
) -> Document:
    """Persist validated document file, Document, DocumentPages, ProcessingJob, and AuditEvent."""
    resolved_type = validate_upload_file(
        filename=filename,
        content_type=content_type,
        data=data,
        max_upload_mb=settings.max_upload_mb,
    )
    sha256 = hashlib.sha256(data).hexdigest()

    pages_data: list[dict[str, Any]]
    if extracted_pages_json:
        try:
            parsed = json.loads(extracted_pages_json)
            if not isinstance(parsed, list):
                raise TypeError("extracted_pages_json must be a JSON array.")
            pages_data = parsed
        except (ValueError, TypeError) as exc:
            raise ValidationDomainError(
                code="VALIDATION_FAILED",
                message="Invalid extracted_pages_json payload.",
            ) from exc
    else:
        preview = await preview_extract_document(
            filename=filename, content_type=resolved_type, data=data, settings=settings
        )
        pages_data = preview["pages"]

    tenant_uuid = uuid.UUID(context.tenant_id)
    workspace_uuid = uuid.UUID(context.workspace_id) if context.workspace_id else None
    source_app_uuid = (
        uuid.UUID(context.source_application_id) if context.source_application_id else None
    )

    ext = Path(filename).suffix.lower() or ".bin"
    storage_key = f"{tenant_uuid}/{uuid.uuid4()}{ext}"
    storage = LocalDocumentStorage(settings.document_storage_path)
    await storage.put_object(storage_key, data, resolved_type)

    now = datetime.now(UTC)
    doc_row = Document(
        tenant_id=tenant_uuid,
        workspace_id=workspace_uuid,
        source_application_id=source_app_uuid,
        external_document_id=external_document_id,
        original_file_name=Path(filename).name[:512],
        storage_key=storage_key,
        content_type=resolved_type,
        file_size=len(data),
        sha256=sha256,
        document_type_hint=document_type_hint,
        status="processed",
        submitted_by=context.subject,
        correlation_id=correlation_id,
        created_by=context.actor_uuid,
        updated_by=context.actor_uuid,
    )
    db.add(doc_row)
    await db.flush()

    for p in pages_data:
        db.add(
            DocumentPage(
                tenant_id=tenant_uuid,
                document_id=doc_row.id,
                page_number=int(p.get("page_number", 1)),
                detected_content_type=str(p.get("detected_content_type", "digital"))[:64],
                selected_engine=str(p.get("selected_engine", "pymupdf"))[:64],
                extraction_result={
                    "text": p.get("text", ""),
                    "tables": p.get("tables", []),
                    "layout": p.get("layout"),
                },
                processing_status="processed",
            )
        )

    job = ProcessingJob(
        tenant_id=tenant_uuid,
        document_id=doc_row.id,
        status="completed",
        current_stage="confirmed",
        attempt_count=1,
        started_at_utc=now,
        completed_at_utc=now,
    )
    db.add(job)
    await db.flush()

    db.add(
        ProcessingStageRun(
            tenant_id=tenant_uuid,
            job_id=job.id,
            stage_name="preview_extract_and_confirm",
            provider_name="pymupdf+pdfplumber+opencv+rapidocr",
            status="completed",
            duration_ms=0,
            started_at_utc=now,
            completed_at_utc=now,
        )
    )

    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="document",
        resource_id=str(doc_row.id),
        action="confirmed_upload",
        correlation_id=correlation_id,
        details={"file_name": doc_row.original_file_name, "page_count": len(pages_data)},
    )
    await db.commit()
    await db.refresh(doc_row)
    return doc_row


async def process_and_ingest_document(
    db: AsyncSession,
    *,
    context: TenantContext,
    settings: Settings,
    filename: str,
    content_type: str,
    data: bytes,
    language_hint: str | None = None,
    document_type_hint: str | None = None,
    external_document_id: str | None = None,
    schema_id: uuid.UUID | None = None,
    correlation_id: str,
) -> dict[str, Any]:
    """Store an uploaded document, run a tracked ProcessingJob, and return processed/failed + extracted data."""
    resolved_type = validate_upload_file(
        filename=filename,
        content_type=content_type,
        data=data,
        max_upload_mb=settings.max_upload_mb,
    )
    sha256 = hashlib.sha256(data).hexdigest()
    tenant_uuid = uuid.UUID(context.tenant_id)
    workspace_uuid = uuid.UUID(context.workspace_id) if context.workspace_id else None
    source_app_uuid = (
        uuid.UUID(context.source_application_id) if context.source_application_id else None
    )

    ext = Path(filename).suffix.lower() or ".bin"
    storage_key = f"{tenant_uuid}/{uuid.uuid4()}{ext}"
    storage = LocalDocumentStorage(settings.document_storage_path)
    await storage.put_object(storage_key, data, resolved_type)

    started_at = datetime.now(UTC)
    doc_row = Document(
        tenant_id=tenant_uuid,
        workspace_id=workspace_uuid,
        source_application_id=source_app_uuid,
        external_document_id=external_document_id,
        original_file_name=Path(filename).name[:512],
        storage_key=storage_key,
        content_type=resolved_type,
        file_size=len(data),
        sha256=sha256,
        document_type_hint=document_type_hint,
        status="processing",
        submitted_by=context.subject,
        correlation_id=correlation_id,
        created_by=context.actor_uuid,
        updated_by=context.actor_uuid,
    )
    db.add(doc_row)
    await db.flush()

    job = ProcessingJob(
        tenant_id=tenant_uuid,
        document_id=doc_row.id,
        status="running",
        current_stage="extracting",
        attempt_count=1,
        started_at_utc=started_at,
    )
    db.add(job)
    await db.flush()

    pages_data: list[dict[str, Any]] = []
    combined_text = ""
    mapped_data: dict[str, Any] | None = None
    error_code: str | None = None
    error_message: str | None = None

    try:
        preview = await preview_extract_document(
            filename=filename,
            content_type=resolved_type,
            data=data,
            settings=settings,
            language_hint=language_hint,
        )
        pages_data = preview["pages"]
        combined_text = preview["combined_text"]

        for p in pages_data:
            db.add(
                DocumentPage(
                    tenant_id=tenant_uuid,
                    document_id=doc_row.id,
                    page_number=int(p.get("page_number", 1)),
                    detected_content_type=str(p.get("detected_content_type", "digital"))[:64],
                    selected_engine=str(p.get("selected_engine", "pymupdf"))[:64],
                    extraction_result={
                        "text": p.get("text", ""),
                        "tables": p.get("tables", []),
                        "layout": p.get("layout"),
                    },
                    processing_status="processed",
                )
            )
        await db.flush()

        if schema_id is not None:
            from docintel.modules.extraction.service import map_and_save_document

            ext_row = await map_and_save_document(
                db,
                context=context,
                document_id=doc_row.id,
                schema_id=schema_id,
                save=True,
                correlation_id=correlation_id,
            )
            mapped_data = ext_row["result_json"]

        finished_at = datetime.now(UTC)
        duration_ms = max(0, int((finished_at - started_at).total_seconds() * 1000))
        doc_row.status = "processed"
        job.status = "completed"
        job.current_stage = "completed"
        job.completed_at_utc = finished_at
        db.add(
            ProcessingStageRun(
                tenant_id=tenant_uuid,
                job_id=job.id,
                stage_name="portal_upload_and_process",
                provider_name=settings.ocr_provider,
                status="completed",
                duration_ms=duration_ms,
                started_at_utc=started_at,
                completed_at_utc=finished_at,
            )
        )
    except Exception as exc:
        finished_at = datetime.now(UTC)
        duration_ms = max(0, int((finished_at - started_at).total_seconds() * 1000))
        error_code = getattr(exc, "code", "PROCESSING_FAILED")
        error_message = str(getattr(exc, "message", None) or str(exc) or "Processing failed.")[:500]
        doc_row.status = "failed"
        job.status = "failed"
        job.current_stage = "failed"
        job.completed_at_utc = finished_at
        job.last_error_code = str(error_code)[:64]
        job.sanitized_error_message = error_message
        db.add(
            ProcessingStageRun(
                tenant_id=tenant_uuid,
                job_id=job.id,
                stage_name="portal_upload_and_process",
                provider_name=settings.ocr_provider,
                status="failed",
                duration_ms=duration_ms,
                started_at_utc=started_at,
                completed_at_utc=finished_at,
            )
        )

    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="document",
        resource_id=str(doc_row.id),
        action=f"portal_process_{doc_row.status}",
        correlation_id=correlation_id,
        details={"file_name": doc_row.original_file_name, "job_id": str(job.id)},
    )
    await db.commit()

    return {
        "document_id": doc_row.id,
        "job_id": job.id,
        "external_document_id": doc_row.external_document_id,
        "status": doc_row.status,
        "job_status": job.status,
        "duration_ms": duration_ms,
        "page_count": len(pages_data),
        "combined_text": combined_text,
        "pages": pages_data,
        "mapped_data": mapped_data,
        "error_code": error_code,
        "error_message": error_message,
    }


async def delete_document(
    db: AsyncSession,
    *,
    context: TenantContext,
    settings: Settings,
    document_id: uuid.UUID,
    correlation_id: str = "-",
) -> None:
    """Delete a tenant-scoped document, its cascaded DB records, and stored file."""
    tenant_uuid = uuid.UUID(context.tenant_id)
    doc = (
        await db.execute(
            select(Document).where(Document.id == document_id, Document.tenant_id == tenant_uuid)
        )
    ).scalar_one_or_none()
    if doc is None:
        raise NotFoundError(code="DOCUMENT_NOT_FOUND", message="Document not found.")

    storage_key = doc.storage_key
    file_name = doc.original_file_name
    await db.delete(doc)
    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="document",
        resource_id=str(document_id),
        action="deleted",
        correlation_id=correlation_id,
        details={"file_name": file_name},
    )
    await db.commit()

    storage = LocalDocumentStorage(settings.document_storage_path)
    await storage.delete_object(storage_key)


async def re_extract_document(
    db: AsyncSession,
    *,
    context: TenantContext,
    settings: Settings,
    document_id: uuid.UUID,
    language_hint: str | None = None,
    document_type_hint: str | None = None,
    original_file_name: str | None = None,
    correlation_id: str = "-",
) -> tuple[Document, list[DocumentPage]]:
    """Re-run OCR/extraction on a stored document with updated language or metadata."""
    tenant_uuid = uuid.UUID(context.tenant_id)
    doc = (
        await db.execute(
            select(Document).where(Document.id == document_id, Document.tenant_id == tenant_uuid)
        )
    ).scalar_one_or_none()
    if doc is None:
        raise NotFoundError(code="DOCUMENT_NOT_FOUND", message="Document not found.")

    storage = LocalDocumentStorage(settings.document_storage_path)
    raw_bytes = await storage.get_object(doc.storage_key)

    extracted = await preview_extract_document(
        filename=original_file_name or doc.original_file_name,
        content_type=doc.content_type,
        data=raw_bytes,
        settings=settings,
        language_hint=language_hint,
    )

    if original_file_name and original_file_name.strip():
        doc.original_file_name = original_file_name.strip()
    if document_type_hint is not None:
        doc.document_type_hint = document_type_hint.strip() or None
    doc.updated_by = context.actor_uuid

    await db.execute(
        delete(DocumentPage).where(
            DocumentPage.document_id == doc.id,
            DocumentPage.tenant_id == tenant_uuid,
        )
    )
    await db.flush()

    new_pages: list[DocumentPage] = []
    for p in extracted.get("pages") or []:
        page_row = DocumentPage(
            tenant_id=tenant_uuid,
            document_id=doc.id,
            page_number=int(p.get("page_number", 1)),
            detected_content_type=str(p.get("detected_content_type", "digital"))[:64],
            selected_engine=str(p.get("selected_engine", "pymupdf"))[:64],
            extraction_result={
                "text": p.get("text", ""),
                "tables": p.get("tables", []),
                "layout": p.get("layout"),
            },
            processing_status="processed",
        )
        db.add(page_row)
        new_pages.append(page_row)

    await record_audit_event(
        db,
        tenant_id=tenant_uuid,
        actor=context.subject,
        resource_type="document",
        resource_id=str(doc.id),
        action="re_extracted",
        correlation_id=correlation_id,
        details={"language_hint": language_hint, "page_count": len(new_pages)},
    )
    await db.commit()
    await db.refresh(doc)
    return doc, new_pages
