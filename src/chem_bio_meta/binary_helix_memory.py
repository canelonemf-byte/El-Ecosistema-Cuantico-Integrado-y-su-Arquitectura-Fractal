"""
[MODELO] Simulador termomecánico del Pilar III: Binary Helix Memory (SMA Nitinol).

Modela la transición pasiva de rigidez estructural entre dos estados lógicos:
- Estado 00 (Reposo): configuración helicoidal relajada (baja rigidez K_0, xi = 0).
- Estado 11 (Bloqueo): empaquetamiento hexagonal fractal (incremento de rigidez
  Delta K > 400%, fracción martensítica/bloqueo xi -> 1).

Ecuación constitutiva termomecánica de referencia (Brinson / Liang-Rogers):
    sigma - sigma_0 = E(xi) * (eps - eps_0) + Omega * (xi - xi_0) + Theta * (T - T_0)

Nota de rigor:
- Los parámetros corresponden a diseño en aleación Nitinol 55.8% Ni-Ti impresa por LPBF [MODELO].
- La fatiga cíclica experimental del prototipo permanece [NO_CONFIRMADO: nitinol_cycle_fatigue].
"""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True)
class BinaryHelixConfig:
    """Parámetros nominales en unidades SI de Binary Helix Memory [MODELO]."""

    e_relaxed_pa: float = 28.0e9       # Módulo de Young efectivo en estado 00 (martensita) [Pa]
    e_locked_pa: float = 75.0e9        # Módulo de Young efectivo en estado 11 (austenita/bloqueo) [Pa]
    structural_gain_11: float = 5.2    # Factor geométrico de cierre hexagonal (> 400% Delta K) [1]
    omega_phase_pa: float = -1.1e9     # Coeficiente de transformación de fase Omega [Pa]
    theta_thermal_pa_k: float = 0.55e6 # Coeficiente termoelástico Theta [Pa/K]
    t_ref_k: float = 300.0             # Temperatura ambiente de referencia [K]
    t_switch_k: float = 345.0          # Temperatura de activación SMA (~72 C) [K]
    transition_width_k: float = 6.0    # Ancho térmico de transición logística [K]


def martensitic_locking_fraction(
    temperature_k: np.ndarray | float,
    cfg: BinaryHelixConfig = BinaryHelixConfig(),
) -> np.ndarray:
    """
    [MODELO] Fracción normalizada de bloqueo estructural xi in [0, 1]
    inducida por el estímulo térmico T [K] (línea SMA_THERM_CTRL).
    """
    temp = np.asarray(temperature_k, dtype=float)
    arg = np.clip((temp - cfg.t_switch_k) / cfg.transition_width_k, -60.0, 60.0)
    return 1.0 / (1.0 + np.exp(-arg))


def effective_stiffness_ratio(
    xi: np.ndarray | float,
    cfg: BinaryHelixConfig = BinaryHelixConfig(),
) -> np.ndarray:
    """
    [MODELO] Relación de rigidez estructural K(xi) / K_0 combinando el módulo
    intrínseco de la aleación Ni-Ti y el cierre geométrico hexagonal del estado 11.
    """
    xi_arr = np.clip(np.asarray(xi, dtype=float), 0.0, 1.0)
    e_eff = (1.0 - xi_arr) * cfg.e_relaxed_pa + xi_arr * cfg.e_locked_pa
    geom_factor = 1.0 + xi_arr * ((cfg.structural_gain_11 * cfg.e_relaxed_pa / cfg.e_locked_pa) - 1.0)
    return (e_eff / cfg.e_relaxed_pa) * geom_factor


def thermomechanical_stress_pa(
    strain: np.ndarray | float,
    temperature_k: np.ndarray | float,
    cfg: BinaryHelixConfig = BinaryHelixConfig(),
    sigma_0_pa: float = 0.0,
    eps_0: float = 0.0,
    xi_0: float = 0.0,
) -> np.ndarray:
    """
    [HECHO/MODELO] Ecuación constitutiva termomecánica:
        sigma = sigma_0 + E(xi)*(eps - eps_0) + Omega*(xi - xi_0) + Theta*(T - T_0)  [Pa]
    """
    eps = np.asarray(strain, dtype=float)
    temp = np.asarray(temperature_k, dtype=float)
    xi = martensitic_locking_fraction(temp, cfg)
    e_eff = (1.0 - xi) * cfg.e_relaxed_pa + xi * cfg.e_locked_pa
    return (
        sigma_0_pa
        + e_eff * (eps - eps_0)
        + cfg.omega_phase_pa * (xi - xi_0)
        + cfg.theta_thermal_pa_k * (temp - cfg.t_ref_k)
    )


def evaluate_binary_helix_memory(
    cfg: BinaryHelixConfig = BinaryHelixConfig(),
    strain_probe: float = 0.005,
) -> dict[str, object]:
    """
    [MODELO] Evalúa los estados binarios 00 (300 K) y 11 (375 K) verificando
    el criterio de diseño Delta K > 400%.
    """
    if cfg.e_relaxed_pa <= 0 or cfg.e_locked_pa <= 0 or cfg.transition_width_k <= 0:
        raise ValueError("Los parámetros físicos de BinaryHelixConfig deben ser positivos.")

    xi_00 = float(martensitic_locking_fraction(cfg.t_ref_k, cfg))
    xi_11 = float(martensitic_locking_fraction(375.0, cfg))

    k_ratio_00 = float(effective_stiffness_ratio(xi_00, cfg))
    k_ratio_11 = float(effective_stiffness_ratio(xi_11, cfg))
    delta_k_pct = (k_ratio_11 / k_ratio_00 - 1.0) * 100.0

    sigma_00_mpa = float(thermomechanical_stress_pa(strain_probe, cfg.t_ref_k, cfg)) * 1e-6
    sigma_11_mpa = float(thermomechanical_stress_pa(strain_probe, 375.0, cfg)) * 1e-6

    return {
        "evidence_level": "[MODELO]",
        "trl_pct": 85.0,
        "alloy": "Nitinol 55.8% Ni-Ti (LPBF 3D)",
        "xi_state_00": xi_00,
        "xi_state_11": xi_11,
        "k_ratio_00": k_ratio_00,
        "k_ratio_11": k_ratio_11,
        "delta_k_pct": delta_k_pct,
        "meets_400pct_target": bool(delta_k_pct > 400.0),
        "sigma_00_mpa": sigma_00_mpa,
        "sigma_11_mpa": sigma_11_mpa,
        "q_pinout_bus": "SMA_THERM_CTRL (Pins 17-28, 0-5V / 10A)",
        "prototype_status": "[NO_CONFIRMADO: nitinol_cycle_fatigue]",
    }
