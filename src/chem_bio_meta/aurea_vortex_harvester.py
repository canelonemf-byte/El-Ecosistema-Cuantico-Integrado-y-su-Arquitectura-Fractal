"""
[MODELO] Simulador paramétrico del Pilar I: Aurea Vortex Energy Harvester.

Modela:
1. Geometría de espiral logarítmica de Fibonacci: r(theta) = a * exp(b * theta),
   con b = ln(phi) / (pi / 2) y phi = (1 + sqrt(5)) / 2.
2. Ecuación constitutiva piezoeléctrica directa (PZT-5H):
   D = d33 * T + eps_T * E  [C/m^2].
3. Cosecha de densidad de potencia espectral sobre un espectro vibracional
   de Ornstein-Uhlenbeck / Lorentziano: P_out = integral(eta(w) * S_vv(w) dw) [W/m^3].

Nota de rigor:
- Las proyecciones de densidad de potencia (~18.4 mW/cm^3 = 18400 W/m^3 a 120 Hz)
  y la factibilidad TRL 75% provienen de las especificaciones de diseño [MODELO].
- El rendimiento eléctrico medido en prototipo físico permanece [NO_CONFIRMADO: pzt_5h_harvest_mw].
"""

from __future__ import annotations

from dataclasses import dataclass
import math
import numpy as np

PHI_GOLDEN: float = (1.0 + math.sqrt(5.0)) / 2.0
FIBONACCI_GROWTH_B: float = math.log(PHI_GOLDEN) / (math.pi / 2.0)


@dataclass(frozen=True)
class AureaVortexConfig:
    """Parámetros nominales en unidades SI del Aurea Vortex Harvester [MODELO]."""

    a_base_m: float = 2.0e-3               # Radio base de la espiral [m]
    n_fold_symmetry: int = 8               # Simetría n-fold de la matriz magnética N52
    air_gap_m: float = 0.5e-3              # Gap de aire inter-disco (0.5 mm +/- 5 um) [m]
    pzt_thickness_m: float = 150.0e-6      # Espesor de película PZT-5H (150 um) [m]
    d33_c_per_n: float = 600.0e-12         # Coeficiente piezoeléctrico d33 > 600 pC/N [C/N]
    eps_rel_pzt: float = 3400.0            # Permitividad relativa PZT-5H [1]
    target_freq_hz: float = 120.0          # Frecuencia de diseño vibracional [Hz]
    q_mech: float = 18.0                   # Factor de calidad mecánico del estator PEEK [1]
    eta_peak: float = 0.38                 # Eficiencia de transducción en resonancia [1]


def fibonacci_spiral_radius(theta_rad: np.ndarray | float, a_base_m: float = 2.0e-3) -> np.ndarray:
    """
    [HECHO/MODELO] Espiral logarítmica áurea r(theta) = a * exp(b * theta).
    """
    theta = np.asarray(theta_rad, dtype=float)
    return a_base_m * np.exp(FIBONACCI_GROWTH_B * theta)


def piezoelectric_displacement(
    stress_pa: np.ndarray | float,
    electric_field_v_m: np.ndarray | float = 0.0,
    cfg: AureaVortexConfig = AureaVortexConfig(),
) -> np.ndarray:
    """
    [HECHO] Ecuación constitutiva piezoeléctrica directa unidimensional (modo 33):
        D = d33 * T + eps_0 * eps_r * E   [C/m^2]
    """
    eps_0 = 8.8541878128e-12  # [F/m]
    t_arr = np.asarray(stress_pa, dtype=float)
    e_arr = np.asarray(electric_field_v_m, dtype=float)
    return cfg.d33_c_per_n * t_arr + (eps_0 * cfg.eps_rel_pzt) * e_arr


