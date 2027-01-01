"""Pytest collection ordering helper for memory-bounded verification.

Ensures lightweight standalone memory checks (such as `test_knowledge_base.py`) run before
heavy web-framework test suites (`test_app.py` loading Streamlit/Plotly and `test_backend_api.py`
loading FastAPI/Starlette/HTTPX) in the same Python process.
"""

from __future__ import annotations

import pytest


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    def _sort_key(item: pytest.Item) -> tuple[int, str]:
        fname = item.path.name
        if fname == "test_knowledge_base.py":
            return (0, fname)
        if fname in {"test_app.py", "test_backend_api.py", "test_explain_file.py"}:
            return (2, fname)
        return (1, fname)

    items.sort(key=_sort_key)
