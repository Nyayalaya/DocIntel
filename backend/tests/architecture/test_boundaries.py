"""Architecture boundary tests ensuring generic core and clean module separation."""

import ast
from pathlib import Path

SRC_ROOT = Path(__file__).resolve().parents[2] / "src" / "docintel"


def test_core_does_not_import_api_or_infrastructure() -> None:
    core_dir = SRC_ROOT / "core"
    for py_file in core_dir.rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith("docintel.api"), (
                    f"{py_file} must not import docintel.api"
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
