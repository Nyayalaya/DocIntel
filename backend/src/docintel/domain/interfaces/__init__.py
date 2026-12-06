"""Provider-neutral ports/interfaces re-exported from individual contract modules."""

from docintel.domain.interfaces.background_job_queue import IBackgroundJobQueue
from docintel.domain.interfaces.chunking_strategy import IChunkingStrategy
from docintel.domain.interfaces.connector import IConnector
from docintel.domain.interfaces.document_classifier import IDocumentClassifier
from docintel.domain.interfaces.document_storage import IDocumentStorage
from docintel.domain.interfaces.embedding_provider import IEmbeddingProvider
from docintel.domain.interfaces.image_preprocessor import IImagePreprocessor
from docintel.domain.interfaces.layout_processor import ILayoutProcessor
from docintel.domain.interfaces.llm_provider import ILlmProvider
from docintel.domain.interfaces.ocr_processor import IOcrProcessor
from docintel.domain.interfaces.pdf_processor import IPdfProcessor
from docintel.domain.interfaces.structured_extractor import IStructuredExtractor
from docintel.domain.interfaces.table_extractor import ITableExtractor
from docintel.domain.interfaces.vector_store import IVectorStore

__all__ = [
    "IBackgroundJobQueue",
    "IChunkingStrategy",
    "IConnector",
    "IDocumentClassifier",
    "IDocumentStorage",
    "IEmbeddingProvider",
    "IImagePreprocessor",
    "ILayoutProcessor",
    "ILlmProvider",
    "IOcrProcessor",
    "IPdfProcessor",
    "IStructuredExtractor",
    "ITableExtractor",
    "IVectorStore",
]
