# Guía de Especificaciones para Solicitud de Presupuestos — Proyecto 2 (Cavidad Fabry-Pérot sobre Bi:YIG)

**Objetivo:** Establecer los requisitos mínimos de ingeniería que deben cumplir los componentes comerciales (espejos, espaciador térmico, actuador piezoeléctrico y controlador eléctrico) para la cavidad Fabry-Pérot del **Proyecto 2** (`[MODELO]`), listos para contrastar con hojas de datos reales de proveedores ópticos.

---

## 1. Parámetros Físicos Base del Diseño

* `[HECHO]` **Longitud de onda de trabajo:** $\lambda_0 = 532\text{ nm}$ ($5{,}32 \times 10^{-7}\text{ m}$).
* `[HECHO]` **Rango de longitud de cavidad:** $L_{\text{cav}} \in [10\ \mu\text{m},\ 100\ \mu\text{m}]$.
* `[HECHO]` **Finura objetivo inicial:** $F \ge 1000$ (ancho de resonancia $\text{FWHM} = \lambda_0 / (2F) = 266{,}0\text{ pm}$).
* `[MODELO]` **Umbral de detección Lock-in:** $\Delta\varphi_{\text{min}} \ge 10^{-4}\text{ rad}$ con estabilidad mecánica residual $\delta L_{\text{rms}} \le 100\text{ fm rms}$ en banda de detección.

---

## 2. Requisitos Mínimos por Componente (`[MODELO]`)

### A. Espejos Dieléctricos a $532\text{ nm}$
La reflectividad mínima requerida por espejo depende directamente de las pérdidas ópticas por vuelta dentro de la cavidad (absorción + dispersión en la película de **Bi:YIG** e interfaces):

| Pérdidas por vuelta (`roundtrip_loss`) | Reflectividad mínima para $F = 1000$ | Viabilidad de $F = 10\,000$ |
| :--- | :--- | :--- |
| **`0,00 %`** (límite ideal sin muestra) | $R \ge 99{,}6863\%$ | $R \ge 99{,}9686\%$ |
| **`0,05 %`** | $R \ge 99{,}7362\%$ | **Físicamente imposible** (pérdida $>$ límite) |
| **`0,10 %`** (referencia conservadora) | **$R \ge 99{,}7861\%$** | **Físicamente imposible** (pérdida $>$ límite) |
| **`0,20 %`** | $R \ge 99{,}8861\%$ | **Físicamente imposible** (pérdida $>$ límite) |

* **Especificación recomendada para pedir presupuesto:** Espejos planos o cóncavos con recubrimiento dieléctrico de alta reflectividad (HR) centrado en **$532\text{ nm}$**, con **$R \ge 99{,}85\%$** y bajas pérdidas de absorción/dispersión ($\le 0{,}05\%$ por superficie).
* **Espesor de película recomendado (`[MODELO]`):** Si la película de **Bi:YIG** tiene absorción moderada ($\alpha_{\text{opt}} \approx 500\text{ m}^{-1}$, `[NO_CONFIRMADO: alpha_opt_biyig_532nm]`), el espesor óptimo que maximiza el desplazamiento de fase ($\approx 1{,}66 \times 10^{-4}\text{ rad}$) manteniendo $F \ge 1000$ se sitúa en torno a **$1{,}14\ \mu\text{m}$** (frente a $20\text{ nm}$, que genera $\approx 4{,}5 \times 10^{-6}\text{ rad}$, por debajo del umbral Lock-in).

### B. Espaciador / Montura Térmica ($L_{\text{sp}} = 10\text{ mm}$)
* **Material recomendado:** **ULE** (vidrio de expansión ultra-baja) o **Zerodur** ($\alpha_{\text{th}} \approx 3{,}0 \times 10^{-8}\text{ K}^{-1}$), que permite un margen térmico en banda de **$\Delta T_{\text{max}} \le 333{,}33\ \mu\text{K rms}$** para no superar $\delta L_{\text{rms}} = 100\text{ fm}$.
* **Alternativa secundaria:** **Invar-36** ($\alpha_{\text{th}} \approx 1{,}2 \times 10^{-6}\text{ K}^{-1}$), pero exige control térmico 40 veces más estricto ($\Delta T_{\text{max}} \le 8{,}33\ \mu\text{K rms}$).
* **Descartado para lazo abierto:** Aluminio o latón estándar ($\Delta T_{\text{max}} < 0{,}5\ \mu\text{K rms}$).

### C. Actuador Piezoeléctrico y Controlador (Driver)
Asumiendo una ganancia piezoeléctrica nominal de referencia $d_{\text{piezo}} = 10\text{ nm/V}$ (`[NO_CONFIRMADO: d_piezo]`):
* **Paso / resolución incremental mínima:** **$\le 13{,}3\text{ pm}$** (5 % del FWHM de $266\text{ pm}$ a $F = 1000$).
* **Ruido eléctrico del driver en banda Lock-in:** **$\le 10{,}0\ \mu\text{V}_{\text{rms}}$** (si la ganancia del actuador elegido fuera mayor, p. ej. $50\text{ nm/V}$, el ruido exigido al driver baja proporcionalmente a $\le 2{,}0\ \mu\text{V}_{\text{rms}}$).

---

## 3. Verificación Instantánea de Presupuestos Recibidos

En cuanto un proveedor envíe una hoja de datos comercial (`[NO_CONFIRMADO: proveedor]`), sustituye sus valores reales en el verificador automático del repositorio (`check_datasheet`):

```bash
python -m src.bots.check_datasheet \
  --material ULE/Zerodur \
  --spacer-length-mm 10 \
  --mirror-r 99.85 \
  --roundtrip-loss-pct 0.10 \
  --piezo-gain-nm-v 10 \
  --driver-noise-uv 5 \
  --piezo-step-pm 10 \
  --strict
```

Si la terminal devuelve **código de salida `0`** y todos los apartados marcan **`CUMPLE`**, el conjunto cumple los márgenes del diseño para $F = 1000$.
