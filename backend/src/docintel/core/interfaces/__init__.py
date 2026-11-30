"""Provider-neutral ports/interfaces re-exported from individual contract modules."""

from docintel.core.interfaces.background_job_queue import IBackgroundJobQueue
from docintel.core.interfaces.connector import IConnector
from docintel.core.interfaces.document_classifier import IDocumentClassifier
from docintel.core.interfaces.document_storage import IDocumentStorage
from docintel.core.interfaces.embedding_provider import IEmbeddingProvider
from docintel.core.interfaces.image_preprocessor import IImagePreprocessor
from docintel.core.interfaces.layout_processor import ILayoutProcessor
from docintel.core.interfaces.llm_provider import ILlmProvider
from docintel.core.interfaces.ocr_processor import IOcrProcessor
from docintel.core.interfaces.pdf_processor import IPdfProcessor
from docintel.core.interfaces.structured_extractor import IStructuredExtractor
from docintel.core.interfaces.table_extractor import ITableExtractor
from docintel.core.interfaces.vector_store import IVectorStore

__all__ = [
    "IBackgroundJobQueue",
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
