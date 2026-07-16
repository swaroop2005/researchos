import pytest

from server.domain.results.service import normalized_value, property_name


def test_result_property_defaults_to_substitution_energy() -> None:
    assert property_name({"ext": {}}) == "substitution_energy"


def test_energy_literature_values_normalize_to_result_unit() -> None:
    assert normalized_value(1.0, "eV", "kJ/mol_H2") == pytest.approx(96.485, rel=1e-4)
    assert normalized_value(96.485, "kJ/mol_H2", "eV") == pytest.approx(1.0, rel=1e-4)


def test_noncomparable_units_do_not_create_an_overlay() -> None:
    assert normalized_value(300.0, "degC", "eV") is None
