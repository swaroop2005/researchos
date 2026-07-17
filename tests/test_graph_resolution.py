import pytest

from server.domain.graph.service import apply_transform, canonical_material, canonical_property, comparable_values
from server.domain.ontology import canonical_unit, comparable_property_ids, comparison_transform, conditions_are_compatible, conflict_noise_floor, unit_is_compatible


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
    assert canonical_property({"property": "absorbed capacity"}) == "absorbed_hydrogen_capacity"
    assert canonical_property({"property": "total storage capacity"}) == "total_hydrogen_storage_capacity"


def test_pack_unit_aliases_normalize_before_property_and_conflict_comparisons() -> None:
    aliases = ["kJ/mol.H2", "kJ/mol H2", "kJ·mol−1 H2"]

    for alias in aliases:
        assert canonical_unit(alias) == "kJ/mol_H2"
        assert canonical_unit(alias, "formation_enthalpy") == "kJ/mol_H2"
        assert unit_is_compatible("formation_enthalpy", alias)
        assert comparable_values((-52.77, alias, None), (78.45, "kJ/mol_H2", None)) is not None


def test_conflicts_require_identical_structured_conditions() -> None:
    pristine = {"catalyst": None, "additive": None, "dopant": None, "loading": None, "treatment": None}
    lhea = {"catalyst": "LHEA", "additive": None, "dopant": None, "loading": "7%", "treatment": None}
    lhea_same = {"catalyst": "lhea", "additive": None, "dopant": None, "loading": "7%", "treatment": None}
    ws2 = {"catalyst": "WS2", "additive": None, "dopant": None, "loading": "7%", "treatment": None}
    different_treatment = {**pristine, "treatment": "absorption at 300 C under 13 atm H2"}

    assert conditions_are_compatible(pristine, pristine)
    assert conditions_are_compatible(pristine, different_treatment)
    assert conditions_are_compatible(lhea, lhea_same)
    assert not conditions_are_compatible(pristine, lhea)
    assert not conditions_are_compatible(lhea, ws2)
    assert not conditions_are_compatible(lhea, {"catalyst": "LHEA"})


def test_enthalpy_declares_catalyst_and_loading_insensitive() -> None:
    pristine = {"catalyst": None, "additive": None, "dopant": None, "loading": None, "treatment": None}
    catalyzed = {"catalyst": "LHEA", "additive": None, "dopant": None, "loading": "7%", "treatment": None}

    assert conditions_are_compatible(pristine, catalyzed, "desorption_enthalpy", "formation_enthalpy")
    assert not conditions_are_compatible(pristine, catalyzed, "gravimetric_capacity", "gravimetric_capacity")


def test_enthalpy_sign_convention_is_declared_by_the_pack() -> None:
    assert "formation_enthalpy" in comparable_property_ids("desorption_enthalpy")
    assert comparison_transform("desorption_enthalpy", "formation_enthalpy") == "negate"
    comparable = comparable_values((78.45, "kJ/mol_H2", None), (-52.77, "kJ/mol_H2", None))
    assert comparable is not None
    assert apply_transform(comparable[1], "negate") == 52.77


def test_pack_noise_floors_filter_small_absolute_deltas() -> None:
    assert conflict_noise_floor("desorbed_hydrogen_capacity", "wt%") == 0.5
    assert conflict_noise_floor("desorption_onset_T", "degC") == 5
    assert conflict_noise_floor("desorption_enthalpy", "kJ/mol_H2") == 5


def test_energy_claims_are_compared_in_one_unit() -> None:
    values = comparable_values((96.485332, "kJ/mol_H2", None), (1.0, "eV", None))
    assert values is not None
    assert values[0] == pytest.approx(values[1], rel=1e-6)
