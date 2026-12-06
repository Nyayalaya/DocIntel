"""Concrete infrastructure adapters (non-OCR/LLM/Storage adapters)."""

from docintel.infrastructure.adapters.default_connector import DefaultConnector
from docintel.infrastructure.adapters.in_memory_job_queue import InMemoryBackgroundJobQueue
from docintel.infrastructure.adapters.in_memory_vector_store import InMemoryVectorStore
from docintel.infrastructure.adapters.local_embedding_provider import LocalHashEmbeddingProvider
from docintel.infrastructure.adapters.local_structured_extractor import LocalStructuredExtractor
from docintel.infrastructure.adapters.opencv_image_preprocessor import OpenCvImagePreprocessor
from docintel.infrastructure.adapters.opencv_layout_processor import OpenCvLayoutProcessor
from docintel.infrastructure.adapters.pdfplumber_table_extractor import PdfPlumberTableExtractor
from docintel.infrastructure.adapters.pymupdf_processor import PyMuPdfProcessor
from docintel.infrastructure.adapters.rule_document_classifier import RuleBasedDocumentClassifier

__all__ = [
    "DefaultConnector",
    "InMemoryBackgroundJobQueue",
    "InMemoryVectorStore",
    "LocalHashEmbeddingProvider",
    "LocalStructuredExtractor",
    "OpenCvImagePreprocessor",
    "OpenCvLayoutProcessor",
    "PdfPlumberTableExtractor",
    "PyMuPdfProcessor",
    "RuleBasedDocumentClassifier",
]
