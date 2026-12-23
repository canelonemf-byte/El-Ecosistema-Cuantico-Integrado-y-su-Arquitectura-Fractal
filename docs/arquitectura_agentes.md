# Arquitectura de Agentes, Subagentes y Protocolo de Auditoría

| Agente | Subagentes | Responsabilidad Técnica | Entregable Asociado |
| :--- | :--- | :--- | :--- |
| `ORQ-01` | `SUB-ORQ-PLAN`, `SUB-ORQ-AUDIT` | Planificación multiescala y verificación de etiquetas `[HECHO]`/`[MODELO]`/`[HIPÓTESIS]`/`[NO_CONFIRMADO]`. | `README.md`, `docs/` |
| `QMETA-02` | `SUB-Q-CIRC`, `SUB-META-WAVE` | Hamiltoniano efectivo $\hat{H}(\boldsymbol{\theta}, t)$, métrica de Gordon y simulación híbrida (`[NO_CONFIRMADO: backend_cuantico]`). | `src/quantum_core/` |
| `CHEMBIO-03` | `SUB-CHEM-KIN`, `SUB-BIO-SENS` | Cinética logarítmica, susceptibilidad compleja y límite térmico en biosensado pasivo. | `src/chem_bio_meta/` |
| `ALGMATH-04` | `SUB-ALG-OPT`, `SUB-MATH-ANAL` | Bucle de optimización híbrida con regularización logarítmica adimensional y estabilidad en $\mathbb{C}$. | `src/algorithms/` |
| `BOT-GITHUB-05` | `SUB-BOT-REPO`, `SUB-BOT-DOC` | Auditoría pre-commit de unidades SI, prevención de duplicados y validación de repositorio. | `src/bots/`, `tests/`, `data/` |

## Protocolo de Auditoría Continua
1. Ningún parámetro marcado `[NO_CONFIRMADO]` puede sustituirse por cifras experimentales no verificadas.
2. Toda ecuación y función de coste debe mantener consistencia dimensional estricta en el Sistema Internacional (SI).
3. El auditor `src/bots/repo_auditor.py` bloquea la validación (`BLOCK`) si detecta archivos faltantes, duplicados o errores de esquema SI.
