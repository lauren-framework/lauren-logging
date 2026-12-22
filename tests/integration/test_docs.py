"""Every Python block in the documentation runs, page by page, in order."""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

import pytest

import lauren_logging

pytest.importorskip("opentelemetry")

from lauren_logging._request_context import AVAILABLE

pytestmark = pytest.mark.integration

ROOT = Path(__file__).parents[2]
PAGES = [
    "README.md",
    *(f"docs/{p.name}" for p in sorted((ROOT / "docs").glob("*.md"))),
    "skills/lauren-logging/SKILL.md",
]
BLOCK = re.compile(r"^```python\n(.*?)^```", re.DOTALL | re.MULTILINE)


@pytest.fixture(autouse=True)
def _isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.chdir(tmp_path)
    lauren_logging.clear_context()
    yield
    lauren_logging.clear_context()


@pytest.mark.skipif(not AVAILABLE, reason="the examples are for the current lauren")
@pytest.mark.parametrize("page", PAGES)
def test_python_blocks_run(page: str) -> None:
    text = (ROOT / page).read_text(encoding="utf-8")
    namespace: dict[str, object] = {"__name__": "docs_example"}
    for match in BLOCK.finditer(text):
        # Pad with blank lines so a traceback points at the line in the page.
        padding = "\n" * (text[: match.start()].count("\n") + 1)
        code = compile(padding + match.group(1), str(ROOT / page), "exec")
        exec(code, namespace)
    for value in namespace.values():
        close = getattr(value, "close", None)
        if callable(close) and hasattr(value, "emit") and not isinstance(value, type):
            close()


def test_documentation_has_no_stale_references() -> None:
    allowed = re.compile(
        r"(?:not|never) (?:run )?[`*]*pip install lauren-logging", re.I
    )
    for page in [*PAGES, "llms.txt", "llms-full.txt", "CONTRIBUTING.md", "SECURITY.md"]:
        text = (ROOT / page).read_text(encoding="utf-8")
        assert "your-org" not in text, page
        installs = len(re.findall(r"pip install [\"']?lauren-logging(?!.*git\+)", text))
        assert installs == len(allowed.findall(text)), page
