"""
[MODELO] Script CLI unificado de benchmarks del repositorio
`El-Ecosistema-Cuantico-Integrado-y-su-Arquitectura-Fractal`.
Ejecuta en una sola llamada los módulos físicos, analógicos, de calibración, FMO-ENAQT,
VQE 7/16Q, CymaQuantum y ZNE/IC-ZNE, clasificando cada resultado por su nivel de evidencia.

Uso rápido:
    python -m src.bots.run_all_benchmarks
    python -m src.bots.run_all_benchmarks --fast --json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.algorithms.hybrid_optimizer import compare_optimizer_mitigation_modes  # noqa: E402
from src.bots.calibrate_biyig import calibrate_biyig_sample  # noqa: E402
from src.bots.check_datasheet import evaluate_datasheet  # noqa: E402
from src.chem_bio_meta.bls_microwave_coupling import run_spin_current_bls_sweep  # noqa: E402
from src.chem_bio_meta.aurea_vortex_harvester import evaluate_aurea_vortex_harvester  # noqa: E402
from src.chem_bio_meta.binary_helix_memory import evaluate_binary_helix_memory  # noqa: E402
from src.chem_bio_meta.cymaquantum_purcell_model import (  # noqa: E402
    CymaQuantumGeometry,
    NanophotonicCoreConfig,
    audit_cymaquantum_multiscale_consistency,
)
from src.chem_bio_meta.ecsu_ks_fourier_probe import (  # noqa: E402
    ECSUKSFourierConfig,
    evaluate_ecsu_ks_fourier_probe,
)
from src.chem_bio_meta.gordon_kerr_analog import biyig_cavity_gordon_coupling  # noqa: E402
from src.quantum_core.heom_fmo_audit import run_enaqt_sweep  # noqa: E402
from src.quantum_core.variational_zne_simulator import (  # noqa: E402
    VariationalCircuitConfig,
    compare_szne_vs_ic_zne,
    query_real_hardware_backend,
)
from src.quantum_core.vqe_fractal_16q import VQEFractalConfig, evaluate_vqe_p3_with_zne  # noqa: E402


def run_all_benchmarks(
    *,
    n_shots: int = 10000,
    n_trials: int = 10,
    opt_iters: int = 10,
) -> dict[str, object]:
    """
    [MODELO] Ejecuta la batería completa de benchmarks del proyecto y devuelve
    un diccionario estructurado con trazabilidad de evidencia.
    """
    # 1. Proyecto 1: Condensado de magnones en Bi:YIG por corriente de espín (BLS + microondas)
    bls_res = run_spin_current_bls_sweep()
    currents_ma = np.asarray(bls_res["currents_ma"], dtype=float)
    p_bls_w = np.asarray(bls_res["p_bec_w"], dtype=float)
    p_mw_w = np.asarray(bls_res["p_mw_w"], dtype=float)

    # 2. Proyecto 2: Cavidad Fabry-Pérot (verificación ULE/Zerodur) + compromiso Bi:YIG
    ds_ule = evaluate_datasheet(
        alpha_th_k_inv=3.0e-8,
        mirror_reflectivity=99.85,
        driver_noise_v=5e-6,
        piezo_step_m=10e-12,
        roundtrip_loss=0.001,
        finesse=1000.0,
    )
    biyig_scenarios = {
        "alpha_100": calibrate_biyig_sample(alpha_opt_m_inv=100.0),
        "alpha_500": calibrate_biyig_sample(alpha_opt_m_inv=500.0),
        "alpha_2000": calibrate_biyig_sample(alpha_opt_m_inv=2000.0),
        "probe_T0.999_20nm": calibrate_biyig_sample(transmittance=0.999, thickness_m=20e-9),
        "biyig_1550nm_0.05dBcm": calibrate_biyig_sample(alpha_opt_m_inv=1.15, lambda_probe_m=1550e-9),
    }

    # 3. Gravedad analógica: Métrica de Gordon / Lense-Thirring en Bi:YIG
    gordon_analog = biyig_cavity_gordon_coupling(delta_mu_ratio=1e-7)

    # 4. Sonda hipotética ECSUKS en Fourier (bloqueada por defecto + prueba acotada)
    ecsu_guarded = evaluate_ecsu_ks_fourier_probe(ECSUKSFourierConfig(enable_hypothesis_probe=False))
    ecsu_probe = evaluate_ecsu_ks_fourier_probe(ECSUKSFourierConfig(enable_hypothesis_probe=True))

    # 5. Computación cuántica: IC-ZNE vs sZNE + Optimizador híbrido + Guardia hardware real
    theta_init = np.array([0.4, 0.2, 0.3, 0.1, 0.5, 0.25, 0.15, 0.35])
    q_cfg = VariationalCircuitConfig(n_qubits=2, depth=2, n_shots=n_shots, depolarizing_rate=0.02, seed=42)
    zne_bench = compare_szne_vs_ic_zne(theta_init, q_cfg, n_twirls=16, coherent_drift_rad=0.08, n_trials=n_trials)
    opt_bench = compare_optimizer_mitigation_modes(
        theta_init=theta_init,
        target_z0=0.75,
        cfg=q_cfg,
        max_iter=opt_iters,
    )
    hw_guard = query_real_hardware_backend()

    # 6. Dinámica FMO-ENAQT auditada, VQE 7Q/16Q y CymaQuantum Purcell
    enaqt_audit = run_enaqt_sweep(np.linspace(1.0, 10.0, 10), n_sites=3)
    rng_vqe = np.random.default_rng(7)
    vqe_16q = evaluate_vqe_p3_with_zne(
        rng_vqe.uniform(-0.5, 0.5, size=3 * 16),
        VQEFractalConfig(n_qubits=16, reps=2, seed=42),
    )
    cyma_1550 = audit_cymaquantum_multiscale_consistency(
        CymaQuantumGeometry(),
        NanophotonicCoreConfig(lambda_nm=1550.0, q_factor=1.52e5, v_mode_in_lambda_n3=200.0, substrate="SOI"),
    )

    aurea_vortex = evaluate_aurea_vortex_harvester()
    binary_helix = evaluate_binary_helix_memory()

    return {
        "project": "El-Ecosistema-Cuantico-Integrado-y-su-Arquitectura-Fractal",
        "bls_magnon_bec": {
            "evidence_level": "[HECHO]/[MODELO]",
            "i_min_ma": float(currents_ma[0]),
            "i_max_ma": float(currents_ma[-1]),
            "p_bls_max_w": float(np.max(p_bls_w)),
            "p_mw_max_w": float(np.max(p_mw_w)),
        },
        "fabry_perot_ule_reference": ds_ule,
        "biyig_thickness_scenarios": biyig_scenarios,
        "gordon_lense_thirring_analog": gordon_analog,
        "ecsu_ks_fourier": {
            "default_guard": ecsu_guarded,
            "hypothesis_probe": ecsu_probe,
        },
        "quantum_ic_zne_and_optimizer": {
            "evidence_level": "[MODELO]",
            "zne_benchmark": zne_bench,
            "optimizer_modes": opt_bench,
            "real_hardware": hw_guard,
        },
        "fmo_enaqt_audit": {
            "evidence_level": "[MODELO]",
            "gamma_opt_ps_inv": enaqt_audit["gamma_opt_ps_inv"],
            "p_rc_max": enaqt_audit["p_rc_max"],
        },
        "vqe_16q_p3": vqe_16q,
        "cymaquantum_1550nm": cyma_1550,
        "aurea_vortex_harvester": aurea_vortex,
        "binary_helix_memory": binary_helix,
    }


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Ejecuta todos los benchmarks del proyecto.")
    p.add_argument("--fast", action="store_true", help="Modo rápido (menos disparos/iteraciones).")
    p.add_argument("--json", action="store_true", help="Imprime el informe completo en formato JSON.")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    n_shots = 2000 if args.fast else 10000
    n_trials = 3 if args.fast else 10
    opt_iters = 5 if args.fast else 10

    report = run_all_benchmarks(n_shots=n_shots, n_trials=n_trials, opt_iters=opt_iters)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0

    print("=== BENCHMARK UNIFICADO: ECOSISTEMA CUÁNTICO-FRACTAL ===")
    bls = report["bls_magnon_bec"]
    print(f"[HECHO/MODELO] 1. Bi:YIG BLS+MW ({bls['i_min_ma']:.1f}-{bls['i_max_ma']:.1f} mA): "
          f"P_BLS_max={bls['p_bls_max_w']:.3e} W | P_MW_max={bls['p_mw_max_w']:.3e} W")

    ule = report["fabry_perot_ule_reference"]
    print(f"[MODELO]       2. Cavidad ULE/Zerodur (F=1000): all_passed={ule['overall_pass']} | "
          f"dT_max={ule['requirements']['delta_t_max_k']*1e6:.2f} uK")

    print("[MODELO]       3. Bi:YIG espesor-pérdidas (R=99.85%%):")
    for name, sc in report["biyig_thickness_scenarios"].items():
        d_txt = f"{sc['optimal_thickness_f1000_nm']:.1f} nm" if sc["reaches_f1000"] else f"N/A (F_max={sc['f_max']:.1f})"
        print(f"                  - {name:22s} -> lambda={sc['lambda_probe_nm']:6.1f} nm | "
              f"alpha={sc['alpha_opt_m_inv']:7.1f} m^-1 | F>=1000 opt={d_txt}")

    gor = report["gordon_lense_thirring_analog"]
    print(f"[HECHO/MODELO] 4. Análogo Gordon/Lense-Thirring: n_eff={gor['n_eff_0']:.4f} | "
          f"Delta_phi={gor['cavity_phase_shift_rad']:.4f} rad | lorentzian={gor['lorentzian_signature']}")

    ecsu = report["ecsu_ks_fourier"]["hypothesis_probe"]
    print(f"[HIPÓTESIS]    5. Sonda ECSUKS Fourier (guardia={report['ecsu_ks_fourier']['default_guard']['status']}): "
          f"h_GR={ecsu['h_gr_standard_tabletop']:.2e} | val_exp={ecsu['experimental_validation']}")

    q = report["quantum_ic_zne_and_optimizer"]
    zb = q["zne_benchmark"]
    print(f"[MODELO]       6. IC-ZNE ({n_shots} shots): RMSE raw={zb['rmse_raw']:.4f} | "
          f"IC-ZNE={zb['rmse_ic_zne']:.4f} | sZNE={zb['rmse_szne']:.4f}")
    for mode, mres in q["optimizer_modes"].items():
        print(f"                  - Optimizador [{mode:6s}]: z0_ideal={mres['final_z0_ideal']:.4f} | err={mres['ideal_target_error']:.5f}")

    fmo = report["fmo_enaqt_audit"]
    print(f"[MODELO]       7. FMO-ENAQT (3 sitios): Gamma_opt={fmo['gamma_opt_ps_inv']:.2f} ps^-1 | P_RC_max={fmo['p_rc_max']:.3f}")

    vqe = report["vqe_16q_p3"]
    print(f"[MODELO]       8. VQE TwoLocal 16Q (P3): E_ideal={vqe['energy_ideal_ev']:.4f} eV | "
          f"E_ZNE={vqe['energy_zne_ev']:.4f} eV | err_ZNE={vqe['zne_error_vs_ideal']:.4f}")

    cyma = report["cymaquantum_1550nm"]
    print(f"[MODELO]       9. CymaQuantum (1550 nm SOI): F_P={cyma['purcell_on_resonance']:.1f} | "
          f"Bragg_ac={cyma['macro_acoustic_bragg_khz']:.1f} kHz | riesgo_SOI={cyma['silicon_interband_absorption_risk']}")
    av = report["aurea_vortex_harvester"]
    print(f"[MODELO]       10. Aurea Vortex (Fibonacci/PZT-5H): P_out={av['p_out_mw_cm3']:.2f} mW/cm^3 | "
          f"V_oc={av['v_open_circuit_v']:.2f} V | TRL={av['trl_pct']:.0f}%")
    bh = report["binary_helix_memory"]
    print(f"[MODELO]       11. Binary Helix (Nitinol 00->11): Delta_K={bh['delta_k_pct']:.1f}% | "
          f"target_400%={bh['meets_400pct_target']} | TRL={bh['trl_pct']:.0f}%")
    print(f"[NO_CONFIRMADO] Hardware QPU real: {q['real_hardware']['status']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
