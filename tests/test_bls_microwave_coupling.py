"""Pruebas unitarias para el acoplamiento BLS-microondas del Proyecto 1 en Bi:YIG."""

import numpy as np

from src.chem_bio_meta.bls_microwave_coupling import (
    I_CRIT_BEC_A,
    BLSMicrowaveCouplingConfig,
    bls_scattered_power_w,
    microwave_inductive_coupling_w,
    normalized_chemical_potential_ratio,
    run_spin_current_bls_sweep,
)


def test_chemical_potential_saturates_at_critical_current() -> None:
    currents = np.array([0.0, 0.5 * I_CRIT_BEC_A, I_CRIT_BEC_A, 1.5 * I_CRIT_BEC_A])
    mu_norm = normalized_chemical_potential_ratio(currents)
    assert np.isclose(mu_norm[0], 0.0)
    assert 0.0 < mu_norm[1] < 1.0
    assert np.isclose(mu_norm[2], 1.0)
    assert np.isclose(mu_norm[3], 1.0)


def test_bls_bec_amplification_above_ic_and_microwave_coupling() -> None:
    cfg = BLSMicrowaveCouplingConfig()
    res = bls_scattered_power_w(np.array([0.0, 1.0e-3, 2.0e-3]), cfg)
    p_bec = res["p_bec_w"]
    p_psw = res["p_psw_w"]

    # Por encima de I_C (1.3 mA), el pico BEC crece >10x frente a I=0
    assert p_bec[2] / p_bec[0] > 10.0
    # El modo PSW de alta energía satura tras I_C mientras el BEC domina
    assert p_bec[2] > p_psw[2]

    p_mw = microwave_inductive_coupling_w(p_bec, cfg)
    assert p_mw.shape == p_bec.shape
    assert np.all(p_mw >= 0.0)

    sweep = run_spin_current_bls_sweep(cfg)
    assert sweep["snr_bls_db"][-1] > sweep["snr_bls_db"][0]
