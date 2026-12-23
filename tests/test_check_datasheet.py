"""Pruebas unitarias para la herramienta CLI de verificación de hojas de datos (v12)."""

import contextlib
import io
import json
import numpy as np

from src.bots.check_datasheet import evaluate_datasheet, main


def test_evaluate_datasheet_reference_passes() -> None:
    res = evaluate_datasheet(
        alpha_th_k_inv=3.0e-8,
        spacer_length_m=10e-3,
        piezo_gain_m_v=10e-9,
        driver_noise_v=5.0e-6,
        piezo_step_m=10e-12,
        mirror_reflectivity=99.85,
        roundtrip_loss=0.001,
        finesse=1000.0,
        target_jitter_m=100e-15,
    )
    assert res["overall_pass"] is True
    assert np.isclose(res["requirements"]["r_mirror_min"] * 100.0, 99.7861, atol=1e-3)
    assert np.isclose(res["requirements"]["delta_t_max_k"] * 1e6, 333.33, atol=0.1)


def test_evaluate_datasheet_detects_non_compliant_hardware() -> None:
    res = evaluate_datasheet(
        driver_noise_v=25.0e-6,      # Excede el límite de 10 uV rms para 10 nm/V
        piezo_step_m=20e-12,       # Excede el límite de 13.30 pm
        mirror_reflectivity=99.5,  # Menor que 99.7861%
        roundtrip_loss=0.001,
    )
    assert res["overall_pass"] is False
    assert res["checks"]["driver_noise"]["passed"] is False
    assert res["checks"]["piezo_step"]["passed"] is False
    assert res["checks"]["mirror_reflectivity"]["passed"] is False


def test_cli_json_and_strict_exit_code() -> None:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc_ok = main(["--material", "ULE/Zerodur", "--mirror-r", "99.85", "--json"])
    payload = json.loads(buf.getvalue())
    assert rc_ok == 0
    assert payload["overall_pass"] is True

    buf_fail = io.StringIO()
    with contextlib.redirect_stdout(buf_fail):
        rc_fail = main(["--driver-noise-uv", "25", "--strict"])
    assert rc_fail == 1
