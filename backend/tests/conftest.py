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


@pytest.fixture(scope="session")
def chart_rome(ephe):
    from datetime import date, time

    from app.chart import build_chart
    from app.timeconv import local_to_utc

    return build_chart(local_to_utc(date(1970, 7, 15), time(10, 0), "Europe/Rome"), 41.89, 12.48)


@pytest.fixture(scope="session")
def chart_no_time(ephe):
    from datetime import date

    from app.chart import build_chart
    from app.timeconv import local_to_utc

    return build_chart(local_to_utc(date(1980, 5, 1), None, "Europe/Rome"), 41.89, 12.48)


def _words(n: int = 100) -> str:
    return " ".join(["lorem"] * n)


@pytest.fixture
def fake_testi(tmp_path) -> Path:
    import json

    from app.readings import REQUIRED_FILES

    for name, sections in REQUIRED_FILES.items():
        data = {"titolo": f"Titolo {name}"}
        for section, keys in sections.items():
            data[section] = {k: _words() for k in keys}
        (tmp_path / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
    return tmp_path
