from pathlib import Path

import pytest

from app.places import Places
from scripts.build_cities import build

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def places_db(tmp_path_factory) -> Path:
    db = tmp_path_factory.mktemp("places") / "cities.sqlite"
    build(
        FIXTURES / "geonames_sample.txt",
        FIXTURES / "admin1_sample.txt",
        db,
        FIXTURES / "alt_it_sample.txt",
        FIXTURES / "admin2_sample.txt",
    )
    return db


@pytest.fixture(scope="session")
def places(places_db) -> Places:
    return Places(places_db)


EPHE_DIR = Path(__file__).resolve().parents[1] / "data" / "ephe"


@pytest.fixture(scope="session")
def ephe():
    from app.ephem import init_ephe

    init_ephe(EPHE_DIR)
    return EPHE_DIR
