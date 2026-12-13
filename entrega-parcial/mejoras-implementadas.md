# 3. Proyecto asignado — Mejoras Implementadas 
  
**Repositorio (fork):** [https://github.com/AlooXoX/Seismic_Data_Geosciences](https://github.com/AlooXoX/Seismic_Data_Geosciences)  
**Sitio publicado (GitHub Pages):** [https://alooxox.github.io/Seismic_Data_Geosciences/](https://alooxox.github.io/Seismic_Data_Geosciences/)

---

## 1. Levantamiento del sistema y verificación local

El observatorio sísmico es una aplicación estática (*buildless*) que ejecuta SQLite en el navegador mediante WebAssembly (`sql.js` 1.13.0) y *Web Workers*, sin requerir Docker ni servidor externo.

### Requisitos previos
* Git
* Python 3.10+ (con `numpy` para el script de evaluación cuantitativa de la Mejora 2)
* Node.js LTS (para las pruebas unitarias `.cjs` y el benchmark de la Mejora 1)

### Comandos para levantar el proyecto en local
```bash
git clone https://github.com/AlooXoX/Seismic_Data_Geosciences.git
cd Seismic_Data_Geosciences

# 1. Verificar integridad de catálogos y llaves de caché del frontend
python scripts/build_catalogs.py --verify-only
python scripts/refresh_sequence_assets.py --check
python scripts/check_links.py --scope artifact

# 2. Levantar el servidor web local
python -m http.server 8787 --bind 127.0.0.1 --directory system/dist
```

Abrir en el navegador:
* **Explorador principal y Explorador SQL:** `http://127.0.0.1:8787/`
* **Módulo de Secuencias (Explorador general con Mejora 2):** `http://127.0.0.1:8787/?workspace=sequences&view=explorer&region=mexico&cut=4.5&method=nn&weight=stratified_uncertainty&lang=es`

---

## 2. Mejora 1: Dimensiones geográficas (`countries`, `admin1_regions`), tabla `candidate_pairs` e índice compuesto en `sql-explorer.js`

* **Etiqueta (tag):** [`v-mejora-1`](https://github.com/AlooXoX/Seismic_Data_Geosciences/releases/tag/v-mejora-1) · [Ver archivos en `v-mejora-1`](https://github.com/AlooXoX/Seismic_Data_Geosciences/tree/v-mejora-1)

### 2.1 Dónde está el cambio
1. **`system/dist/sql-explorer.js` (`createDatabase`)**:
   * Se crearon las tablas relacionales de solo lectura `countries(country_id PRIMARY KEY, name_es, name_en)`, `admin1_regions(admin1_id PRIMARY KEY, country_id, region_name, FOREIGN KEY(country_id) REFERENCES countries(country_id))` y `candidate_pairs(pair_id PRIMARY KEY, ssn_record_key, usgs_record_key, delta_time_s, distance_km, delta_mag)`.
   * Se agregaron llaves foráneas desde `records(country_id)` hacia `countries` y desde `records(admin1_id)` hacia `admin1_regions` con `PRAGMA foreign_keys = ON;`.
   * Se añadió el índice compuesto `CREATE INDEX records_country_year_mag ON records(country_id, year, mag);` (junto con índices de cruce en `candidate_pairs`) antes de activar `PRAGMA query_only = ON;`.
2. **`system/dist/app.js` (`ensureCandidatePairs`, `syncAdminContext`, `getSQLContext`)**:
   * Automatiza la carga de `data/admin1-index.json` y `sequences/data/candidates_3_5.json` al cargar todos los catálogos o entrar al **Explorador SQL**, poblando `admin1_id` en los 287,936 registros e inyectando las tres nuevas tablas.
3. **`system/dist/sql-panel.js`**:
   * Expone las tres nuevas tablas en **Explorar el esquema de datos** y agrega consultas de ejemplo en el **Editor SQL avanzado**.
4. **`tests/test_sql_explorer.cjs` y `entrega-parcial/mejoras/benchmark_mejora1.cjs`**:
   * Verifican `PRAGMA foreign_key_check`, los 2,989 / 889 pares candidatos, el plan `EXPLAIN QUERY PLAN` y la mediana de ejecución en 60 corridas.

### 2.2 Cómo se ejecuta
* **Pruebas automatizadas y benchmark (Antes vs. Después):**
  ```bash
  node tests/test_sql_explorer.cjs
  node entrega-parcial/mejoras/benchmark_mejora1.cjs
  ```
* **En el navegador:** Entrar a `http://127.0.0.1:8787/` con los 4 catálogos seleccionados (`287,936` registros), abrir **Explorador SQL $\rightarrow$ Editor SQL avanzado** y ejecutar consultas `SELECT ... JOIN` sobre `countries`, `admin1_regions` y `candidate_pairs`.

### 2.3 Evidencia comparable del Antes y del Después (287,936 registros)

Resultados registrados en `entrega-parcial/mejoras/resultados_mejora1.json`:

| Métrica / Verificación | Antes (almacén base) | Después (Mejora 1 implementada) | Cambio observado |
| :--- | :--- | :--- | :--- |
| **Tablas pobladas en SQLite (`sql.js`)** | 3 (`catalogs`: 4, `records`: 287,936, `exact_membership`: 0) | **6** (+ `countries`: 50, `admin1_regions`: 747, `candidate_pairs`: 2,989) | **+3 tablas relacionales** |
| **Registros con `admin1_id` poblado** | `0` (`NULL` en carga inicial sin filtro estatal) | **`287,936 / 287,936`** (100 %) | **Cobertura completa** |
| **Violaciones en `PRAGMA foreign_key_check`** | Solo validaba `catalogue_id` | **`0` violaciones** (`catalogs`, `countries`, `admin1_regions`) | **Integridad referencial 100 %** |
| **Auditoría SQL de pares SSN–ComCat** | No consultable desde SQL | **`2,989` pares**, $\overline{\Delta M} = +0.1303$, **`889` pares** con $M \ge 4.5$ | **Coincide exactamente con el manuscrito R3** |
| **`EXPLAIN QUERY PLAN` (Consulta 1: `MEX`, `year >= 2010`, `mag >= 7.0`)** | `SEARCH records USING INDEX records_year (year>?)` | **`SEARCH records USING INDEX records_country_year_mag (country_id=? AND year>?)`** | **Usa índice compuesto y elimina un B-tree temporal** |
| **Mediana de tiempo de consulta (60 corridas)** | `79.420 ms` | **`10.326 ms`** | **Aceleración de 7.69× (-87.0 % tiempo)** |

### 2.4 Capturas de la Mejora 1 funcionando

![Mejora 1 — Reunión SQL con dimensiones geográficas y pares candidatos por estado](./evidencias/Mejora-1.1.png)
*Reunión en el Explorador SQL entre `candidate_pairs`, `records`, `admin1_regions` y `countries`, devolviendo nombres oficiales de entidad federativa (`Oaxaca`, `Chiapas`, `Guerrero`, `Baja California`, `Estado de Veracruz`, `Michoacán`).*

![Mejora 1 — Auditoría global de los 2,989 pares candidatos en SQL](./evidencias/Mejora-1.2.png)
*Comprobación directa en SQLite de los `2,989` pares candidatos, diferencia media $\Delta M = +0.1303$, `889` pares con $M \ge 4.5$ en ambas fuentes y distancia media de `16.77 km`.*

---

## 3. Mejora 2: Emparejamiento ponderado por incertidumbre epicentral (`horizontalError`) y peso $w$ estratificado por magnitud

* **Etiqueta (tag):** [`v-mejora-2`](https://github.com/AlooXoX/Seismic_Data_Geosciences/releases/tag/v-mejora-2) · [Ver archivos en `v-mejora-2`](https://github.com/AlooXoX/Seismic_Data_Geosciences/tree/v-mejora-2)

### 3.1 Dónde está el cambio
1. **`system/dist/sequences/nearest-parent.js` (`effectiveWeightedMag`, `candidate`, `lower`, `search`)**:
   * Extiende la métrica de Zaliapin–Ben-Zion y la cota inferior del **KD-tree esférico** para soportar el peso estratificado continuo por tramos `wRegime` ($4.5 \le M \le 5.2$ con $w_{\text{low}} = 1.3266$ y $M > 5.2$ con $w_{\text{high}} = 0.95$) en catálogos sin `mag_type` homogéneo (SSN), conservando paridad exacta con la búsqueda exhaustiva $O(N^2)$.
2. **`system/dist/sequences/app.js`, `system/dist/sequences/sequence-view.js` y `system/dist/sequence-workbench.js`**:
   * Incorpora `loadComcatErrors()` y `buildUncertaintyPairs()` para leer `horizontalError` desde `system/dist/data/events.json` (ComCat), normalizar el costo espacial del emparejamiento bipartito y etiquetar cada par como `alta`, `media` o `borde_de_ventana`.
   * Añade en la interfaz la política **`w por tramo (4.5–5.2 / >5.2) + incertidumbre ComCat · Mejora 2`** y el panel comparativo en vivo `#seq-mejora2Panel` (conservando `w = 1` y `b aparente` como línea base).
3. **`tests/test_sequence_nearest_parent.cjs` y `entrega-parcial/mejoras/evaluar_mejora2.py`**:
   * Comprueban la paridad KD-tree vs. exhaustivo y ejecutan los dos experimentos cuantitativos sobre los **60 catálogos sintéticos ETAS** congelados (`research/sequences/data/frozen-*.zip`) y sobre **México 2016–2025**.

### 3.2 Cómo se ejecuta
* **Pruebas de paridad y evaluación cuantitativa (Antes vs. Después):**
  ```bash
  node tests/test_sequence_nearest_parent.cjs
  python entrega-parcial/mejoras/evaluar_mejora2.py
  ```
* **En el navegador:** Abrir **Secuencias entre catálogos $\rightarrow$ Explorador general**, seleccionar `México · SSN / ComCat`, `≥ 4.5 · principal`, `Zaliapin–Ben-Zion (2013)` y en **Peso de magnitud** elegir **`w por tramo (4.5–5.2 / >5.2) + incertidumbre ComCat · Mejora 2`**, y pulsar **Calcular secuencias**.

### 3.3 Evidencia comparable del Antes y del Después

#### Experimento A — 60 catálogos sintéticos ETAS congelados (`resultados_mejora2.json`)
Evaluación con ruido heterocedástico de localización ($\sigma_h$) y cambio de escala por tramo de magnitud, calibrando el umbral EM únicamente en las 3 historias independientes de desarrollo:

| Métrica en catálogos sintéticos con verdad conocida | Antes (ventana rígida + $w$ escalar por $b$ aparente) | Después (Mejora 2: `horizontalError` + $w$ por tramo) | Cambio observado |
| :--- | :--- | :--- | :--- |
| **Exactitud de emparejamiento en componentes ambiguos (`n = 528`)** | `96.02 %` | **`96.78 %`** | **+0.76 puntos porcentuales** |
| **ARI medio de recuperación (30 catálogos ETAS agrupados, $\nu = 0.6$)** | `0.5810` | **`0.6152`** | **+0.0342 en ARI** |
| **ARI medio global (60 catálogos: 30 Poisson + 30 ETAS)** | `0.2905` | **`0.3076`** | **+0.0171 en ARI** |
| **Clasificación explícita de confianza de pares asignados** | Sin clasificación | `alta: 23,287` · `media: 607` · `borde_de_ventana: 143` | **Trazabilidad por par** |

#### Experimento B — México SSN vs. ComCat (`2016–2020` desarrollo vs. `2021–2025` evaluación temporal, $M \ge 4.5$)
En ComCat se verificó `horizontalError` en **`3,945 / 3,945` registros** (mediana `5.4 km`, máximo `16.7 km`), clasificando los `889` pares $M \ge 4.5$ en **`376` de confianza `alta`**, **`376` `media`** y **`137` en `borde_de_ventana`**:

| Métrica en México ($M \ge 4.5$, `889` pares totales / `382` en `2021–2025`) | Antes ($b$ aparente escalar $w_{\text{SSN}}=1.3266$ + ventana rígida) | Referencia uniforme ($w=1.0$ + ventana rígida) | Después — Mejora 2 ($w$ por tramo `1.3266 / 0.95` + incertidumbre) |
| :--- | :--- | :--- | :--- |
| **Acuerdo temporal de roles (`2021–2025`, `n = 382`)** | `37.17 %` ($\kappa = 0.1533$) | `84.29 %` ($\kappa = 0.6793$) | **`84.55 %` ($\kappa = 0.6836$)** |
| **ARI entre particiones en evaluación (`2021–2025`)** | `0.0136` | `0.7909` | **`0.7934`** |
| **Acuerdo global de roles (`2016–2025`, `n = 889`)** | `51.52 %` ($\kappa = 0.2645$) | `86.84 %` ($\kappa = 0.7648$) | **`87.40 %` ($\kappa = 0.7745$)** |
| **ARI global entre particiones (`2016–2025`)** | `0.1461` | `0.9258` | **`0.9389`** |
| **Índice de Jaccard de representantes (temporal / global)** | `0.2909` / `0.3119` | `0.4000` / `0.4130` | **`0.4265` / `0.4370`** |
| **Tamaño de la familia Tehuantepec 2017 en SSN** | `955` registros (`2017–2025`, encadenamiento espurio) | `292` registros (`2017–2020, 2023–2024`) | **`285` registros (`2017–2020, 2023–2024`, sin absorción artificial)** |

### 3.4 Capturas de la Mejora 2 funcionando

![Mejora 2 — Selector de peso estratificado y panel comparativo Antes vs. Después](./evidencias/Mejora-2.1.png)
*Configuración en el Explorador general de Secuencias con la opción `w por tramo (4.5–5.2 / >5.2) + incertidumbre ComCat · Mejora 2` y el panel de confianza y comparación Antes vs. Después.*

![Mejora 2 — Mapas comparativos de epicentros y familias SSN vs. ComCat](./evidencias/Mejora-2.2.png)
*Distribución espacial de familias sísmicas y roles operativos (representante, asociado, aislado) en SSN y ComCat bajo la Mejora 2.*

![Mejora 2 — Cronología y diagnósticos tiempo–distancia](./evidencias/Mejora-2.3.png)
*Evolución temporal de magnitudes y diagramas de separación $\log_{10} T$ – $\log_{10} R$ con el umbral calibrado en `2016–2020`.*
