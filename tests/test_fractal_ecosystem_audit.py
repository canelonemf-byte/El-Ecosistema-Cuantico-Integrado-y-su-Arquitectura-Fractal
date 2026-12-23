"""Pruebas unitarias para los módulos auditados FMO-HEOM, VQE 7/16Q y CymaQuantum."""

import numpy as np

from src.chem_bio_meta.cymaquantum_purcell_model import (
    CymaQuantumGeometry,
    NanophotonicCoreConfig,
    audit_cymaquantum_multiscale_consistency,
    inverse_purcell_suppression,
    purcell_factor,
)
from src.quantum_core.heom_fmo_audit import (
    FMOAuditConfig,
    run_enaqt_sweep,
    simulate_fmo_lindblad,
)
from src.quantum_core.vqe_fractal_16q import (
    VQEFractalConfig,
    evaluate_vqe_p3_with_zne,
)


def test_fmo_lindblad_trace_conservation_and_enaqt() -> None:
    res3 = simulate_fmo_lindblad(FMOAuditConfig(n_sites=3, sink_rate_ps_inv=6.46))
    assert res3["trace_conservation_error"] < 1e-10
    assert 0.0 < res3["p_rc_final"] <= 1.0
    assert np.all(res3["populations"] >= -1e-12)

    res7 = simulate_fmo_lindblad(FMOAuditConfig(n_sites=7, sink_rate_ps_inv=6.46))
    assert res7["trace_conservation_error"] < 1e-10
    assert res7["max_coherence_12"] > 0.0

    enaqt = run_enaqt_sweep(np.linspace(0.5, 10.0, 10), n_sites=3, t_max_ps=15.0)
    assert enaqt["p_rc_max"] > 0.5


def test_vqe_fractal_7q_and_16q_with_zne() -> None:
    rng = np.random.default_rng(7)
    theta_7 = rng.uniform(-0.8, 0.8, size=3 * 7)
    res_7 = evaluate_vqe_p3_with_zne(theta_7, VQEFractalConfig(n_qubits=7, reps=2, seed=42))
    assert res_7["hardware_backend"] == "[NO_CONFIRMADO: backend_cuantico_objetivo]"
    assert res_7["zne_error_vs_ideal"] < res_7["raw_error_vs_ideal"]

    theta_16 = rng.uniform(-0.5, 0.5, size=3 * 16)
    res_16 = evaluate_vqe_p3_with_zne(theta_16, VQEFractalConfig(n_qubits=16, reps=2, seed=42))
    assert res_16["n_qubits"] == 16
    assert np.isfinite(res_16["energy_zne_ev"])


def test_cymaquantum_purcell_and_scale_separation() -> None:
    core_1550 = NanophotonicCoreConfig(lambda_nm=1550.0, q_factor=1.52e5, v_mode_in_lambda_n3=200.0, substrate="SOI")
    fp = purcell_factor(core_1550)
    assert fp > 50.0

    sup = inverse_purcell_suppression(fp_off_resonance=0.01, gamma_0_hz=1e9)
    assert sup["coherence_enhancement_factor"] == 100.0

    audit_1550 = audit_cymaquantum_multiscale_consistency(CymaQuantumGeometry(), core_1550)
    assert audit_1550["silicon_interband_absorption_risk"] is False
    assert 500.0 < audit_1550["macro_acoustic_bragg_khz"] < 700.0

    core_980 = NanophotonicCoreConfig(lambda_nm=980.0, substrate="SOI")
    audit_980 = audit_cymaquantum_multiscale_consistency(CymaQuantumGeometry(), core_980)
    assert audit_980["silicon_interband_absorption_risk"] is True
