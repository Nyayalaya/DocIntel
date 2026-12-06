"""Centralized Open/Closed Dependency Injection & Provider Registries for DocIntel™."""

from __future__ import annotations

from collections.abc import Callable
from typing import ClassVar

from docintel.config.settings import Settings
from docintel.domain.interfaces.document_classifier import IDocumentClassifier
from docintel.domain.interfaces.document_storage import IDocumentStorage
from docintel.domain.interfaces.embedding_provider import IEmbeddingProvider
from docintel.domain.interfaces.llm_provider import ILlmProvider
from docintel.domain.interfaces.ocr_processor import IOcrProcessor
from docintel.domain.interfaces.vector_store import IVectorStore
from docintel.infrastructure.adapters.bge_m3_embedding_provider import (
    RemoteBgeM3EmbeddingProvider,
)
from docintel.infrastructure.adapters.in_memory_vector_store import InMemoryVectorStore
from docintel.infrastructure.adapters.local_embedding_provider import LocalHashEmbeddingProvider
from docintel.infrastructure.adapters.pgvector_store import PgVectorStore
from docintel.infrastructure.adapters.qdrant_store import QdrantVectorStore
from docintel.infrastructure.adapters.rule_document_classifier import RuleBasedDocumentClassifier
from docintel.infrastructure.database.session import get_session_factory
from docintel.infrastructure.llm.azure_openai_adapter import AzureOpenAiLlmProvider
from docintel.infrastructure.llm.claude_adapter import AnthropicLlmProvider
from docintel.infrastructure.llm.gemini_adapter import GeminiLlmProvider
from docintel.infrastructure.llm.gpt_adapter import OpenAiCompatibleLlmProvider
from docintel.infrastructure.llm.llama_adapter import OllamaLlmProvider
from docintel.infrastructure.ocr.easyocr_adapter import EasyOcrProcessor
from docintel.infrastructure.ocr.paddle_adapter import PaddleOcrProcessor
from docintel.infrastructure.ocr.rapidocr_adapter import RapidOcrProcessor
from docintel.infrastructure.ocr.surya_adapter import SuryaOcrProcessor
from docintel.infrastructure.storage.local_document_storage import LocalDocumentStorage

LlmFactory = Callable[[Settings], tuple[ILlmProvider | None, str]]
EmbeddingFactory = Callable[[Settings], IEmbeddingProvider | None]
VectorStoreFactory = Callable[[Settings], IVectorStore]


class LlmProviderRegistry:
    """Open/Closed registry for LLM providers (new providers register without editing core logic)."""

    _factories: ClassVar[dict[str, LlmFactory]] = {}

    @classmethod
    def register(cls, name: str, factory: LlmFactory) -> None:
        cls._factories[name.strip().lower()] = factory

    @classmethod
    def resolve(cls, provider_name: str, settings: Settings) -> tuple[ILlmProvider | None, str]:
        key = (provider_name or "none").strip().lower()
        factory = cls._factories.get(key)
        if factory is None:
            return None, "none"
        return factory(settings)

    @classmethod
    def registered_names(cls) -> list[str]:
        return sorted(cls._factories.keys())


class EmbeddingProviderRegistry:
    """Open/Closed registry for vector embedding providers (e.g., BGE-M3)."""

    _factories: ClassVar[dict[str, EmbeddingFactory]] = {}

    @classmethod
    def register(cls, name: str, factory: EmbeddingFactory) -> None:
        cls._factories[name.strip().lower()] = factory

    @classmethod
    def resolve(cls, provider_name: str, settings: Settings) -> IEmbeddingProvider | None:
        key = (provider_name or "none").strip().lower()
        factory = cls._factories.get(key)
        return factory(settings) if factory else None


class VectorStoreRegistry:
    """Open/Closed registry for portable vector stores (pgvector, Qdrant, in-memory)."""

    _factories: ClassVar[dict[str, VectorStoreFactory]] = {}

    @classmethod
    def register(cls, name: str, factory: VectorStoreFactory) -> None:
        cls._factories[name.strip().lower()] = factory

    @classmethod
    def resolve(cls, provider_name: str, settings: Settings) -> IVectorStore:
        key = (provider_name or "pgvector").strip().lower()
        factory = cls._factories.get(key) or cls._factories["pgvector"]
        return factory(settings)


def _build_gemini(settings: Settings) -> tuple[ILlmProvider | None, str]:
    if not settings.gemini_api_key.strip():
        return None, "none"
    return (
        GeminiLlmProvider(
            api_key=settings.gemini_api_key.strip(),
            default_model=settings.gemini_model,
        ),
        settings.gemini_model,
    )


def _build_claude(settings: Settings) -> tuple[ILlmProvider | None, str]:
    if not settings.anthropic_api_key.strip():
        return None, "none"
    return (
        AnthropicLlmProvider(
            api_key=settings.anthropic_api_key.strip(),
            default_model=settings.anthropic_model,
        ),
        settings.anthropic_model,
    )


