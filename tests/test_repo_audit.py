"""Pruebas unitarias de estructura, etiquetas de evidencia y auditoria pre-commit."""

import csv
from src.bots.repo_auditor import ROOT, run_audit


def test_required_root_files_exist() -> None:
    expected = [
        ROOT / "README.md",
        ROOT / "LICENSE",
        ROOT / ".gitignore",
        ROOT / ".env.example",
        ROOT / "CITATION.cff",
        ROOT / "pyproject.toml",
        ROOT / "docs" / "documento_tecnico_base.md",
        ROOT / "data" / "parametros_simbolicos.csv",
        ROOT / "data" / "fuentes_abiertas_verificadas.csv",
        ROOT / "src" / "bots" / "repo_auditor.py",
        ROOT / "src" / "bots" / "open_science_fetcher.py",
    ]
    missing = [p.relative_to(ROOT).as_posix() for p in expected if not p.exists()]
    assert not missing, f"Faltan archivos esenciales: {missing}"


def test_verified_open_sources_and_hecho_params() -> None:
    sources_csv = ROOT / "data" / "fuentes_abiertas_verificadas.csv"
    with sources_csv.open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) >= 8
    assert all(r["estado_verificacion"] == "VERIFICADO_ABIERTA" for r in rows)

    params_csv = ROOT / "data" / "parametros_simbolicos.csv"
    with params_csv.open("r", encoding="utf-8", newline="") as fh:
        param_rows = {r["variable"]: r for r in csv.DictReader(fh)}
    for key in (
        "tiempo_relajacion_bec",
        "magnetizacion_saturacion_biyig",
        "corriente_critica_bec",
        "longitud_onda",
    ):
        assert param_rows[key]["estado_evidencia"] == "[HECHO]"


def test_precommit_audit_passes() -> None:
    verdict, issues = run_audit()
    assert verdict == "PASS", f"Auditoria bloqueada: {issues}"
