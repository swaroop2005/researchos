"""Compute pack chemical potentials once during compute-image build."""
import json
from pathlib import Path

from ase.build import bulk
from mace.calculators import mace_mp

calculator = mace_mp(model="medium", device="cpu", default_dtype="float64")
values = {}
for element in ("Mg", "Ti", "V", "Nb", "Zr"):
    atoms = bulk(element)
    atoms.calc = calculator
    values[element] = atoms.get_potential_energy() / len(atoms)
Path("packs/hydrogen-storage/chem_potentials.json").write_text(json.dumps(values, indent=2) + "\n")
