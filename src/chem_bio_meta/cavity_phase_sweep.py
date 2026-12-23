r"""
[MODELO] Barrido paramétrico de susceptibilidad compleja y sensibilidad de fase
en cavidad Fabry-Perot para YIG (1.9 GHz) y Bi:YIG (2.9 GHz), incluyendo análisis
de margen frente a ruido térmico y deriva piezoeléctrica para F en [1000, 10000].

Referencias experimentales base [HECHO]:
- YIG BEC: f_0 = 1.9 GHz (H_0 = 0.64 kOe, lambda_0 = 532 nm) [PMC7125083].
- Bi:YIG: f_0 = 2.9 GHz (mu_0*H_0 = 100 mT, lambda_0 = 532 nm) [hal-04700318].
- Cavidad Fabry-Perot: F > 1000, L_cav in [10 um, 100 um], Delta_phi_min >= 1e-4 rad.
- Modulación Floquet Delta_mu / mu_0: [NO_CONFIRMADO: \Delta\mu] (exploración paramétrica).
"""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np

from src.chem_bio_meta.coupled_models import complex_susceptibility

F_YIG_BEC_HZ = 1.9e9       # [HECHO] Frecuencia BEC en YIG (0.64 kOe) [Hz]
F_BIYIG_PEAK_HZ = 2.9e9    # [HECHO] Pico térmico BLS en Bi:YIG (100 mT) [Hz]
LAMBDA_PROBE_M = 532e-9    # [HECHO] Longitud de onda láser de sonda [m]
PHASE_THRESHOLD_RAD = 1e-4 # [MODELO] Sensibilidad mínima Lock-in [rad]


@dataclass(frozen=True)
class FabryPerotSweepConfig:
    finesse: float = 1000.0             # [HECHO] Finura F > 1000 [adimensional]
    lambda_probe_m: float = LAMBDA_PROBE_M
    eps_rel: float = 15.0               # [NO_CONFIRMADO: \varepsilon_r]
    alpha_gilbert: float = 1e-5         # [HECHO] Amortiguamiento Bi:YIG [adimensional]


def fabry_perot_phase_shift_rad(
    delta_mu_ratio: np.ndarray | float,
    cavity_length_m: np.ndarray | float,
    cfg: FabryPerotSweepConfig = FabryPerotSweepConfig(),
) -> np.ndarray:
    """
    [MODELO] Estima el desplazamiento de fase acumulado en cavidad Fabry-Perot [rad]:
    Delta_phi ~ (2 * F / pi) * (2 * pi * L_cav / lambda_0) * Delta_n_eff,
    con Delta_n_eff ~ 0.5 * sqrt(eps_rel) * (Delta_mu / mu_0) para |Delta_mu/mu_0| << 1.
    """
    ratio = np.asarray(delta_mu_ratio, dtype=float)
    length = np.asarray(cavity_length_m, dtype=float)
    if np.any(ratio < 0.0) or np.any(length <= 0.0) or cfg.finesse <= 0.0:
        raise ValueError("Finura, longitud de cavidad y razón de modulación deben ser válidas.")
    delta_n_eff = 0.5 * np.sqrt(cfg.eps_rel) * ratio
    cavity_gain = (2.0 * cfg.finesse) / np.pi
    single_pass_rad = (2.0 * np.pi * length / cfg.lambda_probe_m) * delta_n_eff
    return cavity_gain * single_pass_rad


def minimum_detectable_modulation_ratio(
    cavity_length_m: float,
    target_phase_rad: float = PHASE_THRESHOLD_RAD,
    cfg: FabryPerotSweepConfig = FabryPerotSweepConfig(),
) -> float:
    """
    [MODELO] Razón mínima (Delta_mu / mu_0) requerida para alcanzar target_phase_rad.
    """
    if cavity_length_m <= 0.0 or target_phase_rad <= 0.0:
        raise ValueError("cavity_length_m y target_phase_rad deben ser > 0.")
    unit_gain_rad = float(fabry_perot_phase_shift_rad(1.0, cavity_length_m, cfg))
    return target_phase_rad / unit_gain_rad


