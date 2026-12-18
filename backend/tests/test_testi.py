from pathlib import Path

import pytest

from app.readings import REQUIRED_FILES, validate_file

TESTI = Path(__file__).resolve().parents[1] / "testi"


@pytest.mark.parametrize("name", sorted(REQUIRED_FILES))
def test_testo_completo(name):
    assert validate_file(TESTI / f"{name}.json") == []
