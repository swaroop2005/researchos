"""Local ASE + MACE adapter for the pack-defined MgH2 substitution screen."""

import os
import threading
from pathlib import Path
from typing import Any, Callable

_CALCULATOR: Any | None = None
_HOST_ENERGIES: dict[tuple[tuple[int, ...], float], float] = {}
_RUN_LOCK = threading.Lock()

class OptimizerLog:
    """Small file-like sink that turns ASE optimizer rows into SSE log lines."""

    def __init__(self, emit: Callable[[str], None]) -> None:
        self.emit = emit

    def write(self, message: str) -> int:
        for line in message.splitlines():
            if line.strip():
                self.emit(line.strip())
        return len(message)

    def flush(self) -> None:
        pass


def run_local_ase(params: dict[str, Any], emit: Callable[[str], None]) -> list[dict[str, Any]]:
    from ase.filters import FrechetCellFilter
    from ase.optimize import BFGS
    from mace.calculators import mace_mp
    from pymatgen.core import Lattice, Structure
    from pymatgen.io.ase import AseAtomsAdaptor
    import torch

    threads = max(1, int(os.getenv("COMPUTE_TORCH_THREADS", "4")))
    torch.set_num_threads(threads)
    try:
        torch.set_num_interop_threads(1)
    except RuntimeError:
        # The worker process is expected to be fresh, but don't hide a real run
        # if another library initialized Torch first.
        pass
    emit(f"Torch CPU threads={torch.get_num_threads()}, interop threads=1.")

    supercell = tuple(int(value) for value in params.get("supercell", [2, 2, 2]))
    fmax = float(params.get("fmax", 0.01))
    with _RUN_LOCK:
        global _CALCULATOR
        if _CALCULATOR is None:
            emit("Loading MACE-MP-0 medium model into the persistent compute worker.")
            _CALCULATOR = mace_mp(model="medium", device="cpu", default_dtype="float64")
        else:
            emit("Reusing warm MACE-MP-0 medium model.")
        lattice = Lattice.tetragonal(4.501, 3.010)
        structure = Structure.from_spacegroup("P4_2/mnm", lattice, ["Mg", "H"], [[0, 0, 0], [0.304, 0.304, 0]])
        base = AseAtomsAdaptor.get_atoms(structure).repeat(supercell)
        host_key = (supercell, fmax)
        host_energy = _HOST_ENERGIES.get(host_key)
        if host_energy is None:
            host = base.copy()
            host.calc = _CALCULATOR
            emit("Relaxing MgH2 host with MACE-MP-0 medium.")
            BFGS(FrechetCellFilter(host), logfile=OptimizerLog(emit)).run(fmax=fmax, steps=300)
            host_energy = host.get_potential_energy()
            _HOST_ENERGIES[host_key] = host_energy
        else:
            emit("Reusing cached relaxed MgH2 host energy for identical supercell and fmax.")
        chemical_potentials = Path("packs/hydrogen-storage/chem_potentials.json")
        if not chemical_potentials.exists():
            raise RuntimeError("Missing pack-computed MACE chemical potentials; local-ase cannot report substitution energy honestly")
        import json
        mu = json.loads(chemical_potentials.read_text())
        results = []
        for dopant in params.get("dopants", ["Ti", "V", "Nb", "Zr"]):
            doped = base.copy()
            index = next(index for index, atom in enumerate(doped) if atom.symbol == "Mg")
            doped[index].symbol = dopant
            doped.calc = _CALCULATOR
            emit(f"Relaxing {dopant}-substituted MgH2.")
            BFGS(FrechetCellFilter(doped), logfile=OptimizerLog(emit)).run(fmax=fmax, steps=300)
            energy = doped.get_potential_energy() - host_energy - mu[dopant] + mu["Mg"]
            results.append({"dopant": dopant, "value": energy, "unit": "eV", "fidelity": "ml_potential"})
        return results