def cavity_fwhm_displacement_m(
    finesse: np.ndarray | float,
    lambda_probe_m: float = LAMBDA_PROBE_M,
) -> np.ndarray:
    """
    [HECHO] Ancho de banda mecánico (FWHM en desplazamiento) de la resonancia Fabry-Perot [m]:
    Delta_L_FWHM = lambda_0 / (2 * F).
    """
    f_arr = np.asarray(finesse, dtype=float)
    if np.any(f_arr <= 0.0) or lambda_probe_m <= 0.0:
        raise ValueError("Finura y lambda_probe_m deben ser > 0.")
    return lambda_probe_m / (2.0 * f_arr)


def finesse_stability_margin_sweep(
    finesse_values: np.ndarray,
    cavity_length_m: float = 50e-6,
    delta_mu_ratio: float = 1e-8,
    residual_length_jitter_m: float = 1e-12,
    lockin_floor_rad: float = PHASE_THRESHOLD_RAD,
    eps_rel: float = 15.0,
    lambda_probe_m: float = LAMBDA_PROBE_M,
) -> dict[str, np.ndarray]:
    """
    [MODELO] Evalúa el compromiso al escalar finura F en [1000, 10000]:
    - Señal acumulada: Delta_phi_sig(F) [rad].
    - Ruido de fase por deriva térmica/piezoeléctrica residual:
      sigma_cav(F) = (4 * F / lambda_0) * delta_L_rms [rad].
    - Margen SNR lineal y en dB frente a sqrt(lockin_floor^2 + sigma_cav^2).
    - Tolerancia de bloqueo FWHM: lambda_0 / (2 * F) [m].
    """
    f_arr = np.asarray(finesse_values, dtype=float)
    if np.any(f_arr <= 0.0) or residual_length_jitter_m < 0.0 or lockin_floor_rad <= 0.0:
        raise ValueError("Parámetros de finura y ruido deben ser válidos en SI.")

    delta_n_eff = 0.5 * np.sqrt(eps_rel) * delta_mu_ratio
    signal_rad = (4.0 * f_arr * cavity_length_m / lambda_probe_m) * delta_n_eff
    cavity_drift_rad = (4.0 * f_arr / lambda_probe_m) * residual_length_jitter_m
    total_noise_rad = np.sqrt(lockin_floor_rad ** 2 + cavity_drift_rad ** 2)
    snr_linear = signal_rad / total_noise_rad
    snr_db = 20.0 * np.log10(np.maximum(snr_linear, 1e-30))
    fwhm_pm = cavity_fwhm_displacement_m(f_arr, lambda_probe_m) * 1e12

    return {
        "finesse": f_arr,
        "signal_rad": signal_rad,
        "cavity_drift_rad": cavity_drift_rad,
        "total_noise_rad": total_noise_rad,
        "snr_linear": snr_linear,
        "snr_db": snr_db,
        "fwhm_pm": fwhm_pm,
    }


def run_frequency_and_cavity_sweep(
    cfg: FabryPerotSweepConfig = FabryPerotSweepConfig(),
) -> dict[str, np.ndarray | float]:
    """
    [MODELO] Ejecuta barrido espectral alrededor de 1.9 GHz (YIG) y 2.9 GHz (Bi:YIG)
    y barrido de longitud de cavidad L_cav en [10 um, 100 um].
    """
    freqs_hz = np.linspace(1.7e9, 3.1e9, 1401)
    omega = 2.0 * np.pi * freqs_hz

    chi_yig = complex_susceptibility(
        omega_rad_s=omega,
        omega_0_rad_s=2.0 * np.pi * F_YIG_BEC_HZ,
        alpha_gilbert=cfg.alpha_gilbert,
    )
    chi_biyig = complex_susceptibility(
        omega_rad_s=omega,
        omega_0_rad_s=2.0 * np.pi * F_BIYIG_PEAK_HZ,
        alpha_gilbert=cfg.alpha_gilbert,
    )

    lengths_m = np.linspace(10e-6, 100e-6, 50)
    mod_ratios = (1e-10, 1e-9, 1e-8)  # [SIMULACION_ILUSTRATIVA]
    phase_curves = {
        r: fabry_perot_phase_shift_rad(r, lengths_m, cfg) for r in mod_ratios
    }

    return {
        "freqs_ghz": freqs_hz / 1e9,
        "abs_chi_yig": np.abs(chi_yig),
        "abs_chi_biyig": np.abs(chi_biyig),
        "lengths_um": lengths_m * 1e6,
        "phase_curves": phase_curves,
        "min_ratio_10um": minimum_detectable_modulation_ratio(10e-6, PHASE_THRESHOLD_RAD, cfg),
        "min_ratio_100um": minimum_detectable_modulation_ratio(100e-6, PHASE_THRESHOLD_RAD, cfg),
    }


