"""
[MODELO] Modelo físico del CymaQuantum Resonator (Efecto Purcell Inverso)
y auditoría de separación de escalas macro-acústica (mm / kHz) vs.
nanofotónica (nm / THz) y compatibilidad de sustrato SOI.
"""

from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class CymaQuantumGeometry:
    r_ext_mm: float = 140.0
    r_int_mm: float = 110.0
    notch_width_mm: float = 2.5
    notch_depth_mm: float = 1.0
    array_pitch_mm: float = 4.2
    sound_speed_m_s: float = 5000.0  # Velocidad acústica típica en sólido/alúmina/silicio


@dataclass(frozen=True)
class NanophotonicCoreConfig:
    lambda_nm: float = 1550.0
    n_eff: float = 2.2
    q_factor: float = 1.52e5  # [HECHO] Microdiscos Bi:YIG a 1550 nm (arXiv:2609.22841)
    v_mode_in_lambda_n3: float = 200.0
    geom_factor: float = 1.0
    substrate: str = "SOI"


def purcell_factor(cfg: NanophotonicCoreConfig) -> float:
    """
    [MODELO] Factor de Purcell F_P = (3 / 4*pi^2) * (Q / V_norm) * geom_factor,
    donde V_norm = V_eff / (lambda / n)^3.
    """
    if cfg.q_factor <= 0.0 or cfg.v_mode_in_lambda_n3 <= 0.0:
        raise ValueError("Q y V_eff normalizado deben ser positivos.")
    return (3.0 / (4.0 * math.pi ** 2)) * (cfg.q_factor / cfg.v_mode_in_lambda_n3) * cfg.geom_factor


def inverse_purcell_suppression(fp_off_resonance: float, gamma_0_hz: float = 1.0e9) -> dict[str, float]:
    """
    [MODELO] Calcula la tasa de emisión espontánea suprimida gamma_em = F_P * gamma_0
    cuando F_P << 1 fuera de resonancia.
    """
    if fp_off_resonance < 0.0:
        raise ValueError("fp_off_resonance no puede ser negativo.")
    gamma_em = fp_off_resonance * gamma_0_hz
    coherence_gain = (1.0 / fp_off_resonance) if fp_off_resonance > 0.0 else float("inf")
    return {
        "fp_off_resonance": float(fp_off_resonance),
        "gamma_em_hz": float(gamma_em),
        "coherence_enhancement_factor": float(coherence_gain),
    }


def audit_cymaquantum_multiscale_consistency(
    geom: CymaQuantumGeometry = CymaQuantumGeometry(),
    core: NanophotonicCoreConfig = NanophotonicCoreConfig(),
) -> dict[str, object]:
    """
    [MODELO] Separa explícitamente el régimen macro-acústico (mm -> kHz/MHz)
    del régimen nanofotónico (nm -> THz) y comprueba compatibilidad SOI.
    """
    pitch_m = geom.array_pitch_mm * 1e-3
    # Frecuencia central de Bragg acústica: f_Bragg = v_s / (2 * a)
    f_acoustic_bragg_hz = geom.sound_speed_m_s / (2.0 * pitch_m)

    # Chequeo de absorción interbanda en silicio (bandgap ~1.12 eV -> ~1107 nm)
    silicon_absorbs_probe = core.substrate.upper() == "SOI" and core.lambda_nm < 1100.0
    fp_on = purcell_factor(core)

    warnings: list[str] = [
        "Separación de escalas: las muescas de 4.2 mm bloquean ondas acústicas (kHz-MHz), "
        "no fonones/fotones de 5-15 THz."
    ]
    if silicon_absorbs_probe:
        warnings.append(
            f"Sustrato {core.substrate} absorbe radiación a {core.lambda_nm:.0f} nm (< 1100 nm); "
            "se requiere ventana suspendida/III-V directa o migrar a 1550 nm."
        )

    return {
        "evidence_level": "[MODELO]",
        "macro_acoustic_bragg_hz": float(f_acoustic_bragg_hz),
        "macro_acoustic_bragg_khz": float(f_acoustic_bragg_hz / 1e3),
        "nanophotonic_lambda_nm": float(core.lambda_nm),
        "purcell_on_resonance": float(fp_on),
        "silicon_interband_absorption_risk": silicon_absorbs_probe,
        "warnings": warnings,
        "unconfirmed_hardware_metrics": "[NO_CONFIRMADO: aislamiento_45dB, q_factor_cymaquantum_real]",
    }
