# Ficha de Especificaciones de Laboratorio: Estabilidad Térmica y Control Piezoeléctrico

**Proyecto:** Acoplamiento Cuántico-Multiescala (Cavidad Fabry-Pérot sobre Bi:YIG)  
**Autoría base:** Lázaro López Paz (El Prat de Llobregat, Barcelona, España)  
**Objetivo de ingeniería:** Mantener la deriva mecánica/térmica residual en banda de detección Lock-in por debajo de $\delta L_{\text{rms}} \le 100\text{ fm rms}$ ($F = 1000$) y $\le 10\text{ fm rms}$ ($F = 10\,000$).

---

## 1. Base Física y Parámetros de Referencia

* `[HECHO]` **Longitud de onda de sonda BLS/óptica:** $\lambda_0 = 532\text{ nm}$ ($5{,}32 \times 10^{-7}\text{ m}$).
* `[HECHO]` **Cavidad Fabry-Pérot:** Finura $F > 1000$ y longitud ajustable $L_{\text{cav}} \in [10\ \mu\text{m}, 100\ \mu\text{m}]$.
* `[MODELO]` **Ventana de bloqueo de resonancia (FWHM):** $\Delta L_{\text{FWHM}} = \lambda_0 / (2F)$, equivalente a $266\text{ pm}$ para $F = 1000$ y $26{,}6\text{ pm}$ para $F = 10\,000$.
* `[MODELO]` **Lazo de control requerido:** Mesa de aislamiento vibratorio activo, realimentación PID con actuador piezoeléctrico de resolución sub-nanométrica y detección síncrona Lock-in a la frecuencia de modulación Floquet $\Omega$.

---

## 2. Requisitos de Estabilidad Térmica en Banda ($\Delta T_{\text{rms}}$)

`[MODELO]` La expansión térmica lineal de un espaciador o montura de longitud efectiva $L_{\text{sp}}$ y coeficiente $\alpha_{\text{th}}$ sigue $\delta L_{\text{th}} = \alpha_{\text{th}} L_{\text{sp}} \Delta T_{\text{rms}}$, por lo que el límite térmico en banda sin saturar el umbral $\delta L_{\text{max}}$ es:

$$\Delta T_{\text{max}} = \frac{\delta L_{\text{max}}}{\alpha_{\text{th}}\, L_{\text{sp}}}$$

*(Nota: los valores de $\alpha_{\text{th}}$ y $L_{\text{sp}}$ son parámetros ilustrativos de ingeniería `[NO_CONFIRMADO: \alpha_{\text{th}}, L_{\text{sp}}]`).*

| Material de montura / espaciador | $\alpha_{\text{th}}$ ($\text{K}^{-1}$) | $\Delta T_{\text{max}}$ ($L_{\text{sp}}=50\ \mu\text{m}$, $100\text{ fm}$) | $\Delta T_{\text{max}}$ ($L_{\text{sp}}=10\text{ mm}$, $100\text{ fm}$) | $\Delta T_{\text{max}}$ ($L_{\text{sp}}=10\text{ mm}$, $10\text{ fm}$) |
| :--- | :--- | :--- | :--- | :--- |
| **ULE / Zerodur** | $3{,}0 \times 10^{-8}$ | $66{,}7\text{ mK}$ | $333\ \mu\text{K}$ | $33{,}3\ \mu\text{K}$ |
| **Invar-36** | $1{,}2 \times 10^{-6}$ | $1{,}67\text{ mK}$ | $8{,}33\ \mu\text{K}$ | $0{,}83\ \mu\text{K}$ |
| **Sustrato YIG / GGG** | $9{,}0 \times 10^{-6}$ | $222\ \mu\text{K}$ | $1{,}11\ \mu\text{K}$ | $0{,}11\ \mu\text{K}$ |
| **Aluminio** | $2{,}3 \times 10^{-5}$ | $87{,}0\ \mu\text{K}$ | $0{,}43\ \mu\text{K}$ | $0{,}043\ \mu\text{K}$ |

**Conclusión térmica:** En lazo abierto (DC), una montura estándar de $10\text{ mm}$ de aluminio exigiría estabilidad sub-microkelvin ($0{,}43\ \mu\text{K}$), inviable sin control activo. Por ello es obligatorio emplear **espaciadores de ultra-baja expansión (ULE/Zerodur o Invar)** combinados con **lazo PID piezoeléctrico** que absorba la deriva térmica lenta ($< 1\text{ Hz}$) mientras el **Lock-in** mide a la frecuencia de bombeo $\Omega$.

---

## 3. Requisitos de Control Piezoeléctrico y Electrónica (`[MODELO]`)

Asumiendo una sensibilidad piezoeléctrica ilustrativa $d_{\text{piezo}} = 10\text{ nm/V}$ (`[NO_CONFIRMADO: d_{\text{piezo}}]`), el ruido de tensión en la banda del Lock-in ($\Delta f_{\text{LI}}$) debe cumplir $V_{\text{noise,max}} = \delta L_{\text{max}} / d_{\text{piezo}}$:

| Régimen de finura | Objetivo $\delta L_{\text{rms}}$ | Ancho FWHM ($\lambda_0/2F$) | Paso máximo de ajuste ($\le 5\%$ FWHM) | Ruido máx. del driver piezoeléctrico |
| :--- | :--- | :--- | :--- | :--- |
| **Fase inicial ($F = 1000$)** | $\le 100\text{ fm rms}$ | $266{,}0\text{ pm}$ | $\le 13{,}3\text{ pm}$ | $\le 10{,}0\ \mu\text{V}_{\text{rms}}$ en banda |
| **Alta finura ($F = 10\,000$)** | $\le 10\text{ fm rms}$ | $26{,}6\text{ pm}$ | $\le 1{,}33\text{ pm}$ | $\le 1{,}0\ \mu\text{V}_{\text{rms}}$ en banda |

* **Recomendación de diseño:** Un actuador piezoeléctrico con resolución de paso grueso sub-nanométrica ($0{,}1\text{ nm}$) es suficiente para alinear $F = 1000$, pero para $F = 10\,000$ requiere etapa analógica continua o DAC de alta resolución ($\ge 20\text{ bits}$ con divisor de tensión y filtro pasa-bajos) para no saltar fuera del pico de $26{,}6\text{ pm}$.

---

## 4. Veredicto de Viabilidad

* `[HECHO]` La detección síncrona Lock-in, la mesa de aislamiento vibratorio y la realimentación PID piezoeléctrica están contempladas en la arquitectura base del proyecto.
* `[NO_CONFIRMADO: \alpha_{\text{th}}, L_{\text{sp}}, d_{\text{piezo}}, \delta L_{\text{rms}}]` Los valores concretos de ruido en banda y deriva deben caracterizarse en banco óptico antes de escalar la cavidad por encima de $F = 1000$.