def lab_stability_requirements(
    target_jitter_m: float = 100e-15,
    spacer_length_m: float = 10e-3,
    alpha_th_k_inv: float = 1.2e-6,
    piezo_gain_m_v: float = 10e-9,
    finesse: float = 1000.0,
    lambda_probe_m: float = LAMBDA_PROBE_M,
) -> dict[str, float]:
    """
    [MODELO] Calcula requisitos de ingeniería de laboratorio para no superar
    target_jitter_m [m] (p. ej., 100 fm rms en banda Lock-in):
    - Estabilidad térmica máxima en banda: Delta_T_max = delta_L / (alpha_th * L_sp) [K].
    - Ruido de tensión máximo en driver piezoeléctrico: V_noise_max = delta_L / d_piezo [V].
    - Ventana de bloqueo FWHM = lambda_0 / (2 * F) [m] y paso máximo recomendado (5% FWHM).
    """
    if (
        target_jitter_m <= 0.0
        or spacer_length_m <= 0.0
        or alpha_th_k_inv <= 0.0
        or piezo_gain_m_v <= 0.0
        or finesse <= 0.0
    ):
        raise ValueError("Todos los parámetros de estabilidad deben ser > 0 en unidades SI.")

    delta_t_max_k = target_jitter_m / (alpha_th_k_inv * spacer_length_m)
    piezo_v_noise_max_v = target_jitter_m / piezo_gain_m_v
    fwhm_m = float(cavity_fwhm_displacement_m(finesse, lambda_probe_m))
    return {
        "target_jitter_m": target_jitter_m,
        "delta_t_max_k": delta_t_max_k,
        "piezo_v_noise_max_v": piezo_v_noise_max_v,
        "fwhm_m": fwhm_m,
        "recommended_step_m": 0.05 * fwhm_m,
    }


def bls_and_cavity_coupled_noise_budget(
    finesse_values: np.ndarray,
    delta_t_band_k: float = 2e-4,
    spacer_length_m: float = 10e-3,
    alpha_th_k_inv: float = 3.0e-8,
    p_signal_bls_w: float = 1e-6,
    p_thermal_bls_w: float = 1e-9,
    p_laser_raw_w: float = 1e-4,
    bls_contrast: float = 1e10,
    eom_suppression_db: float = 20.0,
    cavity_length_m: float = 50e-6,
    delta_mu_ratio: float = 1e-8,
    eps_rel: float = 15.0,
    lockin_floor_rad: float = PHASE_THRESHOLD_RAD,
    lambda_probe_m: float = LAMBDA_PROBE_M,
) -> dict[str, np.ndarray | float]:
    """
    [MODELO] Modela el acoplamiento entre:
    - Proyecto 1 (BLS tándem de contraste > 10^10 + EOM):
      P_laser_residual = P_laser_raw / (bls_contrast * 10^(eom_suppression_db / 10)) [W].
    - Proyecto 2 (Cavidad Fabry-Perot con espaciador termico alpha_th * L_sp * Delta_T):
      delta_L_th = alpha_th * L_sp * delta_t_band_k [m],
      penalizando la SNR combinada al escalar la finura F.
    """
    if bls_contrast <= 0.0 or delta_t_band_k < 0.0 or spacer_length_m <= 0.0 or alpha_th_k_inv <= 0.0:
        raise ValueError("Parametros de contraste BLS y deriva termica deben ser validos en SI.")

    eom_factor = 10.0 ** (eom_suppression_db / 10.0)
    p_laser_res_w = p_laser_raw_w / (bls_contrast * eom_factor)
    bls_base_snr_linear = p_signal_bls_w / (p_thermal_bls_w + p_laser_res_w)
    bls_base_snr_db = float(10.0 * np.log10(bls_base_snr_linear))

    delta_l_th_m = alpha_th_k_inv * spacer_length_m * delta_t_band_k
    cav = finesse_stability_margin_sweep(
        finesse_values=finesse_values,
        cavity_length_m=cavity_length_m,
        delta_mu_ratio=delta_mu_ratio,
        eps_rel=eps_rel,
        residual_length_jitter_m=delta_l_th_m,
        lockin_floor_rad=lockin_floor_rad,
        lambda_probe_m=lambda_probe_m,
    )

    # Acoplamiento en cuadratura de ruido relativo (1/SNR_tot^2 = 1/SNR_BLS^2 + 1/SNR_cav^2)
    inv_snr2 = (1.0 / (bls_base_snr_linear ** 2)) + (1.0 / (np.maximum(cav["snr_linear"], 1e-30) ** 2))
    combined_snr_linear = 1.0 / np.sqrt(inv_snr2)
    combined_snr_db = 20.0 * np.log10(np.maximum(combined_snr_linear, 1e-30))

    return {
        "finesse": cav["finesse"],
        "delta_l_th_m": delta_l_th_m,
        "p_laser_residual_w": p_laser_res_w,
        "bls_base_snr_db": bls_base_snr_db,
        "cavity_snr_db": cav["snr_db"],
        "combined_snr_db": combined_snr_db,
        "fwhm_pm": cav["fwhm_pm"],
    }


