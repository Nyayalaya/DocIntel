"""Unit tests for per-tenant BYOS storage, OCP registries, BGE-M3 chunking, and RAG."""

from __future__ import annotations

import uuid
from typing import Any
from unittest.mock import patch

import pytest

from docintel.application.services.rag.chunker import StructureAwareChunker
from docintel.application.services.rag.rag_service import ask_documents, semantic_search
from docintel.config.settings import Settings
from docintel.domain.exceptions import ValidationDomainError
from docintel.domain.interfaces.document_storage import IDocumentStorage
from docintel.domain.interfaces.embedding_provider import IEmbeddingProvider
from docintel.domain.interfaces.llm_provider import ILlmProvider
from docintel.domain.value_objects.tenant_context import TenantContext
from docintel.infrastructure.adapters.in_memory_vector_store import InMemoryVectorStore
from docintel.infrastructure.di import (
    EmbeddingProviderRegistry,
    LlmProviderRegistry,
    VectorStoreRegistry,
)
from docintel.infrastructure.llm.azure_openai_adapter import AzureOpenAiLlmProvider
from docintel.infrastructure.storage.azure_blob_storage import AzureBlobDocumentStorage
from docintel.infrastructure.storage.crypto import decrypt_credentials, encrypt_credentials
from docintel.infrastructure.storage.google_drive_storage import GoogleDriveDocumentStorage
from docintel.infrastructure.storage.registry import StorageProviderRegistry
from docintel.infrastructure.storage.s3_document_storage import S3CompatibleDocumentStorage


def test_storage_credentials_aes_gcm_roundtrip() -> None:
    master = "super-secret-storage-master-key-32b"
    payload = {"access_key_id": "AKIA_TEST", "secret_access_key": "secret-123"}
    encrypted = encrypt_credentials(payload, master)
    assert encrypted.startswith("v1:")
    assert "AKIA_TEST" not in encrypted
    assert decrypt_credentials(encrypted, master) == payload

    with pytest.raises(ValidationDomainError):
        decrypt_credentials(encrypted, "wrong-master-key-16b")


def test_storage_provider_registry_builds_all_providers_and_supports_ocp() -> None:
    settings = Settings(app_env="test")

    s3 = StorageProviderRegistry.build(
        "s3",
        {"bucket": "b", "region": "us-east-1"},
        {"access_key_id": "k", "secret_access_key": "s"},
        settings,
    )
    assert isinstance(s3, S3CompatibleDocumentStorage)

    azure = StorageProviderRegistry.build(
        "azure_blob",
        {"account_name": "acct", "container_name": "docs"},
        {"account_key": "a2V5"},
        settings,
    )
    assert isinstance(azure, AzureBlobDocumentStorage)

    gdrive = StorageProviderRegistry.build(
        "google_drive",
        {"folder_id": "folder-1"},
        {"client_id": "cid", "client_secret": "csec", "refresh_token": "rtok"},
        settings,
    )
    assert isinstance(gdrive, GoogleDriveDocumentStorage)

    class CustomGcsStorage(IDocumentStorage):
        async def put_object(self, storage_key: str, data: bytes, content_type: str) -> str:
            return storage_key

        async def get_object(self, storage_key: str) -> bytes:
            return b""

        async def delete_object(self, storage_key: str) -> None:
            return None

    StorageProviderRegistry.register("custom_gcs", lambda *_args: CustomGcsStorage())
    assert isinstance(
        StorageProviderRegistry.build("custom_gcs", {}, {}, settings), CustomGcsStorage
    )


def test_ai_registries_support_multi_llm_bge_m3_and_portable_vectors() -> None:
    settings = Settings(
        app_env="test",
        openai_api_key="sk-test",
        azure_openai_endpoint="https://example.openai.azure.com",
        azure_openai_api_key="az-key",
        azure_openai_deployment="gpt-4o",
        embedding_provider="bge_m3",
        vector_store_provider="qdrant",
    )

    llm_az, model_az = LlmProviderRegistry.resolve("azure_openai", settings)
    assert isinstance(llm_az, AzureOpenAiLlmProvider)
    assert model_az == "azure/gpt-4o"

    llm_oai, model_oai = LlmProviderRegistry.resolve("openai", settings)
    assert llm_oai is not None
    assert model_oai == "gpt-4o-mini"

    embedder = EmbeddingProviderRegistry.resolve(settings.embedding_provider, settings)
    assert embedder is not None
    assert embedder.model_name == "BAAI/bge-m3"
    assert embedder.dimensions == 1024

    vstore = VectorStoreRegistry.resolve(settings.vector_store_provider, settings)
    assert vstore is not None


