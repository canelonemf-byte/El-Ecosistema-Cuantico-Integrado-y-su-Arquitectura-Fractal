"""Pruebas unitarias para el barrido paramétrico de cavidad Fabry-Perot (1.9 GHz y 2.9 GHz)."""

import numpy as np

from src.chem_bio_meta.cavity_phase_sweep import (
    PHASE_THRESHOLD_RAD,
    FabryPerotSweepConfig,
    cavity_fwhm_displacement_m,
    fabry_perot_phase_shift_rad,
    finesse_stability_margin_sweep,
    minimum_detectable_modulation_ratio,
    lab_stability_requirements,
    run_frequency_and_cavity_sweep,
)


def test_fabry_perot_phase_scaling_and_threshold() -> None:
    cfg = FabryPerotSweepConfig(finesse=1000.0, eps_rel=15.0)
    phi_10 = float(fabry_perot_phase_shift_rad(1e-7, 10e-6, cfg))
    phi_100 = float(fabry_perot_phase_shift_rad(1e-7, 100e-6, cfg))
    assert np.isclose(phi_100, 10.0 * phi_10)

    min_ratio_100um = minimum_detectable_modulation_ratio(100e-6, PHASE_THRESHOLD_RAD, cfg)
    phi_check = float(fabry_perot_phase_shift_rad(min_ratio_100um, 100e-6, cfg))
    assert np.isclose(phi_check, PHASE_THRESHOLD_RAD)


def test_frequency_sweep_peaks_at_yig_and_biyig() -> None:
    res = run_frequency_and_cavity_sweep()
    freqs = res["freqs_ghz"]
    abs_yig = res["abs_chi_yig"]
    abs_biyig = res["abs_chi_biyig"]

    f_peak_yig = float(freqs[int(np.argmax(abs_yig))])
    f_peak_biyig = float(freqs[int(np.argmax(abs_biyig))])
    assert np.isclose(f_peak_yig, 1.9, atol=0.01)
    assert np.isclose(f_peak_biyig, 2.9, atol=0.01)


def test_finesse_margin_and_fwhm_tradeoff() -> None:
    f_vals = np.array([1000.0, 2500.0, 5000.0, 10000.0])
    fwhm = cavity_fwhm_displacement_m(f_vals)
    assert np.isclose(fwhm[0] / fwhm[-1], 10.0)

    # Con deriva nula, el SNR escala linealmente 10x entre F=1000 y F=10000
    ideal = finesse_stability_margin_sweep(f_vals, residual_length_jitter_m=0.0)
    assert np.isclose(ideal["snr_linear"][-1] / ideal["snr_linear"][0], 10.0)

    # Con deriva piezo/térmica residual, el ruido total crece con F y satura el SNR
    noisy = finesse_stability_margin_sweep(f_vals, residual_length_jitter_m=2e-12)
    assert np.all(noisy["cavity_drift_rad"][1:] > noisy["cavity_drift_rad"][:-1])
    assert noisy["snr_linear"][-1] < ideal["snr_linear"][-1]


def test_lab_stability_requirements_scaling() -> None:
    req_100 = lab_stability_requirements(
        target_jitter_m=100e-15,
        spacer_length_m=10e-3,
        alpha_th_k_inv=1.2e-6,
        piezo_gain_m_v=10e-9,
        finesse=1000.0,
    )
    req_10 = lab_stability_requirements(
        target_jitter_m=10e-15,
        spacer_length_m=10e-3,
        alpha_th_k_inv=1.2e-6,
        piezo_gain_m_v=10e-9,
        finesse=10000.0,
    )
    assert np.isclose(req_100["delta_t_max_k"], 10.0 * req_10["delta_t_max_k"])
    assert np.isclose(req_100["piezo_v_noise_max_v"], 10e-6)
    assert np.isclose(req_10["recommended_step_m"] * 1e12, 1.33, atol=0.05)


def test_bls_and_cavity_coupled_noise_budget_materials() -> None:
    from src.chem_bio_meta.cavity_phase_sweep import bls_and_cavity_coupled_noise_budget

    f_vals = np.array([1000.0, 5000.0, 10000.0])  # [SIMULACION_ILUSTRATIVA]
    ule = bls_and_cavity_coupled_noise_budget(
        finesse_values=f_vals,
        delta_t_band_k=2e-4,      # 200 uK [SIMULACION_ILUSTRATIVA]
        alpha_th_k_inv=3.0e-8,    # ULE / Zerodur [SIMULACION_ILUSTRATIVA]
    )
    invar = bls_and_cavity_coupled_noise_budget(
        finesse_values=f_vals,
        delta_t_band_k=2e-4,      # 200 uK [SIMULACION_ILUSTRATIVA]
        alpha_th_k_inv=1.2e-6,    # Invar-36 [SIMULACION_ILUSTRATIVA]
    )
    assert ule["delta_l_th_m"] < invar["delta_l_th_m"]
    assert np.all(ule["combined_snr_db"] > invar["combined_snr_db"])
    assert np.all(ule["combined_snr_db"] <= ule["bls_base_snr_db"] + 1e-9)


def test_mount_materials_comparison_and_mirror_reflectivity() -> None:
    from src.chem_bio_meta.cavity_phase_sweep import (
        compare_mount_materials,
        minimum_mirror_reflectivity,
    )

    r_1000 = minimum_mirror_reflectivity(1000.0, roundtrip_loss=0.0)
    r_10000 = minimum_mirror_reflectivity(10000.0, roundtrip_loss=0.0)
    assert 0.996 < r_1000 < 0.998
    assert r_10000 > 0.9996

    rows = compare_mount_materials()
    ule_1000 = next(r for r in rows if r["material"] == "ULE/Zerodur" and r["finesse"] == 1000.0)
    invar_1000 = next(r for r in rows if r["material"] == "Invar-36" and r["finesse"] == 1000.0)
    assert np.isclose(ule_1000["delta_t_max_k"] / invar_1000["delta_t_max_k"], 40.0)


def test_biyig_thickness_loss_tradeoff_optimal_regime() -> None:
    from src.chem_bio_meta.cavity_phase_sweep import biyig_thickness_loss_tradeoff

    thicknesses = np.linspace(20e-9, 5.1e-6, 100)  # [SIMULACION_ILUSTRATIVA]
    res = biyig_thickness_loss_tradeoff(
        thicknesses,
        alpha_opt_m_inv=500.0,
        mirror_reflectivity=0.9985,
        fixed_roundtrip_loss=0.0005,
    )
    assert res["alpha_opt_status"] == "[NO_CONFIRMADO: alpha_opt_biyig_532nm]"
    assert res["effective_finesse"][0] > res["effective_finesse"][-1]
    assert res["film_roundtrip_loss"][-1] > res["film_roundtrip_loss"][0]
    assert res["optimal_thickness_f1000_m"] is not None
    assert 20e-9 <= float(res["optimal_thickness_f1000_m"]) <= 5.1e-6
