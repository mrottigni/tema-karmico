import pytest

from app.places import Places, normalize


def test_search_prefix_ranked_by_population(places):
    assert places.search("rom")[0].id == 3169070


def test_search_ignores_accents(places):
    assert places.search("forli")[0].name == "Forlì"


def test_search_alternate_names(places):
    assert any(c.id == 3169070 for c in places.search("rome"))


def test_italian_display_name(places):
    assert places.get(3169070).name == "Roma"
    assert places.search("milano")[0].name == "Milano"
    assert places.search("londra")[0].id == 2643743


def test_non_italian_alt_names_ignored_for_display(places):
    # Tromsø non ha nome italiano: resta il nome GeoNames
    assert places.get(3133880).name == "Tromsø"


def test_homonyms_carry_region_and_country(places):
    r = places.search("san giorgio")
    assert len(r) == 2 and r[0].region != r[1].region and all(c.country for c in r)


def test_homonyms_valencia_different_countries(places):
    r = places.search("valencia")
    assert {c.country for c in r} == {"ES", "VE"}


def test_get_returns_full_city(places):
    c = places.get(3176746)
    assert (c.region, c.country, c.tz) == ("Emilia-Romagna", "IT", "Europe/Rome")
    assert abs(c.lat - 44.22268) < 1e-6 and abs(c.lon - 12.04075) < 1e-6


def test_get_unknown_returns_none(places):
    assert places.get(999999999) is None


def test_short_query_returns_empty(places):
    assert places.search("r") == []


def test_search_limit(places):
    assert len(places.search("ro", limit=1)) == 1


def test_search_does_not_duplicate_cities(places):
    ids = [c.id for c in places.search("rom")]
    assert len(ids) == len(set(ids))


def test_search_treats_like_wildcards_literally(places):
    assert places.search("%%") == []


def test_normalize():
    assert normalize("Forlì") == "forli"
    assert normalize("Tromsø") == "tromso"
    assert normalize("Sant'Angelo-Lodigiano") == "sant angelo lodigiano"
    assert normalize("  San   Giorgio ") == "san giorgio"


def test_region_localized_to_italian(places):
    assert places.get(3173435).region == "Lombardia"
    assert places.get(3169070).region == "Latium"  # nessun nome italiano nel fixture


def test_same_region_homonyms_differ_by_province(places):
    r = places.search("castelnuovo")
    assert len(r) == 2 and r[0].region == r[1].region
    assert {c.province for c in r} == {"Provincia di Bergamo", "Varese"}


def test_city_without_province_has_empty_string(places):
    assert places.get(3169070).province == ""


def test_italian_name_excludes_colloquial_historic_and_other_languages(places):
    # nel fixture le righe escluse precedono quella corretta
    assert places.get(3169070).name == "Roma"


def test_italian_name_first_when_none_preferred(places):
    assert places.get(3173435).name == "Milano"


def test_display_name_prefix_beats_foreign_alt_name_match(places):
    # Voronezh (5M, RU) corrisponde solo con l'alias "Romanoff"
    ids = [c.id for c in places.search("roma")]
    assert ids[0] == 3169070
    assert ids.index(6100002) < ids.index(6100001)
    assert ids.index(3169071) < ids.index(6100001)
    assert 6100001 in ids


def test_rome_finds_roma_first_even_with_italian_display_prefixes(places):
    assert places.search("rome")[0].id == 3169070


def test_italian_prefix_beats_foreign_exact_match(places):
    # "Rhod" (US, nome mostrato esatto) dopo Rhodena (IT, solo prefisso), poi Rhodes (GR)
    assert [c.id for c in places.search("rhod")] == [6100004, 6100006, 6100005]


def test_alt_name_still_found_after_display_matches(places):
    assert places.search("mailand")[0].id == 3173435


def test_exact_display_name_beats_larger_prefix_match(places):
    ids = [c.id for c in places.search("rho")]
    assert ids[0] == 6100003
    assert ids.index(6100003) < ids.index(6100004)


def test_same_tier_italy_first_then_population(places):
    ids = [c.id for c in places.search("rhode")]
    assert ids == [6100004, 6100005]
    ids = [c.id for c in places.search("valencia")]
    assert ids == [3625549, 2509954]  # stessa tier, nessuna IT: popolazione decrescente


def test_search_with_lone_surrogate_does_not_raise(places):
    assert places.search("ro\ud800ma")[0].id == 3169070


def test_missing_db_fails_at_construction(tmp_path):
    with pytest.raises(FileNotFoundError):
        Places(tmp_path / "manca.sqlite")
