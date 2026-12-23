"""
Pruebas unitarias de coherencia dimensional SI, etiquetas, I/O y auditoría del repositorio.
Todos los valores numéricos de prueba son # [SIMULACION_ILUSTRATIVA].
"""
from pathlib import Path
import numpy as np

from src.quantum_core.ansatz_hamiltonian import FloquetHamiltonianParams, expectation_cost_metric
from src.chem_bio_meta.coupled_models import (
    gordon_effective_index,
    log_reaction_rate,
    snr_db_logarithmic,
)
from src.algorithms.hybrid_optimizer import optimize_hybrid_loop
from src.bots.repo_auditor import audit_repository


def test_gordon_metric_dimensionless_and_signature():
    t = np.linspace(0.0, 1e-9, 10)  # [SIMULACION_ILUSTRATIVA]
    n_eff, g_rr = gordon_effective_index(
        mu_0_h_m=1.0,            # [SIMULACION_ILUSTRATIVA]
        delta_mu_h_m=0.05,       # [SIMULACION_ILUSTRATIVA]
        omega_floquet_rad_s=1e9, # [SIMULACION_ILUSTRATIVA]
        eps_rel=15.0,            # [SIMULACION_ILUSTRATIVA]
        t_s=t,
    )
    assert n_eff.shape == t.shape
    assert np.all(n_eff > 0.0)
    assert np.all(g_rr < 0.0)


def test_log_kinetics_and_snr():
    ln_k = log_reaction_rate(
        k_0_s_inv=1.0,           # [SIMULACION_ILUSTRATIVA]
        delta_g_mag_j_mol=0.0,   # [SIMULACION_ILUSTRATIVA]
        temp_k=300.0,            # [SIMULACION_ILUSTRATIVA]
    )
    assert np.isclose(ln_k, 0.0)
    snr = snr_db_logarithmic(
        p_signal_w=1e-3,         # [SIMULACION_ILUSTRATIVA]
        p_thermal_w=1e-6,        # [SIMULACION_ILUSTRATIVA]
        p_laser_w=1e-6,          # [SIMULACION_ILUSTRATIVA]
        p_mech_w=1e-6,           # [SIMULACION_ILUSTRATIVA]
    )
    assert snr > 20.0


def test_hamiltonian_cost_and_optimizer_in_simulation():
    params = FloquetHamiltonianParams(
        omega_0_rad_s=1.0,       # [SIMULACION_ILUSTRATIVA]
        omega_floquet_rad_s=2.0, # [SIMULACION_ILUSTRATIVA]
        omega_ref_rad_s=1.0,     # [SIMULACION_ILUSTRATIVA]
        coupling_g_rad_s=0.2,    # [SIMULACION_ILUSTRATIVA]
    )
    theta0 = np.array([0.3, 0.1])  # [SIMULACION_ILUSTRATIVA]
    cost = expectation_cost_metric(theta0, params, target_phase_rad=1e-4)
    assert np.isfinite(cost) and cost >= 0.0

    res = optimize_hybrid_loop(theta0, params, target_phase_rad=1e-4, max_iter=50)
    assert res["backend"] == "CLASSICAL_SIMULATION_ONLY"
    assert np.isfinite(res["final_loss"])


def test_repo_auditor_passes():
    repo_root = Path(__file__).resolve().parents[1]
    report = audit_repository(str(repo_root))
    assert report["passed"] is True
    assert report["verdict"] == "PASS"
