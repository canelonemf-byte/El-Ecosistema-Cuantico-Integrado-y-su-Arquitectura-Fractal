"""
[MODELO] Motor numérico auditado para dinámica excitónica FMO (Lindblad/HEOM)
y transporte asistido por entorno (ENAQT) en NumPy/SciPy.

Reemplaza implementaciones legacy con silenciamiento de excepciones y
estandariza las constantes de conversión CM_TO_RADPS y K_TO_CM.
"""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np
from scipy.linalg import expm

CM_TO_RADPS: float = 0.188365
K_TO_CM: float = 0.6950348

# Hamiltoniano reducido de 3 sitios auditado [cm^-1] (Auditoría Técnica)
H_FMO_3X3_CM = np.array(
    [
        [280.0, -106.0, 8.0],
        [-106.0, 420.0, 28.0],
        [8.0, 28.0, 0.0],
    ],
    dtype=float,
)

# Hamiltoniano estándar de 7 sitios FMO [cm^-1] (Adolphs & Renger)
H_FMO_7X7_CM = np.array(
    [
        [200.0, -87.7, 5.5, -5.9, 6.7, -13.7, -9.9],
        [-87.7, 320.0, 30.8, 8.2, 0.7, 11.8, 4.3],
        [5.5, 30.8, 0.0, -53.5, -2.2, -9.6, 6.0],
        [-5.9, 8.2, -53.5, 110.0, -70.7, -17.0, -63.3],
        [6.7, 0.7, -2.2, -70.7, 270.0, 81.1, -1.3],
        [-13.7, 11.8, -9.6, -17.0, 81.1, 420.0, 39.7],
        [-9.9, 4.3, 6.0, -63.3, -1.3, 39.7, 230.0],
    ],
    dtype=float,
)


@dataclass(frozen=True)
class FMOAuditConfig:
    n_sites: int = 3
    temperature_k: float = 300.0
    dephasing_rate_ps_inv: float = 2.0
    sink_rate_ps_inv: float = 6.46
    t_max_ps: float = 5.0
    n_steps: int = 250


def build_lindblad_superoperator(
    h_rad_ps: np.ndarray,
    dephasing_rate_ps_inv: float,
    sink_rate_ps_inv: float,
    sink_site_idx: int = 2,
) -> np.ndarray:
    """
    [MODELO] Construye el superoperador de Liouville-Lindblad L tal que
    d(vec(rho))/dt = L @ vec(rho), incluyendo desfasaje puro y sumidero reactivo.
    """
    n = h_rad_ps.shape[0]
    ident = np.eye(n, dtype=complex)
    # Término unitario: -i (H \otimes I - I \otimes H^T)
    liouvillian = -1j * (np.kron(h_rad_ps, ident) - np.kron(ident, h_rad_ps.T))

    # Desfasaje puro local: L_k = sqrt(gamma) |k><k|
    for k in range(n):
        proj = np.zeros((n, n), dtype=complex)
        proj[k, k] = 1.0
        jump = np.sqrt(max(dephasing_rate_ps_inv, 0.0)) * proj
        jd_j = jump.conj().T @ jump
        liouvillian += (
            np.kron(jump, jump.conj())
            - 0.5 * np.kron(jd_j, ident)
            - 0.5 * np.kron(ident, jd_j.T)
        )

    # Sumidero reactivo en el sitio objetivo (pérdida de traza = P_RC)
    if sink_rate_ps_inv > 0.0:
        proj_s = np.zeros((n, n), dtype=complex)
        proj_s[sink_site_idx, sink_site_idx] = 1.0
        liouvillian -= 0.5 * sink_rate_ps_inv * (
            np.kron(proj_s, ident) + np.kron(ident, proj_s.T)
        )

    return liouvillian


