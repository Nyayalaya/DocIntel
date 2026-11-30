"""Concrete infrastructure provider implementations (one adapter class per file)."""

from docintel.infrastructure.providers.default_connector import DefaultConnector
from docintel.infrastructure.providers.easy_ocr_processor import EasyOcrProcessor
from docintel.infrastructure.providers.in_memory_job_queue import InMemoryBackgroundJobQueue
from docintel.infrastructure.providers.in_memory_vector_store import InMemoryVectorStore
from docintel.infrastructure.providers.local_document_storage import LocalDocumentStorage
from docintel.infrastructure.providers.local_embedding_provider import LocalHashEmbeddingProvider
from docintel.infrastructure.providers.local_structured_extractor import LocalStructuredExtractor
from docintel.infrastructure.providers.openai_llm_provider import OpenAiCompatibleLlmProvider
from docintel.infrastructure.providers.opencv_image_preprocessor import OpenCvImagePreprocessor
from docintel.infrastructure.providers.opencv_layout_processor import OpenCvLayoutProcessor
from docintel.infrastructure.providers.pdfplumber_table_extractor import PdfPlumberTableExtractor
from docintel.infrastructure.providers.pymupdf_processor import PyMuPdfProcessor
from docintel.infrastructure.providers.rapid_ocr_processor import RapidOcrProcessor
from docintel.infrastructure.providers.rule_document_classifier import RuleBasedDocumentClassifier

__all__ = [
    "DefaultConnector",
    "EasyOcrProcessor",
    "InMemoryBackgroundJobQueue",
    "InMemoryVectorStore",
    "LocalDocumentStorage",
    "LocalHashEmbeddingProvider",
    "LocalStructuredExtractor",
    "OpenAiCompatibleLlmProvider",
    "OpenCvImagePreprocessor",
    "OpenCvLayoutProcessor",
    "PdfPlumberTableExtractor",
    "PyMuPdfProcessor",
    "RapidOcrProcessor",
    "RuleBasedDocumentClassifier",
]
