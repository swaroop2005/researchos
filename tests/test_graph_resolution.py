import pytest

from server.domain.graph.service import canonical_material, comparable_values


def test_material_aliases_resolve_deterministically() -> None:
    assert canonical_material("magnesium hydride") == "MgH2"
    assert canonical_material("β-MgH₂") == "MgH2"


def test_energy_claims_are_compared_in_one_unit() -> None:
    values = comparable_values((96.485332, "kJ/mol_H2", None), (1.0, "eV", None))
    assert values is not None
    assert values[0] == pytest.approx(values[1], rel=1e-6)