def _build_openai(settings: Settings) -> tuple[ILlmProvider | None, str]:
    if not settings.openai_api_key.strip():
        return None, "none"
    return (
        OpenAiCompatibleLlmProvider(
            api_key=settings.openai_api_key.strip(),
            default_model=settings.openai_model,
        ),
        settings.openai_model,
    )


def _build_azure_openai(settings: Settings) -> tuple[ILlmProvider | None, str]:
    if not (
        settings.azure_openai_api_key.strip()
        and settings.azure_openai_endpoint.strip()
        and settings.azure_openai_deployment.strip()
    ):
        return None, "none"
    return (
        AzureOpenAiLlmProvider(
            endpoint=settings.azure_openai_endpoint.strip(),
            api_key=settings.azure_openai_api_key.strip(),
            deployment=settings.azure_openai_deployment.strip(),
            api_version=settings.azure_openai_api_version,
        ),
        f"azure/{settings.azure_openai_deployment.strip()}",
    )


def _build_ollama(settings: Settings) -> tuple[ILlmProvider | None, str]:
    return (
        OllamaLlmProvider(
            base_url=settings.ollama_base_url,
            default_model=settings.ollama_model,
        ),
        f"ollama/{settings.ollama_model}",
    )


LlmProviderRegistry.register("gemini", _build_gemini)
LlmProviderRegistry.register("claude", _build_claude)
LlmProviderRegistry.register("anthropic", _build_claude)
LlmProviderRegistry.register("claude-haiku", _build_claude)
LlmProviderRegistry.register("openai", _build_openai)
LlmProviderRegistry.register("azure_openai", _build_azure_openai)
LlmProviderRegistry.register("ollama", _build_ollama)

EmbeddingProviderRegistry.register(
    "bge_m3",
    lambda s: RemoteBgeM3EmbeddingProvider(
        base_url=s.bge_m3_base_url,
        api_key=s.bge_m3_api_key,
        model=s.bge_m3_model,
        dimensions=s.bge_m3_dimensions,
    ),
)
EmbeddingProviderRegistry.register(
    "bge_m3_remote",
    lambda s: RemoteBgeM3EmbeddingProvider(
        base_url=s.bge_m3_base_url,
        api_key=s.bge_m3_api_key,
        model=s.bge_m3_model,
        dimensions=s.bge_m3_dimensions,
    ),
)
EmbeddingProviderRegistry.register(
    "local_hash", lambda s: LocalHashEmbeddingProvider(dimensions=s.bge_m3_dimensions)
)

VectorStoreRegistry.register("pgvector", lambda s: PgVectorStore(get_session_factory(s)))
VectorStoreRegistry.register(
    "qdrant",
    lambda s: QdrantVectorStore(
        url=s.qdrant_url,
        api_key=s.qdrant_api_key,
        collection=s.qdrant_collection,
    ),
)
VectorStoreRegistry.register("in_memory", lambda _s: InMemoryVectorStore())


def get_document_storage(settings: Settings) -> IDocumentStorage:
    """Resolve the default platform-managed document storage adapter."""
    return LocalDocumentStorage(settings.document_storage_path)


def get_ocr_processor(provider_name: str, settings: Settings) -> IOcrProcessor | None:
    """Resolve an OCR adapter by name behind IOcrProcessor."""
    name = (provider_name or "none").strip().lower()
    langs = [lang.strip() for lang in settings.ocr_languages.split(",") if lang.strip()]
    if name in ("paddleocr", "docling_paddleocr"):
        return PaddleOcrProcessor(min_confidence=settings.ocr_min_confidence)
    if name == "surya":
        return SuryaOcrProcessor(min_confidence=settings.ocr_min_confidence)
    if name == "rapidocr":
        return RapidOcrProcessor()
    if name == "easyocr":
        return EasyOcrProcessor(default_languages=langs)
    return None


def get_llm_provider(provider_name: str, settings: Settings) -> tuple[ILlmProvider | None, str]:
    """Resolve an LLM adapter by name behind ILlmProvider via the OCP registry."""
    return LlmProviderRegistry.resolve(provider_name, settings)


def get_embedding_provider(settings: Settings) -> IEmbeddingProvider | None:
    """Resolve the configured embedding provider (e.g., BGE-M3) via the OCP registry."""
    return EmbeddingProviderRegistry.resolve(settings.embedding_provider, settings)


def get_vector_store(settings: Settings) -> IVectorStore:
    """Resolve the configured portable vector store (pgvector or Qdrant)."""
    return VectorStoreRegistry.resolve(settings.vector_store_provider, settings)


def get_document_classifier(_settings: Settings) -> IDocumentClassifier:
    """Resolve the configured document classifier behind IDocumentClassifier."""
    return RuleBasedDocumentClassifier()