def test_structure_aware_chunker_preserves_tables_and_provenance() -> None:
    chunker = StructureAwareChunker(target_tokens=10, overlap_tokens=2)
    pages = [
        {
            "page_number": 1,
            "text": " ".join(f"word{i}" for i in range(18)),
            "layout": {"sections": ["1. Financial Summary"]},
            "tables": [{"markdown": "| Item | Total |\n| --- | --- |\n| Widget | 100 |"}],
        }
    ]
    chunks = chunker.chunk_pages(pages, metadata={"file_name": "invoice.pdf"})
    text_chunks = [c for c in chunks if c["chunk_type"] == "text"]
    table_chunks = [c for c in chunks if c["chunk_type"] == "table"]

    assert len(text_chunks) >= 2
    assert len(table_chunks) == 1
    assert "| Widget | 100 |" in table_chunks[0]["content_text"]
    assert text_chunks[0]["section_title"] == "1. Financial Summary"
    assert text_chunks[0]["metadata"]["file_name"] == "invoice.pdf"
    assert len(text_chunks[0]["content_hash"]) == 64


async def test_rag_service_enforces_tenant_isolation_and_cites_sources() -> None:
    class FakeEmbedder(IEmbeddingProvider):
        async def embed_texts(self, texts: list[str]) -> list[list[float]]:
            return [[1.0, 0.0, 0.0] for _ in texts]

    class FakeLlm(ILlmProvider):
        async def generate_structured(
            self, prompt: str, json_schema: dict[str, Any], model_override: str | None = None
        ) -> dict[str, Any]:
            return {}

        async def generate_chat(
            self,
            messages: list[dict[str, str]],
            *,
            model_override: str | None = None,
            temperature: float = 0.2,
            max_tokens: int = 1024,
        ) -> str:
            return "The invoice total is 500.00 [doc:d1 p.1]."

    store = InMemoryVectorStore()
    tenant_a = str(uuid.uuid4())
    tenant_b = str(uuid.uuid4())
    doc_a = str(uuid.uuid4())
    await store.upsert_chunks(
        tenant_a,
        [
            {
                "id": "c1",
                "document_id": doc_a,
                "page_number": 1,
                "content_text": "Invoice total is 500.00 USD.",
                "embedding": [1.0, 0.0, 0.0],
                "metadata": {"file_name": "inv_a.pdf"},
            }
        ],
    )
    await store.upsert_chunks(
        tenant_b,
        [
            {
                "id": "c2",
                "document_id": str(uuid.uuid4()),
                "page_number": 1,
                "content_text": "Tenant B secret total is 9999.00.",
                "embedding": [1.0, 0.0, 0.0],
                "metadata": {"file_name": "inv_b.pdf"},
            }
        ],
    )

    ctx_a = TenantContext(
        subject="user@a.com",
        tenant_id=tenant_a,
        roles=["viewer"],
        permissions=["document.read"],
    )
    settings = Settings(app_env="test")

    with (
        patch("docintel.application.services.rag.rag_service.get_embedding_provider", return_value=FakeEmbedder()),
        patch("docintel.application.services.rag.rag_service.get_vector_store", return_value=store),
        patch(
            "docintel.application.services.rag.rag_service.get_llm_provider",
            return_value=(FakeLlm(), "fake-llm"),
        ),
    ):
        hits = await semantic_search(context=ctx_a, settings=settings, query="invoice total")
        assert len(hits) == 1
        assert hits[0]["document_id"] == doc_a

        res = await ask_documents(context=ctx_a, settings=settings, question="What is the total?")
        assert "500.00" in res["answer"]
        assert res["retrieved_count"] == 1
        assert res["citations"][0]["file_name"] == "inv_a.pdf"
