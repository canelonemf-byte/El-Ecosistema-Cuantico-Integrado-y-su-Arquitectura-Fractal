r"""
[MODELO] Acoplamiento de señal BLS y detección inductiva en microondas para el Proyecto 1
(Sensor Cuántico de Magnones con ODLRO en Bi:YIG a temperatura ambiente).

Referencias experimentales base [HECHO]:
- Película Bi:YIG (20 nm sobre sGGG): mu_0*H_a = 0.167 T, mu_0*M_s = 0.175 T [hal-04700318].
- Corriente crítica dc de condensación BEC por corriente de espín: I_C = 1.3e-3 A (1.3 mA).
- Láser de sonda BLS: lambda_0 = 532e-9 m, potencia incidente P_probe = 1.0e-4 W (0.1 mW).
- Frecuencia pico térmico BLS (mu_0*H_0 = 0.100 T): f_0 = 2.9e9 Hz; modo PSW = 39e9 Hz.
- Parámetros de acoplamiento inductivo microondas y eficiencia BLS absoluta:
  [NO_CONFIRMADO: \eta_{\text{BLS}}, \kappa_{\text{mw}}] (modelado paramétrico en SI).
"""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np

from src.chem_bio_meta.coupled_models import snr_db_logarithmic

I_CRIT_BEC_A = 1.3e-3        # [HECHO] Corriente crítica dc BEC en Bi:YIG [A]
P_PROBE_BLS_W = 1.0e-4       # [HECHO] Potencia láser de sonda BLS (0.1 mW) [W]
F_BIYIG_LOW_HZ = 2.9e9       # [HECHO] Frecuencia pico BLS baja energía (100 mT) [Hz]
F_BIYIG_PSW_HZ = 39.0e9      # [HECHO] Frecuencia modo PSW de alta energía [Hz]
TAU_ONSET_BEC_S = 125.0e-9   # [HECHO] Tiempo característico saturación BEC (100-150 ns) [s]


@dataclass(frozen=True)
class BLSMicrowaveCouplingConfig:
    i_crit_a: float = I_CRIT_BEC_A           # [HECHO] [A]
    p_probe_w: float = P_PROBE_BLS_W         # [HECHO] [W]
    f_bec_hz: float = F_BIYIG_LOW_HZ         # [HECHO] [Hz]
    bls_efficiency_base: float = 1.0e-9      # [NO_CONFIRMADO: \eta_{\text{BLS}}] [1]
    bec_gain_factor: float = 25.0            # [MODELO] Amplificación de pico BEC >1 orden de magnitud [1]
    mw_coupling_w_per_w: float = 1.0e-3      # [NO_CONFIRMADO: \kappa_{\text{mw}}] [1]
    p_thermal_noise_w: float = 1.0e-15       # [NO_CONFIRMADO: P_{\text{th}}] [W]
    p_laser_residual_w: float = 1.0e-16      # [MODELO] Con contraste tándem > 1e10 [W]
    p_mech_noise_w: float = 2.0e-16          # [NO_CONFIRMADO: P_{\text{mec}}] [W]


def normalized_chemical_potential_ratio(
    current_a: np.ndarray | float,
    i_crit_a: float = I_CRIT_BEC_A,
) -> np.ndarray:
    """
    [MODELO] Razón normalizada del potencial químico mu(I) / (h * f_min) [adimensional]:
    crece monótonamente hasta I = I_C y satura en 1.0 para I >= I_C, reproduciendo
    la transición BEC impulsada por corriente de espín.
    """
    i_arr = np.asarray(current_a, dtype=float)
    if np.any(i_arr < 0.0) or i_crit_a <= 0.0:
        raise ValueError("La corriente dc [A] debe ser >= 0 e I_C > 0.")
    ratio = i_arr / i_crit_a
    # Perfil subcrítico suave que alcanza 1.0 en I = I_C y satura
    sub = np.sin(0.5 * np.pi * np.minimum(ratio, 1.0))
    return np.where(ratio >= 1.0, 1.0, sub)