MOUNT_MATERIALS_ALPHA_K_INV: dict[str, float] = {
    "ULE/Zerodur": 3.0e-8,   # [MODELO] Vidrio de expansión ultra-baja [K^-1]
    "Invar-36": 1.2e-6,      # [MODELO] Aleación Ni-Fe de baja expansión [K^-1]
    "YIG/GGG": 9.0e-6,       # [MODELO] Sustrato/película granate [K^-1]
    "Aluminio": 2.3e-5,      # [MODELO] Montura metálica estándar [K^-1]
}


def minimum_mirror_reflectivity(
    finesse: float = 1000.0,
    roundtrip_loss: float = 0.0,
) -> float:
    """
    [HECHO]/[MODELO] Calcula la reflectividad mínima R por espejo para alcanzar
    una finura F = pi * sqrt(R_eff) / (1 - R_eff), con R_eff = R * (1 - roundtrip_loss).
    """
    if finesse <= 0.0 or not (0.0 <= roundtrip_loss < 1.0):
        raise ValueError("finesse debe ser > 0 y roundtrip_loss en [0, 1).")
    ratio = np.pi / float(finesse)
    r_eff = 1.0 + 0.5 * (ratio ** 2) - ratio * np.sqrt(1.0 + 0.25 * (ratio ** 2))
    r_mirror = r_eff / (1.0 - float(roundtrip_loss))
    if r_mirror > 1.0:
        raise ValueError("Las pérdidas por vuelta impiden alcanzar la finura solicitada.")
    return float(r_mirror)


def compare_mount_materials(
    materials: dict[str, float] | None = None,
    finesse_targets: tuple[tuple[float, float], ...] = ((1000.0, 100e-15), (10000.0, 10e-15)),
    spacer_length_m: float = 10e-3,
    piezo_gain_m_v: float = 10e-9,
    lambda_probe_m: float = LAMBDA_PROBE_M,
) -> list[dict[str, float | str]]:
    """
    [MODELO] Evalúa requisitos de estabilidad térmica y piezoeléctrica para distintos
    materiales de montura (p. ej. ULE/Zerodur vs. Invar-36) y pares (F, jitter_rms).
    """
    mats = materials if materials is not None else MOUNT_MATERIALS_ALPHA_K_INV
    rows: list[dict[str, float | str]] = []
    for mat_name, alpha in mats.items():
        for finesse, jitter_m in finesse_targets:
            req = lab_stability_requirements(
                target_jitter_m=jitter_m,
                spacer_length_m=spacer_length_m,
                alpha_th_k_inv=alpha,
                piezo_gain_m_v=piezo_gain_m_v,
                finesse=finesse,
                lambda_probe_m=lambda_probe_m,
            )
            rows.append(
                {
                    "material": mat_name,
                    "alpha_th_k_inv": float(alpha),
                    "finesse": float(finesse),
                    "r_mirror_min_ideal": minimum_mirror_reflectivity(finesse, roundtrip_loss=0.0),
                    **req,
                }
            )
    return rows


