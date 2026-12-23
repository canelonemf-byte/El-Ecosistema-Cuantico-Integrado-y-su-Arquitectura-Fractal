"""
[MODELO] Herramienta CLI y API de calibración óptica para películas de Bi:YIG/YIG
dentro de la cavidad Fabry-Pérot (532 nm y comparativa multi-longitud de onda).

Uso rápido:
    python -m src.bots.calibrate_biyig --transmittance 0.999 --thickness-nm 20
    python -m src.bots.calibrate_biyig --alpha-m-inv 500 --mirror-r 99.85 --compare-wavelengths
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Sequence

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.chem_bio_meta.cavity_phase_sweep import biyig_thickness_loss_tradeoff  # noqa: E402


def alpha_from_transmittance(transmittance: float, thickness_m: float) -> float:
    """
    [HECHO]/[MODELO] Calcula el coeficiente de absorción óptica alpha_opt [m^-1]
    mediante la ley de Beer-Lambert: alpha_opt = -ln(T) / d.
    """
    if not (0.0 < transmittance <= 1.0):
        raise ValueError(f"La transmitancia debe estar en (0, 1], se recibió {transmittance}.")
    if thickness_m <= 0.0:
        raise ValueError(f"El espesor debe ser > 0 m, se recibió {thickness_m}.")
    return float(-math.log(transmittance) / thickness_m)


def _normalize_r(mirror_r: float) -> float:
    r = mirror_r / 100.0 if mirror_r > 1.0 else mirror_r
    if not (0.0 < r < 1.0):
        raise ValueError(f"Reflectividad fuera de rango válido (0, 1): {mirror_r}")
    return float(r)


def calibrate_biyig_sample(
    *,
    transmittance: float | None = None,
    thickness_m: float = 20e-9,
    alpha_opt_m_inv: float | None = None,
    lambda_probe_m: float = 532e-9,
    mirror_reflectivity: float = 0.9985,
    fixed_roundtrip_loss: float = 0.0005,
    delta_mu_ratio: float = 1e-8,
    eps_rel: float = 15.0,
    min_thickness_m: float = 20e-9,
    max_thickness_m: float = 5.1e-6,
    n_points: int = 2000,
) -> dict[str, object]:
    """
    [MODELO] Calibra el compromiso espesor-pérdidas en Bi:YIG a partir de una medición
    de transmitancia T o un coeficiente alpha_opt conocido.
    """
    if alpha_opt_m_inv is not None:
        if alpha_opt_m_inv < 0.0:
            raise ValueError("alpha_opt_m_inv debe ser >= 0.")
        alpha_val = float(alpha_opt_m_inv)
        source_mode = "alpha_directo"
    elif transmittance is not None:
        alpha_val = alpha_from_transmittance(transmittance, thickness_m)
        source_mode = "ley_beer_lambert"
    else:
        raise ValueError("Debe proporcionarse 'transmittance' o 'alpha_opt_m_inv'.")

    r_norm = _normalize_r(mirror_reflectivity)
    thickness_grid = np.linspace(min_thickness_m, max_thickness_m, n_points)
    res = biyig_thickness_loss_tradeoff(
        thickness_m=thickness_grid,
        alpha_opt_m_inv=alpha_val,
        mirror_reflectivity=r_norm,
        fixed_roundtrip_loss=fixed_roundtrip_loss,
        delta_mu_ratio=delta_mu_ratio,
        eps_rel=eps_rel,
        lambda_probe_m=lambda_probe_m,
    )

    f_eff = np.asarray(res["effective_finesse"], dtype=float)
    f_max = float(np.max(f_eff))
    d_opt_f1000 = res["optimal_thickness_f1000_m"]
    phase_f1000 = res["max_phase_f1000_rad"]
    d_opt_unc = float(res["optimal_thickness_unconstrained_m"])
    phase_unc = float(res["max_phase_unconstrained_rad"])
    reaches_f1000 = d_opt_f1000 is not None

    if reaches_f1000:
        recommendation = (
            f"VIABLE con F>=1000: espesor óptimo {float(d_opt_f1000) * 1e9:.1f} nm "
            f"(Delta_phi={float(phase_f1000):.3e} rad)."
        )
    else:
        recommendation = (
            f"NO ALCANZA F>=1000 a {lambda_probe_m * 1e9:.0f} nm (F_max={f_max:.1f}). "
            "Alternativas: operar cavidad a menor finura o migrar sonda de cavidad a NIR (1064/1550 nm)."
        )

    return {
        "evidence_level": "[MODELO]",
        "calibration_source": source_mode,
        "alpha_opt_m_inv": alpha_val,
        "lambda_probe_nm": round(float(lambda_probe_m * 1e9), 4),
        "mirror_reflectivity": r_norm,
        "fixed_roundtrip_loss": float(fixed_roundtrip_loss),
        "f_max": f_max,
        "reaches_f1000": bool(reaches_f1000),
        "optimal_thickness_f1000_nm": float(d_opt_f1000) * 1e9 if d_opt_f1000 is not None else None,
        "max_phase_f1000_rad": float(phase_f1000) if phase_f1000 is not None else None,
        "optimal_thickness_unconstrained_nm": d_opt_unc * 1e9,
        "max_phase_unconstrained_rad": phase_unc,
        "recommendation": recommendation,
        "alpha_opt_status": "[NO_CONFIRMADO: alpha_opt_biyig_532nm]" if transmittance is None else "[CALIBRADO_USUARIO]",
    }


def compare_probe_wavelengths(
    *,
    alpha_opt_m_inv: float,
    wavelengths_nm: Sequence[float] = (532.0, 1064.0, 1550.0),
    mirror_reflectivity: float = 0.9985,
    fixed_roundtrip_loss: float = 0.0005,
    delta_mu_ratio: float = 1e-8,
) -> list[dict[str, object]]:
    """
    [MODELO] Compara la señal de fase acumulada y la finura efectiva a distintas
    longitudes de onda (p. ej. 532 nm vs. 1064 nm vs. 1550 nm) manteniendo el mismo alpha_opt
    para aislar el efecto puramente geométrico 1/lambda_0.
    (Nota: en Bi:YIG real, alpha_opt(NIR) suele ser menor que alpha_opt(532nm), pendiente de medición).
    """
    rows: list[dict[str, object]] = []
    for wl_nm in wavelengths_nm:
        res = calibrate_biyig_sample(
            alpha_opt_m_inv=alpha_opt_m_inv,
            lambda_probe_m=float(wl_nm) * 1e-9,
            mirror_reflectivity=mirror_reflectivity,
            fixed_roundtrip_loss=fixed_roundtrip_loss,
            delta_mu_ratio=delta_mu_ratio,
        )
        rows.append(res)
    return rows


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Calibrador óptico de Bi:YIG en cavidad Fabry-Pérot [MODELO]."
    )
    p.add_argument("--transmittance", type=float, default=None, help="Transmitancia medida T en (0, 1].")
    p.add_argument("--thickness-nm", type=float, default=20.0, help="Espesor de la muestra medida [nm].")
    p.add_argument("--alpha-m-inv", type=float, default=None, help="Coeficiente alpha_opt directo [m^-1].")
    p.add_argument("--lambda-nm", type=float, default=532.0, help="Longitud de onda de sonda [nm] (defecto: 532).")
    p.add_argument("--mirror-r", type=float, default=99.85, help="Reflectividad del espejo (%% o fracción).")
    p.add_argument("--fixed-loss-pct", type=float, default=0.05, help="Pérdidas fijas de interfaz/espejos (%%).")
    p.add_argument("--compare-wavelengths", action="store_true", help="Compara 532, 1064 y 1550 nm.")
    p.add_argument("--json", action="store_true", help="Salida en JSON.")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    t_val = args.transmittance
    a_val = args.alpha_m_inv
    if t_val is None and a_val is None:
        a_val = 500.0  # Valor ilustrativo moderado por defecto

    res = calibrate_biyig_sample(
        transmittance=t_val,
        thickness_m=args.thickness_nm * 1e-9,
        alpha_opt_m_inv=a_val,
        lambda_probe_m=args.lambda_nm * 1e-9,
        mirror_reflectivity=args.mirror_r,
        fixed_roundtrip_loss=args.fixed_loss_pct / 100.0,
    )

    comp = None
    if args.compare_wavelengths:
        comp = compare_probe_wavelengths(
            alpha_opt_m_inv=float(res["alpha_opt_m_inv"]),
            mirror_reflectivity=args.mirror_r,
            fixed_roundtrip_loss=args.fixed_loss_pct / 100.0,
        )

    if args.json:
        print(json.dumps({"calibration": res, "wavelength_comparison": comp}, indent=2, ensure_ascii=False))
        return 0

    print("=== CALIBRACIÓN ÓPTICA Bi:YIG EN CAVIDAD FABRY-PÉROT [MODELO] ===")
    print(f"alpha_opt = {res['alpha_opt_m_inv']:.1f} m^-1 ({res['alpha_opt_status']})")
    print(f"Sonda: {res['lambda_probe_nm']:.1f} nm | Espejo R={res['mirror_reflectivity']*100:.2f}% | F_max={res['f_max']:.1f}")
    if res["reaches_f1000"]:
        print(
            f"Óptimo (F >= 1000): d = {res['optimal_thickness_f1000_nm']:.1f} nm | "
            f"Delta_phi = {res['max_phase_f1000_rad']:.3e} rad"
        )
    else:
        print(
            f"Óptimo sin restricción: d = {res['optimal_thickness_unconstrained_nm']:.1f} nm | "
            f"Delta_phi = {res['max_phase_unconstrained_rad']:.3e} rad"
        )
    print(f"Diagnóstico: {res['recommendation']}")

    if comp is not None:
        print("\n=== COMPARATIVA POR LONGITUD DE ONDA (mismo alpha_opt; efecto 1/lambda) ===")
        for row in comp:
            d_txt = f"{row['optimal_thickness_f1000_nm']:.1f} nm" if row["reaches_f1000"] else "N/A (F<1000)"
            p_txt = f"{row['max_phase_f1000_rad']:.3e} rad" if row["reaches_f1000"] else f"{row['max_phase_unconstrained_rad']:.3e} rad*"
            print(f"- {row['lambda_probe_nm']:6.1f} nm | F_max={row['f_max']:6.1f} | d_opt(F>=1000)={d_txt:13s} | Delta_phi={p_txt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
