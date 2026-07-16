"""Local ASE + MACE adapter for the pack-defined MgH2 substitution screen."""

from pathlib import Path
from typing import Any


def run_local_ase(params: dict[str, Any], emit: callable) -> list[dict[str, Any]]:
    from ase.filters import FrechetCellFilter
    from ase.optimize import BFGS
    from mace.calculators import mace_mp
    from pymatgen.core import Lattice, Structure
    from pymatgen.io.ase import AseAtomsAdaptor

    lattice = Lattice.tetragonal(4.501, 3.010)
    structure = Structure.from_spacegroup("P4_2/mnm", lattice, ["Mg", "H"], [[0, 0, 0], [0.304, 0.304, 0]])
    base = AseAtomsAdaptor.get_atoms(structure).repeat(tuple(params.get("supercell", [2, 2, 2])))
    calculator = mace_mp(model="medium", device="cpu", default_dtype="float64")
    fmax = float(params.get("fmax", 0.01))
    host = base.copy(); host.calc = calculator
    emit("Relaxing MgH2 host with MACE-MP-0 medium.")
    BFGS(FrechetCellFilter(host), logfile=None).run(fmax=fmax, steps=300)
    host_energy = host.get_potential_energy()
    chemical_potentials = Path("packs/hydrogen-storage/chem_potentials.json")
    if not chemical_potentials.exists():
        raise RuntimeError("Missing pack-computed MACE chemical potentials; local-ase cannot report substitution energy honestly")
    import json
    mu = json.loads(chemical_potentials.read_text())
    results = []
    for dopant in params.get("dopants", ["Ti", "V", "Nb", "Zr"]):
        doped = base.copy(); index = next(index for index, atom in enumerate(doped) if atom.symbol == "Mg"); doped[index].symbol = dopant; doped.calc = calculator
        emit(f"Relaxing {dopant}-substituted MgH2.")
        BFGS(FrechetCellFilter(doped), logfile=None).run(fmax=fmax, steps=300)
        energy = doped.get_potential_energy() - host_energy - mu[dopant] + mu["Mg"]
        results.append({"dopant": dopant, "value": energy, "unit": "eV", "fidelity": "ml_potential"})
    return results
