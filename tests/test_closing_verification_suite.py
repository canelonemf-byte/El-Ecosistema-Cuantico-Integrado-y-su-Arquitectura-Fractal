"""Suite de cierre exhaustivo: casos borde, convergencia numérica, sensibilidad, CSV/JSON y reproducibilidad."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

from src.bots.calibrate_biyig import calibrate_biyig_sample
from src.bots.check_datasheet import evaluate_datasheet
from src.bots.run_all_benchmarks import run_all_benchmarks
from src.chem_bio_meta.aurea_vortex_harvester import evaluate_aurea_vortex_harvester
from src.chem_bio_meta.binary_helix_memory import (
    BinaryHelixConfig,
    effective_stiffness_ratio,
    evaluate_binary_helix_memory,
)
from src.chem_bio_meta.gordon_kerr_analog import biyig_cavity_gordon_coupling
from src.quantum_core.heom_fmo_audit import FMOAuditConfig, simulate_fmo_lindblad
from src.quantum_core.variational_zne_simulator import VariationalCircuitConfig, compare_szne_vs_ic_zne

ROOT = Path(__file__).resolve().parents[1]


def test_edge_cases_and_invalid_inputs_raise() -> None:
    """Verifica rechazo explícito de entradas no físicas en calibración."""
    for bad_t in (0.0, 1.2, -0.5):
        try:
            calibrate_biyig_sample(transmittance=bad_t, thickness_m=20e-9)
            raise AssertionError(f"Debió fallar para transmittance={bad_t}")
        except ValueError:
            pass

    try:
        calibrate_biyig_sample(transmittance=0.99, thickness_m=-1e-9)
        raise AssertionError("Debió fallar para thickness_m <= 0")
    except ValueError:
        pass

    ds_bad = evaluate_datasheet(mirror_reflectivity=90.0, finesse=1000.0)
    assert ds_bad["overall_pass"] is False


def test_numerical_mesh_and_timestep_convergence() -> None:
    """Verifica convergencia de paso temporal en FMO-Lindblad y malla en Bi:YIG 1550 nm."""
    res_coarse = simulate_fmo_lindblad(FMOAuditConfig(n_sites=3, t_max_ps=5.0, n_steps=150))
    res_fine = simulate_fmo_lindblad(FMOAuditConfig(n_sites=3, t_max_ps=5.0, n_steps=300))
    assert abs(res_fine["p_rc_final"] - res_coarse["p_rc_final"]) < 1e-3
    assert res_fine["trace_conservation_error"] < 1e-10

    cal_1000 = calibrate_biyig_sample(alpha_opt_m_inv=1.15, lambda_probe_m=1550e-9, n_points=1000)
    cal_4000 = calibrate_biyig_sample(alpha_opt_m_inv=1.15, lambda_probe_m=1550e-9, n_points=4000)
    assert cal_1000["reaches_f1000"] is True and cal_4000["reaches_f1000"] is True
    assert abs(float(cal_1000["optimal_thickness_f1000_nm"]) - float(cal_4000["optimal_thickness_f1000_nm"])) < 1e-6


def test_sensitivity_and_monotonic_perturbation() -> None:
    """Verifica escalado lineal en Gordon/Bi:YIG y monotonicidad térmica en Binary Helix."""
    g1 = biyig_cavity_gordon_coupling(delta_mu_ratio=1.0e-7)
    g2 = biyig_cavity_gordon_coupling(delta_mu_ratio=1.1e-7)
    ratio = float(g2["cavity_phase_shift_rad"]) / float(g1["cavity_phase_shift_rad"])
    assert np.isclose(ratio, 1.1, rtol=1e-6)

    cfg = BinaryHelixConfig()
    temps = np.linspace(290.0, 390.0, 11)
    stiff = [float(effective_stiffness_ratio(t, cfg)) for t in temps]
    assert all(np.isfinite(stiff))
    assert all(stiff[i + 1] >= stiff[i] - 1e-9 for i in range(len(stiff) - 1))

    for freq in (30.0, 120.0, 240.0):
        av = evaluate_aurea_vortex_harvester()
        assert np.isfinite(av["p_out_mw_cm3"]) and np.isfinite(av["v_open_circuit_v"])
        bh = evaluate_binary_helix_memory()
        assert np.isfinite(bh["delta_k_pct"])


def test_seed_reproducibility_and_json_no_nan() -> None:
    """Verifica reproducibilidad exacta con semilla fija y serialización JSON sin NaN/Inf."""
    theta = np.array([0.4, 0.2, 0.3, 0.1, 0.5, 0.25, 0.15, 0.35])
    cfg = VariationalCircuitConfig(n_qubits=2, depth=2, n_shots=1000, depolarizing_rate=0.02, seed=42)
    r1 = compare_szne_vs_ic_zne(theta, cfg, n_twirls=8, coherent_drift_rad=0.08, n_trials=2)
    r2 = compare_szne_vs_ic_zne(theta, cfg, n_twirls=8, coherent_drift_rad=0.08, n_trials=2)
    assert r1["rmse_ic_zne"] == r2["rmse_ic_zne"]

    report = run_all_benchmarks(n_shots=500, n_trials=2, opt_iters=2)
    def _clean(obj):
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        if isinstance(obj, (np.floating, np.integer)):
            return obj.item()
        if isinstance(obj, dict):
            return {k: _clean(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [_clean(v) for v in obj]
        return obj
    dumped = json.dumps(_clean(report), allow_nan=False)
    assert len(dumped) > 200


def test_csv_parameters_roundtrip_and_tags() -> None:
    """Verifica integridad de data/parametros_simbolicos.csv y sus etiquetas de evidencia."""
    csv_path = ROOT / "data" / "parametros_simbolicos.csv"
    assert csv_path.exists()
    valid_prefixes = ("[HECHO]", "[MODELO]", "[HIPÓTESIS]", "[NO_CONFIRMADO:")
    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) >= 20
    for row in rows:
        assert row["variable"].strip() != ""
        assert row["unidad_si"].strip() != ""
        assert any(row["estado_evidencia"].strip().startswith(p) for p in valid_prefixes)
