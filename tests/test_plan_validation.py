import pytest

from server.domain.plans.service import default_parameters, validate_parameters


def test_template_parameters_validate() -> None:
    assert validate_parameters(default_parameters("ml_potential"))[0]["name"] == "dopants"


def test_scalar_dopant_is_coerced_to_a_single_element_list() -> None:
    parameters = default_parameters("ml_potential")
    next(item for item in parameters if item["name"] == "dopants")["value"] = "Ti"

    validated = validate_parameters(parameters)

    assert next(item for item in validated if item["name"] == "dopants")["value"] == ["Ti"]


def test_invalid_scalar_for_an_integer_list_is_rejected() -> None:
    parameters = default_parameters("ml_potential")
    next(item for item in parameters if item["name"] == "supercell")["value"] = 2

    with pytest.raises(ValueError, match="PLAN_PARAMETER_OUT_OF_RANGE"):
        validate_parameters(parameters)


def test_force_tolerance_stays_in_template_range() -> None:
    parameters = default_parameters("ml_potential")
    next(item for item in parameters if item["name"] == "fmax")["value"] = 0.5
    with pytest.raises(ValueError, match="PLAN_PARAMETER_OUT_OF_RANGE"):
        validate_parameters(parameters)


def test_plan_requires_each_template_parameter_once() -> None:
    parameters = default_parameters("ml_potential")
    parameters[-1]["name"] = "dopants"
    with pytest.raises(ValueError, match="PLAN_PARAMETER_OUT_OF_RANGE"):
        validate_parameters(parameters)
