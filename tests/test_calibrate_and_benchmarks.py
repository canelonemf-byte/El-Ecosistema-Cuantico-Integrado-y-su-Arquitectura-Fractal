"""Pruebas unitarias para calibrate_biyig y run_all_benchmarks."""

import contextlib
import io
import json

from src.bots.calibrate_biyig import (
    alpha_from_transmittance,
    calibrate_biyig_sample,
    compare_probe_wavelengths,
    main as calibrate_main,
)
from src.bots.run_all_benchmarks import main as bench_main, run_all_benchmarks


def test_alpha_from_transmittance_and_calibration_regimes() -> None:
    alpha_high = alpha_from_transmittance(0.999, 20e-9)
    assert 49900.0 < alpha_high < 50100.0

    # Con T=0.999 en 20 nm, no alcanza F>=1000 a 532 nm (F_max ~ 785)
    res_high = calibrate_biyig_sample(transmittance=0.999, thickness_m=20e-9)
    assert res_high["reaches_f1000"] is False
    assert 780.0 < res_high["f_max"] < 790.0

    # Con alpha=500 m^-1 si llega a F>=1000 en ~1140 nm
    res_mod = calibrate_biyig_sample(alpha_opt_m_inv=500.0)
    assert res_mod["reaches_f1000"] is True
    assert 1100.0 < res_mod["optimal_thickness_f1000_nm"] < 1200.0

    comp = compare_probe_wavelengths(alpha_opt_m_inv=500.0)
    assert [row["lambda_probe_nm"] for row in comp] == [532.0, 1064.0, 1550.0]

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = calibrate_main(["--transmittance", "0.999", "--thickness-nm", "20", "--compare-wavelengths", "--json"])
    assert rc == 0
    payload = json.loads(buf.getvalue())
    assert payload["calibration"]["reaches_f1000"] is False
    assert len(payload["wavelength_comparison"]) == 3


def test_run_all_benchmarks_fast_and_cli() -> None:
    report = run_all_benchmarks(n_shots=1000, n_trials=2, opt_iters=3)
    assert report["fabry_perot_ule_reference"]["overall_pass"] is True
    assert report["gordon_lense_thirring_analog"]["lorentzian_signature"] is True
    assert report["ecsu_ks_fourier"]["default_guard"]["status"] == "BLOCKED_HYPOTHESIS_GUARD"
    assert report["quantum_ic_zne_and_optimizer"]["real_hardware"]["status"] == "BLOCKED_UNCONFIRMED_HARDWARE"

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = bench_main(["--fast"])
    assert rc == 0
    out = buf.getvalue()
    assert "BENCHMARK UNIFICADO" in out
    assert "IC-ZNE" in out


def test_cli_help_formatting_python314_safe() -> None:
    from src.bots.calibrate_biyig import build_parser as cal_parser
    from src.bots.check_datasheet import build_parser as ds_parser
    from src.bots.run_all_benchmarks import build_parser as bench_parser

    for builder in (cal_parser, ds_parser, bench_parser):
        help_text = builder().format_help()
        assert "usage:" in help_text.lower()
