import pytest

from server.domain.graph.service import canonical_material, canonical_property, comparable_values
from server.domain.ontology import unit_is_compatible


def test_material_aliases_resolve_deterministically() -> None:
    assert canonical_material("magnesium hydride") == "MgH2"
    assert canonical_material("β-MgH₂") == "MgH2"
    assert canonical_material("MgH2-7%LHEA") == "MgH2"
    assert canonical_material("HEA-catalyzed MgH2") == "MgH2"


def test_property_aliases_and_units_resolve_against_the_pack() -> None:
    assert canonical_property({"property": "onset_dehydrogenation_temperature"}) == "desorption_onset_T"
    assert canonical_property({"property": "onset hydrogen desorption temperature"}) == "desorption_onset_T"
    assert unit_is_compatible("desorption_onset_T", "degC")
    assert not unit_is_compatible("desorption_onset_T", "wt%")
    assert not unit_is_compatible("gravimetric_capacity", "degC")


def test_energy_claims_are_compared_in_one_unit() -> None:
    values = comparable_values((96.485332, "kJ/mol_H2", None), (1.0, "eV", None))
    assert values is not None
    assert values[0] == pytest.approx(values[1], rel=1e-6)
