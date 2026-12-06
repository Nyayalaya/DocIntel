"""Rule-based taxonomy implementation of IDocumentClassifier."""

from typing import Any

from docintel.domain.interfaces.document_classifier import IDocumentClassifier


class RuleBasedDocumentClassifier(IDocumentClassifier):
    """Classifies documents against candidate types using keyword overlap scoring."""

    async def classify(self, text_sample: str, candidate_types: list[str]) -> dict[str, Any]:
        lowered = (text_sample or "").lower()
        if not candidate_types:
            return {"document_type": None, "confidence": None, "engine": "rule_classifier"}

        best_type: str | None = None
        best_hits = 0
        for candidate in candidate_types:
            tokens = [t for t in candidate.lower().replace("_", " ").replace("-", " ").split() if t]
            hits = sum(1 for t in tokens if t in lowered)
            if hits > best_hits:
                best_hits = hits
                best_type = candidate

        return {
            "document_type": best_type,
            "confidence": None,
            "matched_tokens": best_hits,
            "engine": "rule_classifier",
        }
