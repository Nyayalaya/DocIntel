"""RAG chunking, BGE-M3 indexing, hybrid search, and grounded Q&A services."""

from docintel.application.services.rag.chunker import StructureAwareChunker
from docintel.application.services.rag.indexing_service import index_document_chunks
from docintel.application.services.rag.rag_service import ask_documents, semantic_search

__all__ = [
    "StructureAwareChunker",
    "ask_documents",
    "index_document_chunks",
    "semantic_search",
]