def biyig_thickness_loss_tradeoff(
    thickness_m: np.ndarray | float,
    alpha_opt_m_inv: float = 500.0,       # [NO_CONFIRMADO: alpha_opt_biyig_532nm]
    mirror_reflectivity: float = 0.9985,  # [MODELO] Reflectividad nominal de espejos
    fixed_roundtrip_loss: float = 0.0005, # [MODELO] Perdidas por dispersion/interfaz (0.05%)
    delta_mu_ratio: float = 1e-8,         # [NO_CONFIRMADO: \Delta\mu]
    eps_rel: float = 15.0,                # [NO_CONFIRMADO: \varepsilon_r]
    lambda_probe_m: float = LAMBDA_PROBE_M,
) -> dict[str, np.ndarray | float | None]:
    """
    [MODELO] Modela el compromiso entre espesor de pelicula de Bi:YIG/YIG (p. ej. 20 nm a 5.1 um)
    y perdidas opticas por absorcion a 532 nm dentro de la cavidad Fabry-Perot:
    - Perdida por absorcion en ida y vuelta: L_film = 1 - exp(-2 * alpha_opt * d_film).
    - Reflectividad efectiva por vuelta: R_eff = R * (1 - L_0) * exp(-2 * alpha_opt * d_film).
    - Finura efectiva: F_eff = pi * sqrt(R_eff) / (1 - R_eff).
    - Senal de fase acumulada: Delta_phi ~ (2 * F_eff / pi) * (2 * pi * d_film / lambda_0) * Delta_n_eff.
    """
    d_arr = np.atleast_1d(np.asarray(thickness_m, dtype=float))
    if np.any(d_arr <= 0.0) or alpha_opt_m_inv < 0.0 or not (0.0 < mirror_reflectivity < 1.0):
        raise ValueError("Espesor, absorcion y reflectividad deben ser validos en SI.")
    if not (0.0 <= fixed_roundtrip_loss < 1.0):
        raise ValueError("fixed_roundtrip_loss debe estar en [0, 1).")

    film_loss_rt = 1.0 - np.exp(-2.0 * alpha_opt_m_inv * d_arr)
    r_eff = mirror_reflectivity * (1.0 - fixed_roundtrip_loss) * np.exp(-2.0 * alpha_opt_m_inv * d_arr)
    f_eff = np.pi * np.sqrt(r_eff) / np.maximum(1.0 - r_eff, 1e-12)

    delta_n_eff = 0.5 * np.sqrt(eps_rel) * delta_mu_ratio
    phase_shift_rad = (2.0 * f_eff / np.pi) * (2.0 * np.pi * d_arr / lambda_probe_m) * delta_n_eff

    best_idx = int(np.argmax(phase_shift_rad))
    meets_f1000 = f_eff >= 1000.0
    if np.any(meets_f1000):
        valid_indices = np.where(meets_f1000)[0]
        best_f1000_idx = int(valid_indices[int(np.argmax(phase_shift_rad[valid_indices]))])
        optimal_d_f1000_m: float | None = float(d_arr[best_f1000_idx])
        optimal_phase_f1000_rad: float | None = float(phase_shift_rad[best_f1000_idx])
    else:
        optimal_d_f1000_m = None
        optimal_phase_f1000_rad = None

    return {
        "thickness_m": d_arr,
        "film_roundtrip_loss": film_loss_rt,
        "effective_finesse": f_eff,
        "phase_shift_rad": phase_shift_rad,
        "optimal_thickness_unconstrained_m": float(d_arr[best_idx]),
        "max_phase_unconstrained_rad": float(phase_shift_rad[best_idx]),
        "optimal_thickness_f1000_m": optimal_d_f1000_m,
        "max_phase_f1000_rad": optimal_phase_f1000_rad,
        "alpha_opt_status": "[NO_CONFIRMADO: alpha_opt_biyig_532nm]",
    }
