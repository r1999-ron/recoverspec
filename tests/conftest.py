from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def v1_text() -> str:
    return (ROOT / "examples" / "minicommerce-v1.yaml").read_text(encoding="utf-8")


@pytest.fixture
def v2_text() -> str:
    return (ROOT / "examples" / "minicommerce-v2.yaml").read_text(encoding="utf-8")

