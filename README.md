# El Ecosistema Cuántico Integrado y su Arquitectura Fractal

Marco científico y computacional que acopla **nanotecnología**, **metamateriales** (**Bi:YIG/GGG**, **CymaQuantum Resonator**), **óptica en cavidad Fabry-Pérot**, **gravedad analógica (métrica de Gordon)**, **dinámica excitónica FMO-HEOM/ENAQT** y **circuitos variacionales VQE con mitigación ZNE / IC-ZNE**.

> **Repositorio oficial:** `https://github.com/canelonemf-byte/El-Ecosistema-Cuantico-Integrado-y-su-Arquitectura-Fractal.git`  
> **Estado de ejecución cuántica:** Modo simulación clásica/híbrida (`SIMULATION_IDEAL`, `SIMULATION_NOISY_ZNE` y `SIMULATION_IC_ZNE`; hardware real `[NO_CONFIRMADO: backend_cuantico_objetivo]`).  
> **Autoría y base experimental:** **Lázaro López Paz** (El Prat de Llobregat, Barcelona, España), integrando literatura abierta revisada por pares y auditoría crítica de modelos.

## Criterio de Evidencia y Rigor Científico

Todo el contenido técnico, ecuaciones y parámetros de este repositorio se clasifica estrictamente en cuatro niveles:

* **`[HECHO]`**: principios físicos, matemáticos o resultados experimentales establecidos.
* **`[MODELO]`**: formulación matemática, simulación o arquitectura propuesta pendiente de validación experimental integrada.
* **`[HIPÓTESIS]`**: acoplamiento o desempeño esperado sujeto a verificación empírica.
* **`[NO_CONFIRMADO: <variable>]`**: parámetro físico, biológico o de hardware cuántico sin medición verificada asignada todavía.

## Arquitectura de Agentes y Bots (`ORQ-01` a `BOT-GITHUB-05`)

* **`ORQ-01`** (`SUB-ORQ-PLAN`, `SUB-ORQ-AUDIT`): coordinación, control de unidades SI y trazabilidad de evidencias.
* **`QMETA-02`** (`SUB-Q-CIRC`, `SUB-META-WAVE`): Hamiltonianos parametrizados $\hat{H}(\boldsymbol{\theta})$, circuito variacional **VQE (`7/16` cúbits)** con mitigación **ZNE / IC-ZNE** y respuesta electromagnética compleja.
* **`CHEMBIO-03`** (`SUB-CHEM-KIN`, `SUB-BIO-SENS`): dinámica excitónica **FMO-HEOM / ENAQT**, **CymaQuantum Resonator** (Efecto Purcell Inverso), cavidad Fabry-Pérot sobre **Bi:YIG** y métrica analógica de Gordon/Lense–Thirring.
* **`ALGMATH-04`** (`SUB-ALG-OPT`, `SUB-MATH-ANAL`): optimización híbrida cuántico-clásica acoplada a **IC-ZNE**, regularización logarítmica y estabilidad espectral.
* **`BOT-GITHUB-05`** (`SUB-BOT-REPO`, `SUB-BOT-DOC`): higiene de archivos, ingesta de fuentes abiertas (`OpenAlex CC0`, `arXiv API`), calibrador óptico (`calibrate_biyig.py`), verificador `check_datasheet` y validación pre-commit.

## Módulos y Documentación Principal

* `docs/hoja_especificaciones_corregida_v1.md`: unificación auditada de VQE (`7` vs. `16` cúbits), métricas FMO (`ΔF1 = +0,0040`, `Γ_opt = 6,46 ps⁻¹`) y separación de escalas macro-acústica / nanofotónica en *CymaQuantum*.
* `docs/documento_tecnico_integral_multiescala.pdf`: memoria técnica integral exportada a PDF con las 5 secciones del consorcio.
* `docs/especificaciones_compra_proyecto2.md`: guía de especificaciones para compra de componentes ópticos y piezoeléctricos.
* `src/quantum_core/`:
  * `heom_fmo_audit.py`: motor limpio Lindblad-FMO (`3` y `7` sitios) y barrido ENAQT en `NumPy/SciPy`.
  * `vqe_fractal_16q.py`: simulador `TwoLocal` (`ry + cz`, `reps=2`) de `7` y `16` cúbits con observable `P3` y mitigación ZNE.
  * `variational_zne_simulator.py` y `ansatz_hamiltonian.py`: simulador **ZNE / IC-ZNE** (*Pauli twirling*).
* `src/chem_bio_meta/`:
  * `cymaquantum_purcell_model.py`: factor de Purcell inverso y auditoría de escalas `mm/kHz` vs. `nm/THz` en sustrato `SOI`.
  * `cavity_phase_sweep.py`, `bls_microwave_coupling.py`, `gordon_kerr_analog.py`, `ecsu_ks_fourier_probe.py` (con guardia de hipótesis) y `coupled_models.py`.
* `src/algorithms/hybrid_optimizer.py`: optimizador híbrido con regularización logarítmica acoplado a **IC-ZNE**.
* `src/bots/`: `repo_auditor.py`, `open_science_fetcher.py`, `check_datasheet.py`, `calibrate_biyig.py` y `run_all_benchmarks.py`.

## Comandos Principales

```bash
# 1. Validación pre-commit y batería completa de pruebas
python3 src/bots/repo_auditor.py
PYTHONPATH=. pytest -v

# 2. Benchmark unificado de todo el ecosistema
python3 -m src.bots.run_all_benchmarks

# 3. Calibración óptica de Bi:YIG (532 nm vs 1550 nm) y verificación de hardware
python3 -m src.bots.calibrate_biyig --alpha-m-inv 1.15 --lambda-nm 1550 --compare-wavelengths
python3 -m src.bots.check_datasheet --material ULE/Zerodur --mirror-r 99.85 --driver-noise-uv 5 --piezo-step-pm 10 --compare-mounts
```

## Licencia y Citación

Este repositorio usa una **licencia dual**, detallada en [`LICENSE-DOCS.md`](LICENSE-DOCS.md):

* **Código fuente** (`src/`, `tests/`, `scripts/`, `deploy/`, `pyproject.toml`, `.github/workflows/`): licencia **MIT** (texto canónico en [`LICENSE`](LICENSE), `Copyright (c) 2026 Lázaro López Paz`).
* **Documentación, datos y parámetros simbólicos**: licencia **CC BY 4.0**. En concreto: los parámetros simbólicos de `data/parametros_simbolicos.csv`, los datos de `data/fuentes_abiertas_verificadas.csv`, y la documentación de `docs/`, `README.md`, `NOTICE.md` y `CITATION.cff` (ver [`LICENSE-DOCS.md`](LICENSE-DOCS.md), que conserva íntegro el aviso CC BY 4.0 anterior).

Los metadatos de citación están en `CITATION.cff`.

## Atribución y Autoría

- **Atribución de ideas de terceros:** Las referencias al marco teórico del **Dr. Jack Sarfatti** (en `src/chem_bio_meta/ecsu_ks_fourier_probe.py` y `docs/documento_tecnico_integral_multiescala.pdf`) se acreditan explícitamente a su autor como hipótesis de trabajo (`[HIPÓTESIS]` / `E0`). Ver [NOTICE.md](NOTICE.md).
- **Autoría:** Lázaro López Paz, El Prat de Llobregat, Barcelona, España, con asistencia de inteligencia artificial (investigador independiente). ORCID: [0000-0001-8601-1963](https://orcid.org/0000-0001-8601-1963).
