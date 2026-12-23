"""
[MODELO] Definición simbólica/numérica del Hamiltoniano efectivo H(theta, t)
y métrica de coste normalizada en SI para condensados de magnones con modulación Floquet.
Backend cuántico: [NO_CONFIRMADO: backend_cuantico] -> Modo simulación clásica.
"""
from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True)
class FloquetHamiltonianParams:
    omega_0_rad_s: float           # [NO_CONFIRMADO: omega_0] [rad/s]
    omega_floquet_rad_s: float     # [NO_CONFIRMADO: Omega] [rad/s]
    omega_ref_rad_s: float         # [NO_CONFIRMADO: omega_ref] [rad/s] para normalización adimensional
    alpha_gilbert: float = 1e-5    # [HECHO] Amortiguamiento Bi:YIG [adimensional]
    coupling_g_rad_s: float = 0.0  # [NO_CONFIRMADO: g_eff] [rad/s]


def build_effective_hamiltonian_2x2(
    theta: np.ndarray, params: FloquetHamiltonianParams, t_s: float
) -> np.ndarray:
    """
    [MODELO] Construye matriz hermitiana efectiva 2x2 H(theta, t) / hbar en [rad/s].
    theta[0]: desintonía variacional [rad/s]; theta[1]: amplitud de acoplamiento [rad/s].
    """
    if theta.shape != (2,):
        raise ValueError("theta debe tener dimensión (2,).")
    detuning = params.omega_0_rad_s + float(theta[0])
    drive = (params.coupling_g_rad_s + float(theta[1])) * np.cos(params.omega_floquet_rad_s * t_s)
    return np.array([
        [0.5 * detuning, drive],
        [drive, -0.5 * detuning],
    ], dtype=np.complex128)


def expectation_cost_metric(
    theta: np.ndarray, params: FloquetHamiltonianParams,
    target_phase_rad: float, t_s: float = 0.0
) -> float:
    """
    [MODELO] Métrica de coste adimensional (en rad^2) sobre el estado propio fundamental simulado.
    Normaliza theta por omega_ref_rad_s para garantizar coherencia dimensional estricta.
    """
    if params.omega_ref_rad_s <= 0.0:
        raise ValueError("omega_ref_rad_s debe ser estrictamente positiva.")
    h_mat = build_effective_hamiltonian_2x2(theta, params, t_s)
    _, eigvecs = np.linalg.eigh(h_mat)
    psi_0 = eigvecs[:, 0]
    z_op = np.array([[1.0, 0.0], [0.0, -1.0]], dtype=np.complex128)
    exp_z = float(np.real(np.vdot(psi_0, z_op @ psi_0)))
    simulated_phase_rad = float(np.arccos(np.clip(exp_z, -1.0, 1.0)))
    theta_norm = theta / params.omega_ref_rad_s
    return float((simulated_phase_rad - target_phase_rad) ** 2 + params.alpha_gilbert * np.sum(theta_norm ** 2))