def simulate_fmo_lindblad(cfg: FMOAuditConfig = FMOAuditConfig()) -> dict[str, object]:
    """
    [MODELO] Simula la evolución temporal exacta del sistema FMO mediante
    exponenciación del superoperador de Lindblad (sin ruido artificial).
    """
    if cfg.n_sites == 3:
        h_cm = H_FMO_3X3_CM
    elif cfg.n_sites == 7:
        h_cm = H_FMO_7X7_CM
    else:
        raise ValueError(f"n_sites debe ser 3 o 7, recibido: {cfg.n_sites}")

    if cfg.temperature_k <= 0.0:
        raise ValueError("temperature_k debe ser positiva [K].")

    h_rad_ps = h_cm * CM_TO_RADPS
    liouvillian = build_lindblad_superoperator(
        h_rad_ps=h_rad_ps,
        dephasing_rate_ps_inv=cfg.dephasing_rate_ps_inv,
        sink_rate_ps_inv=cfg.sink_rate_ps_inv,
        sink_site_idx=2,
    )

    dt = cfg.t_max_ps / max(cfg.n_steps, 1)
    propagator = expm(liouvillian * dt)

    n = cfg.n_sites
    rho = np.zeros((n, n), dtype=complex)
    rho[0, 0] = 1.0
    vec = rho.reshape(-1)

    times = np.linspace(0.0, cfg.t_max_ps, cfg.n_steps + 1)
    populations = np.zeros((cfg.n_steps + 1, n), dtype=float)
    coherence_12 = np.zeros(cfg.n_steps + 1, dtype=float)
    p_rc = np.zeros(cfg.n_steps + 1, dtype=float)

    for idx in range(cfg.n_steps + 1):
        mat = vec.reshape((n, n))
        populations[idx] = np.real(np.diag(mat))
        coherence_12[idx] = float(np.abs(mat[0, 1]))
        trace_val = float(np.real(np.trace(mat)))
        p_rc[idx] = max(0.0, 1.0 - trace_val)
        if idx < cfg.n_steps:
            vec = propagator @ vec

    integral_coh = float(np.trapezoid(coherence_12, times))
    return {
        "evidence_level": "[MODELO]",
        "n_sites": cfg.n_sites,
        "temperature_k": cfg.temperature_k,
        "times_ps": times,
        "populations": populations,
        "coherence_12": coherence_12,
        "max_coherence_12": float(np.max(coherence_12)),
        "integral_coherence_12_ps": integral_coh,
        "p_rc_final": float(p_rc[-1]),
        "trace_conservation_error": float(np.max(np.abs((np.sum(populations, axis=1) + p_rc) - 1.0))),
    }


def run_enaqt_sweep(
    gamma_values_ps_inv: np.ndarray | None = None,
    n_sites: int = 3,
    dephasing_rate_ps_inv: float = 2.0,
    t_max_ps: float = 5.0,
) -> dict[str, object]:
    """
    [MODELO] Barrido paramétrico ENAQT sobre la tasa de acoplamiento al sumidero
    Gamma_{3->RC} para localizar el máximo de extracción excitónica.
    """
    if gamma_values_ps_inv is None:
        gamma_values_ps_inv = np.linspace(0.1, 12.0, 25)

    p_rc_list = []
    for gamma_sink in gamma_values_ps_inv:
        res = simulate_fmo_lindblad(
            FMOAuditConfig(
                n_sites=n_sites,
                dephasing_rate_ps_inv=dephasing_rate_ps_inv,
                sink_rate_ps_inv=float(gamma_sink),
                t_max_ps=t_max_ps,
                n_steps=150,
            )
        )
        p_rc_list.append(float(res["p_rc_final"]))

    p_rc_arr = np.asarray(p_rc_list, dtype=float)
    best_idx = int(np.argmax(p_rc_arr))
    return {
        "evidence_level": "[MODELO]",
        "gamma_values_ps_inv": gamma_values_ps_inv,
        "p_rc_final": p_rc_arr,
        "gamma_opt_ps_inv": float(gamma_values_ps_inv[best_idx]),
        "p_rc_max": float(p_rc_arr[best_idx]),
    }
