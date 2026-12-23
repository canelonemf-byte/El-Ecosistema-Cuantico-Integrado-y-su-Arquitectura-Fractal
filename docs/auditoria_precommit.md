# Registro de Auditoría Pre-Commit (`SUB-ORQ-AUDIT` + `BOT-GITHUB-05`)

`[MODELO]` Cada revisión previa a `git commit` evalúa 4 bloques obligatorios: `UNIDADES_SI`, `EVIDENCIA`, `ECUACIONES` y `LIMPIEZA_REPO`.

| Bloque | Archivo / Variable | Estado | Acción / Observación |
|---|---|---|---|
| `UNIDADES_SI` | `data/parametros_simbolicos.csv` | `OK` | 37 variables con unidad SI o `1`; parámetros experimentales de YIG/Bi:YIG actualizados a `[HECHO]` en SI. |
| `EVIDENCIA` | `docs/*.md`, `README.md`, `data/fuentes_abiertas_verificadas.csv` | `OK` | 8 fuentes abiertas verificadas con licencia explícita; uso estricto de `[HECHO]`, `[MODELO]`, `[HIPÓTESIS]`, `[NO_CONFIRMADO]`. |
| `ECUACIONES` | `docs/documento_tecnico_base.md`, `src/**/*.py` | `OK` | Delimitadores LaTeX válidos, consistencia SI y separación ideal / ruido + ZNE / hardware real. |
| `LIMPIEZA_REPO` | Árbol completo | `OK` | Sin archivos temporales, sin `.env` real y sin duplicados exactos no vacíos. |

* **Veredicto actual:** `PASS` (validado automáticamente por `src/bots/repo_auditor.py` y `tests/`).
* **Modo de ejecución cuántica:** Simulación clásica/híbrida (`SIMULATION_IDEAL` y `SIMULATION_NOISY_ZNE`; hardware real `[NO_CONFIRMADO: backend_cuantico_objetivo]`).
* **Parámetros experimentales promovidos a `[HECHO]` (v5):** `\lambda_0 = 5.32e-7 m`, `\tau = 1.3e-7 s`, `n_0 = 8e24 m^-3`, `g_{\text{BEC}} = 7e-52 J*m^3`, `d_{\text{Bi:YIG}} = 2.0e-8 m`, `\mu_0 H_a = 0.167 T`, `\mu_0 M_s = 0.175 T`, `I_C = 1.3e-3 A`, `k_{\min} = 7.6e6 m^-1`.
* **Parámetros pendientes de validación experimental/hardware:** `[NO_CONFIRMADO: n_q]`, `[NO_CONFIRMADO: d_c]`, `[NO_CONFIRMADO: N_{\text{shots}}]`, `[NO_CONFIRMADO: LOD]`, `[NO_CONFIRMADO: T_2]`, `[NO_CONFIRMADO: \gamma_k]`, `[NO_CONFIRMADO: k_r]`, `[NO_CONFIRMADO: T_{\text{loc}}]`, `[NO_CONFIRMADO: c_a]`, `[NO_CONFIRMADO: c_0]`, `[NO_CONFIRMADO: \epsilon_{\text{ruido}}]`, `[NO_CONFIRMADO: \mu_0]`, `[NO_CONFIRMADO: \Delta\mu]`, `[NO_CONFIRMADO: \Omega]`, `[NO_CONFIRMADO: \omega_{\text{ref}}]`.
