"""
[MODELO] Verificador de hojas de datos (CLI) para componentes de la cavidad Fabry-Perot
(espejos, espaciador térmico y actuador piezoeléctrico) del Proyecto 2.

Uso rápido:
    python -m src.bots.check_datasheet
    python -m src.bots.check_datasheet --material Invar-36 --driver-noise-uv 12 --mirror-r 99.85
    python -m src.bots.check_datasheet --alpha-th 3.0e-8 --spacer-length-mm 10 --piezo-gain-nm-v 10 --roundtrip-loss-pct 0.10
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.chem_bio_meta.cavity_phase_sweep import (  # noqa: E402
    MOUNT_MATERIALS_ALPHA_K_INV,
    compare_mount_materials,
    lab_stability_requirements,
    minimum_mirror_reflectivity,
)


def _normalize_reflectivity(value: float) -> float:
    """Acepta reflectividad en fracción (0..1) o porcentaje (1..100]."""
    r = value / 100.0 if value > 1.0 else value
    if not (0.0 < r <= 1.0):
        raise ValueError(f"Reflectividad fuera de rango válido: {value}")
    return float(r)


def evaluate_datasheet(
    *,
    alpha_th_k_inv: float = 3.0e-8,
    spacer_length_m: float = 10e-3,
    piezo_gain_m_v: float = 10e-9,
    driver_noise_v: float | None = 5.0e-6,
    piezo_step_m: float | None = None,
    mirror_reflectivity: float | None = None,
    roundtrip_loss: float = 0.001,
    finesse: float = 1000.0,
    target_jitter_m: float = 100e-15,
    lambda_probe_m: float = 532e-9,
) -> dict[str, object]:
    """
    [MODELO] Evalúa los requisitos de estabilidad térmica, eléctrica, mecánica y óptica
    frente a los parámetros de hoja de datos proporcionados en unidades SI.
    """
    req = lab_stability_requirements(
        target_jitter_m=target_jitter_m,
        spacer_length_m=spacer_length_m,
        alpha_th_k_inv=alpha_th_k_inv,
        piezo_gain_m_v=piezo_gain_m_v,
        finesse=finesse,
        lambda_probe_m=lambda_probe_m,
    )
    r_min = minimum_mirror_reflectivity(finesse=finesse, roundtrip_loss=roundtrip_loss)

    checks: dict[str, dict[str, object]] = {}
    all_pass = True

    if driver_noise_v is not None:
        if driver_noise_v < 0.0:
            raise ValueError("El ruido del driver debe ser >= 0 V rms.")
        ok_driver = driver_noise_v <= req["piezo_v_noise_max_v"]
        checks["driver_noise"] = {
            "measured_v_rms": float(driver_noise_v),
            "limit_v_rms": float(req["piezo_v_noise_max_v"]),
            "passed": bool(ok_driver),
        }
        all_pass = all_pass and ok_driver

    if piezo_step_m is not None:
        if piezo_step_m <= 0.0:
            raise ValueError("El paso del actuador piezoeléctrico debe ser > 0 m.")
        ok_step = piezo_step_m <= req["recommended_step_m"]
        checks["piezo_step"] = {
            "measured_m": float(piezo_step_m),
            "limit_m": float(req["recommended_step_m"]),
            "passed": bool(ok_step),
        }
        all_pass = all_pass and ok_step

    if mirror_reflectivity is not None:
        r_norm = _normalize_reflectivity(mirror_reflectivity)
        ok_mirror = r_norm >= r_min
        checks["mirror_reflectivity"] = {
            "measured_r": float(r_norm),
            "min_required_r": float(r_min),
            "passed": bool(ok_mirror),
        }
        all_pass = all_pass and ok_mirror

    return {
        "evidence_level": "[MODELO]",
        "inputs_si": {
            "alpha_th_k_inv": float(alpha_th_k_inv),
            "spacer_length_m": float(spacer_length_m),
            "piezo_gain_m_v": float(piezo_gain_m_v),
            "roundtrip_loss": float(roundtrip_loss),
            "finesse": float(finesse),
            "target_jitter_m": float(target_jitter_m),
            "lambda_probe_m": float(lambda_probe_m),
        },
        "requirements": {
            **req,
            "r_mirror_min": float(r_min),
        },
        "checks": checks,
        "overall_pass": bool(all_pass),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="check_datasheet",
        description=(
            "[MODELO] Verifica hojas de datos de espejos, espaciador y actuador piezoeléctrico "
            "para la cavidad Fabry-Pérot del Proyecto 2."
        ),
    )
    parser.add_argument(
        "--material",
        choices=sorted(MOUNT_MATERIALS_ALPHA_K_INV.keys()),
        default=None,
        help="Material de montura predefinido (sobrescrito si se indica --alpha-th).",
    )
    parser.add_argument(
        "--alpha-th",
        type=float,
        default=None,
        help="Coeficiente de dilatación térmica del espaciador [K^-1] (defecto: 3.0e-8).",
    )
    parser.add_argument(
        "--spacer-length-mm",
        type=float,
        default=10.0,
        help="Longitud física del espaciador [mm] (defecto: 10.0).",
    )
    parser.add_argument(
        "--piezo-gain-nm-v",
        type=float,
        default=10.0,
        help="Ganancia/sensibilidad del actuador piezoeléctrico [nm/V] (defecto: 10.0).",
    )
    parser.add_argument(
        "--driver-noise-uv",
        type=float,
        default=5.0,
        help="Ruido eléctrico en banda Lock-in del driver [uV rms] (defecto: 5.0).",
    )
    parser.add_argument(
        "--piezo-step-pm",
        type=float,
        default=None,
        help="Paso mínimo del actuador/DAC [pm] (opcional para validar <= 5%% FWHM).",
    )
    parser.add_argument(
        "--mirror-r",
        type=float,
        default=None,
        help="Reflectividad del espejo de catálogo en %% (p.ej. 99.85) o fracción (0.9985).",
    )
    parser.add_argument(
        "--roundtrip-loss-pct",
        type=float,
        default=0.10,
        help="Pérdidas ópticas por ida y vuelta en %% (defecto: 0.10).",
    )
    parser.add_argument(
        "--finesse",
        type=float,
        default=1000.0,
        help="Finura objetivo F [adim] (defecto: 1000.0).",
    )
    parser.add_argument(
        "--jitter-fm",
        type=float,
        default=100.0,
        help="Deriva mecánica objetivo en banda [fm rms] (defecto: 100.0).",
    )
    parser.add_argument(
        "--lambda-nm",
        type=float,
        default=532.0,
        help="Longitud de onda del láser de sonda [nm] (defecto: 532.0).",
    )
    parser.add_argument(
        "--compare-mounts",
        action="store_true",
        help="Muestra además la tabla comparativa de todos los materiales de montura.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Devuelve código de salida 1 si algún parámetro evaluado no cumple.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Imprime el resultado completo en formato JSON.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.alpha_th is not None:
        alpha_th = args.alpha_th
        mat_label = f"Personalizado ({alpha_th:.2e} K^-1)"
    elif args.material is not None:
        alpha_th = MOUNT_MATERIALS_ALPHA_K_INV[args.material]
        mat_label = f"{args.material} ({alpha_th:.2e} K^-1)"
    else:
        alpha_th = MOUNT_MATERIALS_ALPHA_K_INV["ULE/Zerodur"]
        mat_label = f"ULE/Zerodur ({alpha_th:.2e} K^-1)"

    result = evaluate_datasheet(
        alpha_th_k_inv=alpha_th,
        spacer_length_m=args.spacer_length_mm * 1e-3,
        piezo_gain_m_v=args.piezo_gain_nm_v * 1e-9,
        driver_noise_v=args.driver_noise_uv * 1e-6,
        piezo_step_m=args.piezo_step_pm * 1e-12 if args.piezo_step_pm is not None else None,
        mirror_reflectivity=args.mirror_r,
        roundtrip_loss=args.roundtrip_loss_pct / 100.0,
        finesse=args.finesse,
        target_jitter_m=args.jitter_fm * 1e-15,
        lambda_probe_m=args.lambda_nm * 1e-9,
    )

    if args.json:
        payload: dict[str, object] = {"material_label": mat_label, **result}
        if args.compare_mounts:
            payload["mount_comparison"] = compare_mount_materials(
                spacer_length_m=args.spacer_length_mm * 1e-3,
                piezo_gain_m_v=args.piezo_gain_nm_v * 1e-9,
                lambda_probe_m=args.lambda_nm * 1e-9,
            )
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        req = result["requirements"]
        checks = result["checks"]
        print("=== VERIFICADOR DE HOJA DE DATOS FABRY-PEROT [MODELO] ===")
        print(f"Material espaciador: {mat_label} | L_sp = {args.spacer_length_mm:.2f} mm")
        print(f"Objetivo: F = {args.finesse:.0f} | Jitter <= {args.jitter_fm:.1f} fm rms | lambda = {args.lambda_nm:.1f} nm")
        print(
            f"Reflectividad minima por espejo (perdidas {args.roundtrip_loss_pct:.2f}%): "
            f"R >= {req['r_mirror_min'] * 100:.4f}%"
        )
        if "mirror_reflectivity" in checks:
            chk = checks["mirror_reflectivity"]
            tag = "CUMPLE" if chk["passed"] else "NO CUMPLE"
            print(f"  -> Espejo evaluado: R = {chk['measured_r'] * 100:.4f}% -> {tag}")

        print(f"Estabilidad termica maxima en banda: dT_max = {req['delta_t_max_k'] * 1e6:.2f} uK")
        print(f"Ancho de resonancia (FWHM): {req['fwhm_m'] * 1e12:.2f} pm | Paso max piezo (5% FWHM): {req['recommended_step_m'] * 1e12:.2f} pm")
        if "piezo_step" in checks:
            chk = checks["piezo_step"]
            tag = "CUMPLE" if chk["passed"] else "NO CUMPLE"
            print(f"  -> Paso piezo evaluado: {chk['measured_m'] * 1e12:.2f} pm -> {tag}")

        chk_drv = checks["driver_noise"]
        tag_drv = "CUMPLE" if chk_drv["passed"] else "NO CUMPLE"
        print(
            f"Ruido maximo permitido del driver: {req['piezo_v_noise_max_v'] * 1e6:.2f} uV rms "
            f"(evaluado: {args.driver_noise_uv:.2f} uV rms) -> {tag_drv}"
        )

        if args.compare_mounts:
            print("\n=== COMPARATIVA DE MATERIALES DE MONTURA [MODELO] ===")
            for row in compare_mount_materials(
                spacer_length_m=args.spacer_length_mm * 1e-3,
                piezo_gain_m_v=args.piezo_gain_nm_v * 1e-9,
                lambda_probe_m=args.lambda_nm * 1e-9,
            ):
                print(
                    f"- {row['material']:12s} | F={row['finesse']:5.0f} | "
                    f"dT_max={row['delta_t_max_k'] * 1e6:7.2f} uK | "
                    f"V_noise_max={row['piezo_v_noise_max_v'] * 1e6:5.2f} uV | "
                    f"step_max={row['recommended_step_m'] * 1e12:5.2f} pm"
                )

    if args.strict and not result["overall_pass"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
