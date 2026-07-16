from typing import Any


def run_mock(params: dict[str, Any]) -> tuple[list[str], list[dict[str, Any]]]:
    dopants = params.get("dopants", ["Ti", "V", "Nb", "Zr"])
    logs = ["MOCK FIDELITY — results are illustrative and cannot update hypotheses.", "Preparing template-shaped substitution screen."]
    results = [{"dopant": dopant, "value": -0.15 - index * 0.07, "unit": "eV", "fidelity": "mock"} for index, dopant in enumerate(dopants)]
    logs.append(f"Completed mock screen for {len(results)} dopants.")
    return logs, results