def bls_scattered_power_w(
    current_a: np.ndarray | float,
    cfg: BLSMicrowaveCouplingConfig = BLSMicrowaveCouplingConfig(),
) -> dict[str, np.ndarray]:
    """
    [MODELO] Estima la potencia óptica dispersada en BLS [W] para el estado fundamental
    (f_min) y el modo PSW de alta energía (39 GHz) frente a la corriente dc I [A].
    - Para I < I_C: tanto f_min como PSW crecen con la población térmica bombeada.
    - Para I >= I_C: el modo PSW satura mientras el pico BEC crece >1 orden de magnitud.
    """
    i_arr = np.asarray(current_a, dtype=float)
    if np.any(i_arr < 0.0):
        raise ValueError("La corriente dc en [A] debe ser >= 0.")

    x = i_arr / cfg.i_crit_a
    p_base = cfg.p_probe_w * cfg.bls_efficiency_base

    # Población de alta energía (PSW): satura al alcanzar el umbral I_C
    psw_norm = 1.0 + 1.8 * np.tanh(1.5 * x)
    p_psw_w = p_base * psw_norm

    # Población en el estado mínimo (f_min): crecimiento exponencial controlado sobre I_C
    excess = np.maximum(x - 1.0, 0.0)
    bec_norm = 1.0 + 1.5 * np.minimum(x, 1.0) + cfg.bec_gain_factor * (1.0 - np.exp(-3.2 * excess))
    p_bec_w = p_base * bec_norm

    return {
        "current_a": i_arr,
        "p_bec_w": p_bec_w,
        "p_psw_w": p_psw_w,
        "bec_to_psw_ratio": p_bec_w / p_psw_w,
    }


def microwave_inductive_coupling_w(
    p_bec_w: np.ndarray | float,
    cfg: BLSMicrowaveCouplingConfig = BLSMicrowaveCouplingConfig(),
) -> np.ndarray:
    """
    [MODELO] Potencia eléctrica acoplada por inducción en microondas [W] a partir
    de la coherencia del condensado de magnones, acotada por kappa_mw.
    """
    p_arr = np.asarray(p_bec_w, dtype=float)
    if np.any(p_arr < 0.0) or cfg.mw_coupling_w_per_w < 0.0:
        raise ValueError("Las potencias y el factor de acoplamiento deben ser >= 0.")
    return cfg.mw_coupling_w_per_w * p_arr


def run_spin_current_bls_sweep(
    cfg: BLSMicrowaveCouplingConfig = BLSMicrowaveCouplingConfig(),
) -> dict[str, np.ndarray]:
    """
    [MODELO] Ejecuta barrido de corriente dc I en [0, 2.0 mA] (rango experimental Bi:YIG),
    calculando potencia BLS, potencial químico normalizado, potencia inductiva en
    microondas [W] y SNR en dB.
    """
    currents_a = np.linspace(0.0, 2.0e-3, 101)
    bls = bls_scattered_power_w(currents_a, cfg)
    mu_norm = normalized_chemical_potential_ratio(currents_a, cfg.i_crit_a)
    p_mw_w = microwave_inductive_coupling_w(bls["p_bec_w"], cfg)

    snr_bls_db = np.array([
        snr_db_logarithmic(
            p_signal_w=float(p_sig),
            p_thermal_w=cfg.p_thermal_noise_w,
            p_laser_w=cfg.p_laser_residual_w,
            p_mech_w=cfg.p_mech_noise_w,
        )
        for p_sig in bls["p_bec_w"]
    ])

    return {
        "currents_ma": currents_a * 1e3,
        "mu_norm": mu_norm,
        "p_bec_w": bls["p_bec_w"],
        "p_psw_w": bls["p_psw_w"],
        "p_mw_w": p_mw_w,
        "snr_bls_db": snr_bls_db,
    }
