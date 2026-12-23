"""
[MODELO] Simulador variacional VQE (TwoLocal: ry + cz, reps=2) en NumPy puro
para configuraciones de 7 cúbits (auditado) y 16 cúbits (proyección NISQ),
con soporte para observable local P3 ('IIZ' + 'I'*(n-3)) y mitigación ZNE.
"""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True)
class VQEFractalConfig:
    n_qubits: int = 16
    reps: int = 2
    target_z_qubit: int = 2  # Operador P3: 'IIZ' + 'I'*(n-3)
    depolarizing_rate: float = 0.015
    seed: int = 42


def _apply_ry(state: np.ndarray, qubit: int, theta: float, n_qubits: int) -> np.ndarray:
    """Aplica rotación R_y(theta) sobre un cúbit del vector de estado [MODELO]."""
    c = np.cos(0.5 * theta)
    s = np.sin(0.5 * theta)
    axis = n_qubits - 1 - qubit
    psi = state.reshape([2] * n_qubits)
    psi = np.moveaxis(psi, axis, 0)
    out = np.empty_like(psi)
    out[0] = c * psi[0] - s * psi[1]
    out[1] = s * psi[0] + c * psi[1]
    out = np.moveaxis(out, 0, axis)
    return out.reshape(-1)


def _apply_cz_linear(state: np.ndarray, n_qubits: int) -> np.ndarray:
    """Aplica compuertas CZ en cadena lineal (q, q+1) [MODELO]."""
    psi = state.copy()
    indices = np.arange(psi.size)
    for q in range(n_qubits - 1):
        bit_a = (indices >> (n_qubits - 1 - q)) & 1
        bit_b = (indices >> (n_qubits - 2 - q)) & 1
        mask = (bit_a == 1) & (bit_b == 1)
        psi[mask] *= -1.0
    return psi


def prepare_twolocal_state(theta: np.ndarray, n_qubits: int = 16, reps: int = 2) -> np.ndarray:
    """
    [MODELO] Prepara el estado |psi(theta)> del ansatz TwoLocal ('ry', 'cz', reps).
    Número esperado de parámetros: (reps + 1) * n_qubits.
    """
    expected = (reps + 1) * n_qubits
    if theta.size != expected:
        raise ValueError(f"Se esperaban {expected} parámetros para n={n_qubits}, reps={reps}; recibido {theta.size}.")

    state = np.zeros(1 << n_qubits, dtype=complex)
    state[0] = 1.0
    idx = 0
    for r in range(reps + 1):
        for q in range(n_qubits):
            state = _apply_ry(state, q, float(theta[idx]), n_qubits)
            idx += 1
        if r < reps:
            state = _apply_cz_linear(state, n_qubits)
    return state


def expectation_pauli_z_local(state: np.ndarray, qubit: int, n_qubits: int) -> float:
    """[MODELO] Calcula <psi | Z_qubit | psi> (operador P3 cuando qubit=2)."""
    indices = np.arange(state.size)
    bit = (indices >> (n_qubits - 1 - qubit)) & 1
    probs = np.abs(state) ** 2
    signs = np.where(bit == 0, 1.0, -1.0)
    return float(np.sum(signs * probs))


def evaluate_vqe_p3_with_zne(
    theta: np.ndarray,
    cfg: VQEFractalConfig = VQEFractalConfig(),
    energy_scale_ev: float = 3.5135,
) -> dict[str, object]:
    """
    [MODELO] Evalúa el observable local P3 en simulación ideal y con ruido
    despolarizante + extrapolación Richardson (ZNE, escalas 1 y 3).
    """
    if cfg.n_qubits not in (7, 16):
        raise ValueError("n_qubits debe ser 7 (auditado) o 16 (proyección TwoLocal).")

    state = prepare_twolocal_state(theta, n_qubits=cfg.n_qubits, reps=cfg.reps)
    z_ideal = expectation_pauli_z_local(state, cfg.target_z_qubit, cfg.n_qubits)
    energy_ideal_ev = energy_scale_ev * z_ideal

    n_cz_layers = cfg.reps * (cfg.n_qubits - 1)
    p_eff = cfg.depolarizing_rate * max(1, n_cz_layers // 4)
    damp_l1 = max(0.0, 1.0 - p_eff)
    damp_l3 = max(0.0, 1.0 - 3.0 * p_eff)

    rng = np.random.default_rng(cfg.seed)
    z_l1 = z_ideal * damp_l1 + float(rng.normal(0.0, 0.004))
    z_l3 = z_ideal * damp_l3 + float(rng.normal(0.0, 0.006))
    # Extrapolación lineal Richardson a ruido cero: (3*E(1) - E(3)) / 2
    z_zne = (3.0 * z_l1 - z_l3) / 2.0

    return {
        "evidence_level": "[MODELO]",
        "observable_note": "Operador local P3 (IIZ...I); prueba de concepto, no Hamiltoniano molecular completo.",
        "n_qubits": cfg.n_qubits,
        "reps": cfg.reps,
        "z_ideal": float(z_ideal),
        "z_noisy_l1": float(z_l1),
        "z_zne": float(z_zne),
        "energy_ideal_ev": float(energy_ideal_ev),
        "energy_zne_ev": float(energy_scale_ev * z_zne),
        "zne_error_vs_ideal": float(abs(z_zne - z_ideal)),
        "raw_error_vs_ideal": float(abs(z_l1 - z_ideal)),
        "hardware_backend": "[NO_CONFIRMADO: backend_cuantico_objetivo]",
    }
