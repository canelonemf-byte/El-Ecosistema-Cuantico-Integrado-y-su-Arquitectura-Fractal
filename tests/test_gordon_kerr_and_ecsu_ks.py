"""
Pruebas unitarias para el análogo de Gordon/Lense-Thirring (arXiv:1803.03933v1)
y la sonda acotada [HIPÓTESIS] de la ecuación ECSUKS en Fourier.
"""

import numpy as np

from src.chem_bio_meta.ecsu_ks_fourier_probe import (
    ECSUKSFourierConfig,
    evaluate_ecsu_ks_fourier_probe,
)
from src.chem_bio_meta.gordon_kerr_analog import (
    GordonLenseThirringConfig,
    biyig_cavity_gordon_coupling,
    gordon_lense_thirring_metric,
)


def test_gordon_lense_thirring_metric_signature_inverse_and_norm() -> None:
    r, theta, m_tilde, a_tilde = 3.0, 0.5 * np.pi, 0.05, 0.02
    c_star = 1.0 / np.sqrt(15.0)
    res = gordon_lense_thirring_metric(
        r=r,
        theta=theta,
        m_tilde=m_tilde,
        a_tilde=a_tilde,
        c_star=c_star,
    )
    assert res["lorentzian_signature"] is True
    # ||V||^2 = -1 + O(a_tilde^2) -> desviación muy pequeña para a_tilde=0.02
    assert res["norm_deviation_o_a2"] < 1e-4
    # Producto g_{mu alpha} g^{alpha nu} == I_4
    ident = res["g_cov"] @ res["g_inv"]
    assert np.allclose(ident, np.eye(4), atol=1e-12)
    # Arrastre de marco Lense-Thirring g_{t phi} = -2*(1 - c_*^2)*m_tilde*a_tilde*sin^2(theta)/r
    expected_gtphi = -2.0 * (1.0 - c_star ** 2) * m_tilde * a_tilde * (np.sin(theta) ** 2) / r
    assert res["frame_dragging_gtphi"] < 0.0
    assert np.isclose(res["frame_dragging_gtphi"], expected_gtphi, atol=1e-12)


def test_biyig_cavity_gordon_coupling_phase_and_drag() -> None:
    cfg = GordonLenseThirringConfig(finesse=1000.0, cavity_length_m=50e-6)
    res = biyig_cavity_gordon_coupling(delta_mu_ratio=1e-7, cfg=cfg)
    assert res["lorentzian_signature"] is True
    assert res["n_eff_mod"] > res["n_eff_0"]
    assert res["delta_c_star"] < 0.0
    assert res["cavity_phase_shift_rad"] > 0.0


def test_ecsu_ks_fourier_probe_guard_and_hypothesis_bounds() -> None:
    # Por defecto debe bloquearse explícitamente
    blocked = evaluate_ecsu_ks_fourier_probe(ECSUKSFourierConfig())
    assert blocked["status"] == "BLOCKED_HYPOTHESIS_GUARD"

    # Con activación explícita devuelve el estado de hipótesis y h_GR diminuto
    active = evaluate_ecsu_ks_fourier_probe(ECSUKSFourierConfig(enable_hypothesis_probe=True))
    assert active["status"] == "HYPOTHESIS_PROBE_ONLY"
    assert active["experimental_validation"] is False
    assert active["h_gr_standard_tabletop"] < 1e-30
    assert active["h_torsion_hypothesis"] >= 0.0
