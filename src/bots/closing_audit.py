"""[MODELO] Script maestro de cierre auditable (BOT-GITHUB-05 / ORQ-01).

Ejecuta en un solo comando:
1. Auditoría pre-commit de higiene, licencias, unidades SI y etiquetas.
2. Huellas SHA-256 de módulos clave y parámetros simbólicos.
3. Batería completa de pruebas unitarias, de convergencia y sensibilidad.
4. Benchmark unificado de los 11 bloques del Ecosistema Cuántico-Fractal.
5. Calibración Bi:YIG (532 nm vs 1550 nm) y validación estricta de cavidad ULE/Zerodur.

Uso:
    python -m src.bots.closing_audit
    python -m src.bots.closing_audit --fast
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import inspect
import sys
from pathlib import Path
from typing import Sequence

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.bots.calibrate_biyig import calibrate_biyig_sample  # noqa: E402
from src.bots.check_datasheet import evaluate_datasheet  # noqa: E402
from src.bots.repo_auditor import run_audit  # noqa: E402
from src.bots.run_all_benchmarks import run_all_benchmarks  # noqa: E402


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run_all_test_functions() -> tuple[int, list[str]]:
    """Ejecuta todas las funciones test_* en tests/ (compatible con o sin pytest)."""
    tests_dir = ROOT / "tests"
    sys.path.insert(0, str(tests_dir))
    passed = 0
    failures: list[str] = []

    for test_file in sorted(tests_dir.glob("test_*.py")):
        mod_name = f"tests.{test_file.stem}"
        mod = importlib.import_module(mod_name)
        for name, obj in inspect.getmembers(mod, inspect.isfunction):
            if name.startswith("test_"):
                try:
                    obj()
                    passed += 1
                except Exception as exc:  # pragma: no cover
                    failures.append(f"{mod_name}.{name}: {exc}")
        for cls_name, cls_obj in inspect.getmembers(mod, inspect.isclass):
            if cls_name.startswith("Test"):
                inst = cls_obj()
                for m_name, m_obj in inspect.getmembers(inst, inspect.ismethod):
                    if m_name.startswith("test_"):
                        try:
                            m_obj()
                            passed += 1
                        except Exception as exc:  # pragma: no cover
                            failures.append(f"{mod_name}.{cls_name}.{m_name}: {exc}")
    return passed, failures


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Auditoría y cierre maestro del proyecto.")
    parser.add_argument("--fast", action="store_true", help="Usa presupuesto reducido en ZNE/optimizador.")
    args = parser.parse_args(argv)

    print("=== CIERRE MAESTRO: EL ECOSISTEMA CUÁNTICO INTEGRADO Y SU ARQUITECTURA FRACTAL ===")

    # 1. Auditor pre-commit
    audit_verdict, audit_errors = run_audit(ROOT)
    audit_ok = (audit_verdict == "PASS") and (len(audit_errors) == 0)

    # 2. Huellas SHA-256 clave
    key_files = [
        ROOT / "src/bots/repo_auditor.py",
        ROOT / "src/bots/run_all_benchmarks.py",
        ROOT / "src/bots/calibrate_biyig.py",
        ROOT / "data/parametros_simbolicos.csv",
    ]
    hashes = {p.name: compute_sha256(p)[:16] for p in key_files if p.exists()}

    # 3. Suite de pruebas
    n_passed, failures = run_all_test_functions()
    tests_ok = len(failures) == 0

    # 4. Benchmarks unificados (11 bloques)
    n_shots = 2000 if args.fast else 10000
    n_trials = 3 if args.fast else 10
    opt_iters = 5 if args.fast else 10
    bench = run_all_benchmarks(n_shots=n_shots, n_trials=n_trials, opt_iters=opt_iters)

    # 5. Calibración dual Bi:YIG y datasheet estricto
    cal_532 = calibrate_biyig_sample(alpha_opt_m_inv=708629.9, lambda_probe_m=532e-9)
    cal_1550 = calibrate_biyig_sample(alpha_opt_m_inv=1.15, lambda_probe_m=1550e-9)
    ds_ule = evaluate_datasheet(
        alpha_th_k_inv=3.0e-8,
        mirror_reflectivity=99.85,
        driver_noise_v=5e-6,
        piezo_step_m=10e-12,
        roundtrip_loss=0.001,
        finesse=1000.0,
    )

    print(f"SHA256 (16 hex): {hashes}")
    print(f"Pre-commit audit: {'PASS' if audit_ok else 'FAIL'} | Tests: {n_passed} PASS, {len(failures)} FAIL")
    print(f"Bi:YIG 532nm F_max={cal_532['f_max']:.1f} (F>=1000={cal_532['reaches_f1000']}) | "
          f"1550nm F_max={cal_1550['f_max']:.1f} (F>=1000={cal_1550['reaches_f1000']})")
    print(f"Cavidad ULE/Zerodur strict: {ds_ule['overall_pass']}")
    print(f"Aurea Vortex P_out={bench['aurea_vortex_harvester']['p_out_mw_cm3']:.2f} mW/cm^3 | "
          f"Binary Helix Delta_K={bench['binary_helix_memory']['delta_k_pct']:.1f}%")
    print(f"FMO-ENAQT P_RC_max={bench['fmo_enaqt_audit']['p_rc_max']:.3f} | "
          f"VQE 16Q err_ZNE={bench['vqe_16q_p3']['zne_error_vs_ideal']:.4f}")
    print(f"CymaQuantum 1550nm F_P={bench['cymaquantum_1550nm']['purcell_on_resonance']:.1f} | "
          f"IC-ZNE RMSE={bench['quantum_ic_zne_and_optimizer']['zne_benchmark']['rmse_ic_zne']:.4f}")

    if not audit_ok:
        for err in audit_errors:
            print(f"ERROR AUDITOR: {err}")
    if not tests_ok:
        for fail in failures:
            print(f"ERROR TEST: {fail}")

    verdict = "PASS" if (audit_ok and tests_ok and ds_ule["overall_pass"] and cal_1550["reaches_f1000"]) else "FAIL"
    print(f"VEREDICTO_CIERRE_MAESTRO: {verdict}")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
