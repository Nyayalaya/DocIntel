"""Architecture boundary tests ensuring generic core and clean module separation."""

import ast
from pathlib import Path

SRC_ROOT = Path(__file__).resolve().parents[2] / "src" / "docintel"


def test_domain_does_not_import_presentation_application_or_infrastructure() -> None:
    domain_dir = SRC_ROOT / "domain"
    for py_file in domain_dir.rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith("docintel.presentation"), (
                    f"{py_file} must not import docintel.presentation"
                )
                assert not node.module.startswith("docintel.application"), (
                    f"{py_file} must not import docintel.application"
                )
                assert not node.module.startswith("docintel.infrastructure"), (
                    f"{py_file} must not import docintel.infrastructure"
                )


def test_core_models_contain_no_industry_specific_tables() -> None:
    models_dir = SRC_ROOT / "infrastructure" / "database" / "models"
    forbidden_terms = ("nexmed", "purchase_invoice", "court_case", "water_sample", "mes_logbook")
    for py_file in models_dir.rglob("*.py"):
        models_text = py_file.read_text(encoding="utf-8").lower()
        for term in forbidden_terms:
            assert term not in models_text, (
                f"Industry-specific term '{term}' found in {py_file.name}"
            )
