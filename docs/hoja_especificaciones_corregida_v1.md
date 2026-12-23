# Hoja de Especificaciones Corregida (`v1`) — Ecosistema Cuántico-Fractal

**Repositorio destino:** `El-Ecosistema-Cuantico-Integrado-y-su-Arquitectura-Fractal`  
**Autoría:** Lázaro López Paz (El Prat de Llobregat, Barcelona, España)  
**Propósito:** Unificar los parámetros numéricos, corregir discrepancias detectadas en la auditoría técnica y separar explícitamente las escalas físicas verificables (`[HECHO]` / `[MODELO]`) de las extensiones pendientes (`[HIPÓTESIS]` / `[NO_CONFIRMADO]`).

---

## 1. Dinámica Excitónica FMO y Benchmark ML (`heom_fmo_audit.py`)

* **`[MODELO]` Constantes de conversión física:** $\text{CM\_TO\_RADPS} = 0{,}188365\ \text{rad}\cdot\text{ps}^{-1}/\text{cm}^{-1}$ y $\text{K\_TO\_CM} = 0{,}6950348\ \text{cm}^{-1}/\text{K}$.
* **`[MODELO]` Criterio de código limpio:** Se prohíbe el uso de bloques `except Exception: pass` con relleno aleatorio (`rng.uniform()`). El motor numérico (`NumPy`/`SciPy`) debe garantizar positividad de la matriz densidad $\rho(t)$ y conservación de traza $\text{Tr}(\rho) + P_{\text{RC}} = 1$.
* **`[MODELO]` Métricas auditadas frente a valores preliminares:**
  * **Benchmark ML desacoplado (`N = 1000` muestras, sin fuga de datos):** Se adopta la métrica auditada **`ΔF1 = +0,0040`** (`F1_HEOM = 0,4414` vs. `F1_Markov = 0,4373`, por debajo del umbral de ventaja cuántica `0,02`), reemplazando el valor preliminar inflado (`ΔF1 = +0,3101`).
  * **Barrido ENAQT (`300 K`):** Se adopta como referencia auditada el régimen de acoplamiento al sumidero en torno a **`Γ_opt = 6,46 ps⁻¹`** (`P_RC ≈ 0,842`) en el modelo reducido `H_3x3`, frente al valor preliminar `8,13 ps⁻¹` cuya gráfica presentaba escala vertical `1e-14`.

---

## 2. Circuito Variacional VQE (`vqe_fractal_16q.py`)

* **`[MODELO]` Unificación de tamaño de circuito:**
  * **Modo Compacto Auditado (`7` cúbits):** Para pruebas rápidas de coherencia y comparación directa con la red excitónica FMO de 7 sitios.
  * **Modo Proyección NISQ (`16` cúbits):** Ansatz `TwoLocal` (`rotation_blocks='ry'`, `entanglement_blocks='cz'`, `reps=2`, `64` parámetros variacionales) ejecutado en simulación de vector de estado exacta (`NumPy`) y acoplado con mitigación **sZNE / IC-ZNE** (`λ ∈ {1, 3, 5}`).
* **`[MODELO]` Alcance del observable:** El operador `P3` (`IIZ` + `I*13`) se declara explícitamente como **prueba de concepto de observable local** y no como Hamiltoniano molecular completo.
* **`[NO_CONFIRMADO: backend_cuantico_objetivo]`:** La energía `E₀ = -3,5135 eV` (`95,59 %` de fidelidad) corresponde únicamente a simulación; no existe hardware fotónico físico de 16 cúbits validado en banco.

---

## 3. Hardware `CymaQuantum Resonator` (`cymaquantum_purcell_model.py`)

* **`[MODELO]` Efecto Purcell Inverso:**
  $$F_P = \frac{3}{4\pi^2} \left(\frac{\lambda_n}{n}\right)^3 \frac{Q}{V_{\text{eff}}} \cdot g_{\text{geom}}, \qquad \gamma_{\text{emisión}} = F_P \cdot \gamma_0$$
* **`[MODELO]` Separación obligatoria de escalas físicas:**
  1. **Etapa Macro-Acústica (`mm` / `Hz–kHz`):** Anillo concéntrico (`R_ext = 140,00 mm`, `R_int = 110,00 mm`, muescas `NOTCH_W = 2,5 mm`, `NOTCH_D = 1,0 mm`, paso `ARRAY_PITCH = 4,2 mm`). Su banda prohibida mecánica actúa en el rango acústico/ultrasónico (`~kHz–MHz`), **no** en `15 THz`.
  2. **Etapa Nanofotónica (`nm` / `THz`):** Cavidades con puntos cuánticos `InGaAs/GaAs` (`980 nm`) o microdiscos monocristalinos de **Bi:YIG** a **`1550 nm`** (`[HECHO]` `Q = 1,52 × 10⁵`, `0,05 dB/cm` según *arXiv:2609.22841*).
* **`[HECHO]` Advertencia de compatibilidad de sustrato SOI:** El silicio cristalino (`SOI`, banda prohibida `~1,12 eV`, corte `~1100 nm`) **absorbe fotones de `980 nm`**. Para guías de onda en silicio, se requiere operar en ventana de telecomunicaciones (`1550 nm`) o usar ventanas suspendidas/heterointegración III-V directa.
* **`[NO_CONFIRMADO: aislamento_acustico_45dB, q_factor_cymaquantum_real]`:** Pendientes de medición en prototipo físico.