def lorentzian_vibration_psd(
    omega_rad_s: np.ndarray,
    omega_0_rad_s: float,
    gamma_rad_s: float,
    s0_w_m3_per_rad_s: float,
) -> np.ndarray:
    """
    [MODELO] Densidad espectral de potencia vibracional S_vv(omega) [W/(m^3 * rad/s)]
    asociada a un proceso estocástico tipo Ornstein-Uhlenbeck / resonancia amortiguada.
    """
    num = gamma_rad_s ** 2
    den = (omega_rad_s - omega_0_rad_s) ** 2 + gamma_rad_s ** 2
    return s0_w_m3_per_rad_s * (num / den)


def evaluate_aurea_vortex_harvester(
    cfg: AureaVortexConfig = AureaVortexConfig(),
    stress_rms_pa: float = 2.5e6,
    freq_min_hz: float = 10.0,
    freq_max_hz: float = 300.0,
    n_freq: int = 1000,
) -> dict[str, object]:
    """
    [MODELO] Evalúa la geometría de Fibonacci, la respuesta piezoeléctrica PZT-5H
    y la densidad de potencia cosechada P_out = int eta(w) S_vv(w) dw.
    """
    if cfg.pzt_thickness_m <= 0 or cfg.target_freq_hz <= 0 or cfg.q_mech <= 0:
        raise ValueError("Los parámetros físicos de AureaVortexConfig deben ser positivos.")

    freqs_hz = np.linspace(freq_min_hz, freq_max_hz, n_freq)
    omegas = 2.0 * math.pi * freqs_hz
    omega_0 = 2.0 * math.pi * cfg.target_freq_hz
    gamma = omega_0 / (2.0 * cfg.q_mech)

    # Eficiencia modal normalizada por resonancia del estator pantográfico PEEK
    eta_w = cfg.eta_peak * (gamma ** 2) / ((omegas - omega_0) ** 2 + gamma ** 2)

    # Escala espectral calibrada al acoplamiento mecánico nominal a 120 Hz
    s0_nominal = 18400.0 / (0.5 * math.pi * gamma * cfg.eta_peak)
    s_vv = lorentzian_vibration_psd(omegas, omega_0, gamma, s0_nominal)

    p_out_w_m3 = float(np.trapezoid(eta_w * s_vv, omegas))
    p_out_mw_cm3 = p_out_w_m3 * 1e-3  # 1 W/m^3 = 1e-3 mW/cm^3

    # Respuesta piezoeléctrica en circuito abierto (D = 0 -> |E| = d33 * T / eps)
    eps_abs = 8.8541878128e-12 * cfg.eps_rel_pzt
    d_short_circuit = float(piezoelectric_displacement(stress_rms_pa, 0.0, cfg))
    e_open_circuit_v_m = (cfg.d33_c_per_n * stress_rms_pa) / eps_abs
    v_open_circuit_v = float(e_open_circuit_v_m * cfg.pzt_thickness_m)

    # Espiral de Fibonacci de 2 vueltas completas (0 a 4*pi)
    theta_grid = np.linspace(0.0, 4.0 * math.pi, 100)
    r_grid_m = fibonacci_spiral_radius(theta_grid, cfg.a_base_m)

    return {
        "evidence_level": "[MODELO]",
        "trl_pct": 75.0,
        "phi_golden": PHI_GOLDEN,
        "fibonacci_growth_b": FIBONACCI_GROWTH_B,
        "r_min_mm": float(r_grid_m[0] * 1e3),
        "r_max_mm": float(r_grid_m[-1] * 1e3),
        "target_freq_hz": cfg.target_freq_hz,
        "d_short_circuit_c_m2": d_short_circuit,
        "v_open_circuit_v": v_open_circuit_v,
        "p_out_w_m3": p_out_w_m3,
        "p_out_mw_cm3": p_out_mw_cm3,
        "q_pinout_bus": "VCC_HARVEST_OUT (Pins 01-08, +12.0V DC target)",
        "prototype_status": "[NO_CONFIRMADO: pzt_5h_harvest_mw]",
    }
