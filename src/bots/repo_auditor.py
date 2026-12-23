"""Auditor pre-commit unificado para BOT-GITHUB-05 y SUB-ORQ-AUDIT."""

from __future__ import annotations

import csv
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

FORBIDDEN_SUFFIXES = {".tmp", ".temp", ".bak", ".swp", ".swo", ".log", ".orig"}
FORBIDDEN_NAMES = {".env", "Thumbs.db", ".DS_Store"}
IGNORE_DIRS = {
    ".git", ".venv", "venv", "env", "__pycache__",
    ".pytest_cache", ".ruff_cache", ".mypy_cache",
}
EXPECTED_FILES = [
    ".gitignore",
    ".env.example",
    "LICENSE",
    "CITATION.cff",
    "README.md",
    "pyproject.toml",
    "docs/documento_tecnico_base.md",
    "docs/arquitectura_agentes.md",
    "docs/auditoria_precommit.md",
    "src/quantum_core/ansatz_hamiltonian.py",
    "src/quantum_core/variational_zne_simulator.py",
    "src/chem_bio_meta/coupled_models.py",
    "src/algorithms/hybrid_optimizer.py",
    "src/bots/repo_auditor.py",
    "src/bots/open_science_fetcher.py",
    "data/parametros_simbolicos.csv",
    "tests/test_dimensional_and_io.py",
    "tests/test_open_science_fetcher.py",
    "tests/test_repo_audit.py",
    "tests/test_coupled_variational_zne.py",
    ".github/workflows/ci.yml",
]


def iter_repo_files(base: Path) -> list[Path]:
    files: list[Path] = []
    for path in base.rglob("*"):
        if any(part in IGNORE_DIRS for part in path.parts):
            continue
        if path.is_file():
            files.append(path)
    return sorted(files)


def check_required_files(base: Path) -> list[str]:
    return [
        f"[LIMPIEZA_REPO] Falta archivo requerido: {rel}"
        for rel in EXPECTED_FILES
        if not (base / rel).exists()
    ]


def check_forbidden_files(files: list[Path], base: Path = ROOT) -> list[str]:
    issues: list[str] = []
    for path in files:
        rel = path.relative_to(base).as_posix()
        if path.name in FORBIDDEN_NAMES or path.suffix.lower() in FORBIDDEN_SUFFIXES:
            issues.append(f"[LIMPIEZA_REPO] Archivo prohibido detectado: {rel}")
    return issues


def check_exact_duplicates(files: list[Path], base: Path = ROOT) -> list[str]:
    seen_hashes: dict[str, str] = {}
    issues: list[str] = []
    for path in files:
        if path.name == "__init__.py" or path.stat().st_size == 0:
            continue
        rel = path.relative_to(base).as_posix()
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest in seen_hashes:
            issues.append(f"[LIMPIEZA_REPO] Duplicado exacto: {rel} == {seen_hashes[digest]}")
        else:
            seen_hashes[digest] = rel
    return issues


def check_parameters_csv(csv_path: Path) -> list[str]:
    issues: list[str] = []
    if not csv_path.exists():
        return ["[UNIDADES_SI] Falta data/parametros_simbolicos.csv"]

    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))

    if len(rows) < 2:
        return ["[UNIDADES_SI] data/parametros_simbolicos.csv sin filas de parametros"]

    tag_re = re.compile(r"^\[?(HECHO|MODELO|HIPÓTESIS|HIPOTESIS|NO_CONFIRMADO(?::\s*[^\]]+)?)\]?$")
    for idx, cols in enumerate(rows[1:], start=2):
        if len(cols) < 6:
            issues.append(f"[UNIDADES_SI] Fila incompleta en parametros_simbolicos.csv:{idx}")
            continue
        var_name, _, unit, evidence, val, _ = [c.strip() for c in cols[:6]]
        if not unit:
            issues.append(f"[UNIDADES_SI] Variable '{var_name}' sin unidad SI/adim (linea {idx})")
        match = tag_re.match(evidence)
        if not match:
            issues.append(f"[EVIDENCIA] Etiqueta invalida '{evidence}' en '{var_name}' (linea {idx})")
        elif "NO_CONFIRMADO" in val and not match.group(1).startswith("NO_CONFIRMADO"):
            issues.append(f"[EVIDENCIA] '{var_name}' tiene valor NO_CONFIRMADO pero etiqueta '{evidence}'")
    return issues


def check_markdown_tags(md_files: list[Path], base: Path = ROOT) -> list[str]:
    issues: list[str] = []
    tag_pattern = re.compile(r"\[(HECHO|MODELO|HIPÓTESIS|HIPOTESIS|NO_CONFIRMADO(?::[^\]]+)?)\]")
    for path in md_files:
        rel = path.relative_to(base).as_posix()
        text = path.read_text(encoding="utf-8")
        if rel.startswith("docs/") and not tag_pattern.search(text):
            issues.append(f"[EVIDENCIA] Documento sin etiquetas de evidencia reconocidas: {rel}")
    return issues


def run_audit(base_dir: str | Path = ROOT) -> tuple[str, list[str]]:
    base = Path(base_dir).resolve()
    files = iter_repo_files(base)
    issues: list[str] = []
    issues.extend(check_required_files(base))
    issues.extend(check_forbidden_files(files, base))
    issues.extend(check_exact_duplicates(files, base))
    issues.extend(check_parameters_csv(base / "data" / "parametros_simbolicos.csv"))
    issues.extend(check_markdown_tags([f for f in files if f.suffix.lower() == ".md"], base))
    verdict = "PASS" if not issues else "BLOCK"
    return verdict, issues


def audit_repository(root_dir: str = ".") -> dict:
    """Interfaz compatible con versiones anteriores."""
    verdict, issues = run_audit(root_dir)
    return {
        "issues": issues,
        "verdict": verdict,
        "passed": verdict == "PASS",
    }


if __name__ == "__main__":
    verdict, findings = run_audit()
    print(f"VEREDICTO_PRECOMMIT: {verdict}")
    for item in findings:
        print(f" - {item}")
    raise SystemExit(0 if verdict == "PASS" else 1)
