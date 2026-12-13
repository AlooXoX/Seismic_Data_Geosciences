# Análisis del Manuscrito Científico y Propuestas de Mejora — Proyecto Asignado (Sismos)

**Equipo / Integrante:** Alondra Quintanar Sánchez (`AlooXoX`)  
**Repositorio (Fork):** https://github.com/AlooXoX/Seismic_Data_Geosciences  
**Versión publicada (GitHub Pages):** https://alooxox.github.io/Seismic_Data_Geosciences/

---

## 1. Referencia bibliográfica en formato APA 7

Villa Vargas, J. M., & Hurtado Avilés, G. (2026). *A browser-based seismic data observatory for detecting and comparing earthquake sequences across North American catalogues* [Manuscrito científico]. GitHub. https://github.com/gabrielhuav/Seismic_Data_Geosciences/blob/main/paper/manuscript/out/Seismic_CG_manuscript_R3.pdf

**Versión de código y datos citada:** commit `87dc5d3` del observatorio y depósito Zenodo https://doi.org/10.5281/zenodo.24361244, ambos indicados en el manuscrito R3.

![Portada del manuscrito R3](./evidencias/manuscrito-r3.png)

---

## 2. Resumen analítico del manuscrito

### Problema que aborda
Cuando distintas agencias sismológicas (como el Servicio Sismológico Nacional en México y USGS ComCat en Estados Unidos) registran la actividad de una misma región, suelen presentar variaciones en la hora de origen, coordenadas epicentrales, profundidad, escala de magnitud y completitud de sismos moderados. Estas discrepancias provocan que los algoritmos de detección de secuencias sísmicas —encargados de vincular cada réplica con su evento "padre" o sismo principal— construyan árboles genealógicos y clasificaciones de roles diferentes según el catálogo elegido. A esto se suma un cuello de botella computacional: la búsqueda exhaustiva por pares del vecino más cercano en el espacio-tiempo-magnitud tiene complejidad cuadrática $O(N^2)$, lo que vuelve lenta la exploración interactiva cuando un catálogo supera las decenas de miles de registros.

### Datos y método
El trabajo construye un observatorio web estático (*buildless*) ejecutado en el navegador mediante JavaScript, *Web Workers* y SQLite compilado a WebAssembly (`sql.js` 1.13.0). El sistema integra cuatro catálogos norteamericanos verificados con sumas criptográficas SHA-256 que reúnen **287,936 registros con $M \ge 3.5$**:
1. `usgs-na-2020-2025` (USGS Norteamérica, 2020–2025): **14,041** registros.
2. `usgs-mx-historical` (USGS región México, 1900–2026): **24,994** registros.
3. `nrcan-ca-historical` (NRCan Canadá, 1985–2019): **6,613** registros (conservando `depth_km` en `NULL` porque la fuente pública no documenta la unidad de profundidad).
4. `ssn-mx-historical` (SSN-UNAM descarga directa, 1900–2026): **242,288** registros (conservando `mag_type` en `NULL` porque el archivo fuente no especifica la escala de magnitud).

Adicionalmente incluye un estudio piloto con 36 eventos y 236 versiones históricas de ComCat para auditar cómo cambian los parámetros de un sismo conforme se revisa. Para comparar secuencias entre agencias sin fusionar ni alterar registros de origen, el manuscrito evalúa la ventana 2016–2025 en México contrastando **170,880** registros del SSN frente a **3,945** de ComCat (identificando **2,989 pares candidatos** mediante emparejamiento bipartito dentro de $|\Delta t| \le 30\text{ s}$ y distancia $\le 50\text{ km}$), compara el método de distancias de vecino más cercano de Zaliapin–Ben-Zion contra las ventanas fijas de Gardner–Knopoff en Alaska (**3,630** eventos), valida la recuperación de familias sobre **60 catálogos sintéticos ETAS** e implementa un índice espacial **KD-tree** (además de un octree) proyectado sobre la esfera unitaria con poda exacta de candidatos.

### Resultados principales
* **Aceleración exacta del cálculo:** Sobre los 170,880 sismos del SSN, el índice esférico KD-tree asigna los mismos eventos padre que la búsqueda cuadrática exhaustiva, reduciendo la mediana del tiempo de cómputo de **524.04 s a 5.92 s** (una aceleración de **88.46 veces**), lo que hace viable ejecutar el análisis en el navegador sin servidor externo.
* **Sensibilidad entre catálogos y parámetros:** Pequeños ajustes metodológicos cambian de manera importante la estructura de las secuencias. En $M \ge 3.5$, variar el peso de magnitud $w$ de $1.0$ a $1.4$ modifica alrededor del **55 %** de las asignaciones de padre en el SSN y el **28 %** en ComCat. En el corte $M \ge 4.5$, aunque ambos catálogos coinciden en el **86.84 %** de los roles generales cuando se fija $w = 1.0$, la similitud de los eventos representantes de cada familia alcanza apenas un índice de Jaccard de **0.41**, y en evaluación temporal el acuerdo desciende a **37.17 %** cuando se parametriza $w$ con el valor $b$ aparente de cada catálogo.

---

## 3. Avance respecto al trabajo revisado en el primer parcial

Entre el artículo revisado en el primer parcial, Villa Vargas, J. M., Hurtado Avilés, G., & Climent Hernández, J. A. (2026), "Cuando México tiembla: la historia contada por los datos", *AZCATL*, 4(6), 28–33, https://doi.org/10.24275/AZC2026E1004 (orientado a divulgación y cruce socioeconómico en México) y el manuscrito actual del segundo parcial existe un rediseño profundo tanto en arquitectura de bases de datos como en rigor de preservación científica. En la versión previa se dependía de contenedores Docker con PostgreSQL y un backend web para alimentar un almacén dimensional donde los registros con valores faltantes se eliminaban durante la limpieza previa a la carga; en cambio, la versión actual traslada el motor relacional directamente al cliente con **SQLite en WebAssembly (`sql.js`)**, amplía la cobertura a cuatro paquetes multi-agencia de Norteamérica y trata la ausencia de metadatos (`NULL`) y las diferencias entre proveedores como evidencia auditable.

| Dimensión comparada | Versión del primer parcial (Artículo previo / Almacén local) | Versión actual del segundo parcial (Manuscrito *Seismic Data Observatory*) |
| :--- | :--- | :--- |
| **Propósito científico** | Visualización descriptiva de sismos en México cruzados con indicadores poblacionales y económicos del INEGI. | Observatorio norteamericano para auditar procedencia de catálogos y medir sensibilidad en detección de secuencias sísmicas. |
| **Arquitectura y despliegue** | Entorno dependiente de contenedores (`docker-compose`), servidor Apache/PHP y gestor PostgreSQL local. | Aplicación web estática (*serverless / buildless*) desplegable en GitHub Pages con *Web Workers* y `sql.js` 1.13.0 en memoria. |
| **Volumen y alcance de datos** | Un catálogo nacional (SSN) acotado al territorio mexicano junto con tablas censales auxiliares. | Cuatro catálogos sismológicos (USGS NA, USGS MX, NRCan CA y SSN MX) con **287,936 registros** ($M \ge 3.5$) más piloto de 236 revisiones. |
| **Gobernanza y manejo de `NULL`** | Limpieza previa en ETL que filtraba tuplas incompletas o homogeneizaba campos faltantes. | Preservación estricta verificada por SHA-256: mantiene `NULL` explícitos (ej. `depth_km` en NRCan y `mag_type` en SSN) sin imputar ceros ni fusionar agencias. |
| **Capacidades algorítmicas y SQL** | Consultas predefinidas sobre esquema estrella desnormalizado y filtros cartográficos básicos. | Índice esférico exacto KD-tree (88.46×), comparación Zaliapin–Ben-Zion vs. Gardner–Knopoff, pruebas sintéticas ETAS y **Explorador SQL** interactivo de solo lectura. |

---

## 4. Dos propuestas de mejora fundamentadas

### Propuesta 1: Incorporar dimensiones geográficas (`countries`, `admin1_regions`), tabla de pares candidatos (`candidate_pairs`) e índice compuesto en `sql-explorer.js`

* **Limitación observada:** La función `createDatabase()` de `system/dist/sql-explorer.js` construye solo tres tablas (`catalogs`, `records`, `exact_membership`) y dos índices de una columna (`records_catalogue` y `records_year`). No hay tablas con los nombres de países y regiones, `admin1_id` queda en `NULL` en la carga por defecto, los **2,989 pares candidatos** SSN–ComCat del artículo no se pueden consultar y no existe un índice para filtrar a la vez por país, año y magnitud.
* **Qué cambiaríamos:** Extenderíamos `createDatabase()` en `system/dist/sql-explorer.js` para cargar tres tablas relacionales adicionales de solo lectura a partir de los índices de países y regiones de `system/dist/data/` y de los pares candidatos generados en `research/sequences/`, cargando además la capa que llena `admin1_id`:
  1. `countries(country_id TEXT PRIMARY KEY, name_es TEXT, name_en TEXT)`.
  2. `admin1_regions(admin1_id TEXT PRIMARY KEY, country_id TEXT, region_name TEXT, FOREIGN KEY(country_id) REFERENCES countries(country_id))`.
  3. `candidate_pairs(pair_id INTEGER PRIMARY KEY, ssn_record_key TEXT, usgs_record_key TEXT, delta_time_s REAL, distance_km REAL, delta_mag REAL)` para auditar directamente con SQL las discrepancias entre agencias.
  Además, añadiríamos el índice compuesto `CREATE INDEX records_country_year_mag ON records(country_id, year, mag);` antes de activar `PRAGMA query_only = ON;`.
* **Cómo comprobaríamos que funciona:** Con tres verificaciones reproducibles (las órdenes `PRAGMA` y `EXPLAIN` van en `tests/test_sql_explorer.cjs`, porque el Explorador SQL solo acepta `SELECT` y `WITH`):
  1. Ejecutar `PRAGMA foreign_key_check;` y una reunión `records JOIN admin1_regions USING (admin1_id) JOIN countries USING (country_id)` comprobando que devuelva nombres oficiales de entidad federativa/provincia sin claves huérfanas.
  2. Ejecutar una consulta de agregación sobre `candidate_pairs` unida con `records` para verificar que recupere los **2,989 pares** con diferencia media de magnitud SSN − ComCat $\Delta M \approx +0.130$, y que **889** de ellos cumplan $M \ge 4.5$ en ambas fuentes, como documenta el manuscrito.
  3. Comparar la salida de `EXPLAIN QUERY PLAN` y el atributo `elapsedMs` antes y después del cambio sobre los 287,936 registros, confirmando el uso de `SEARCH records USING INDEX records_country_year_mag` en consultas como nuestra Consulta 1.

---

### Propuesta 2: Emparejamiento inter-catálogo ponderado por incertidumbre epicentral y calibración de $w$ estratificada por rango de magnitud

* **Limitación observada:** Tanto `catalogs.json` como los resultados de sensibilidad del manuscrito muestran una asimetría importante en los metadatos de origen: mientras USGS ComCat reporta el tipo de magnitud (`mww`, `mw`, `mb`, `md`) e incluye `horizontalError`, `depthError` y `magError` en sus paquetes `events.json` (estos campos no llegan a la tabla SQL), el paquete `ssn-mx-historical` declara `magnitude_type_status: "not_provided_in_source"` (`mag_type` en `NULL`). Actualmente, la asociación SSN–ComCat aplica una ventana rígida uniforme ($|\Delta t| \le 30\text{ s}$ y distancia $\le 50\text{ km}$) y el cálculo de distancias de Zaliapin–Ben-Zion emplea un único peso escalar $w$ para todo el rango de magnitudes, lo que penaliza por igual eventos costeros mal constreñidos y mezcla escalas de magnitud distintas en el SSN, reduciendo el acuerdo temporal de roles a 37.17 % cuando se usa el valor $b$ aparente.
* **Qué cambiaríamos:** Introduciríamos dos mejoras opcionales en el flujo de comparación de secuencias (conservando el modo actual como línea base reproducible):
  1. **Costo de asociación normalizado por incertidumbre:** Tomar de `events.json` la incertidumbre horizontal (`horizontalError`) reportada por ComCat para ponderar la distancia en el emparejamiento bipartito cuando dicho metadato exista, marcando explícitamente una bandera de confianza del par (`alta`, `media`, `borde_de_ventana`).
  2. **Peso $w$ por régimen de magnitud:** Permitir en catálogos sin `mag_type` documentado (como el SSN) definir un peso $w$ diferenciado entre sismos moderados ($4.5 \le M \le 5.2$) y sismos mayores ($M > 5.2$), donde suele cambiar el régimen de saturación de escalas respecto a $M_w$.
* **Cómo comprobaríamos que funciona:** Evaluaríamos la modificación con dos experimentos cuantitativos ya soportados por el repositorio:
  1. **Sobre los 60 catálogos sintéticos ETAS** (donde se conocen las familias verdaderas): inyectar ruido heterocedástico de localización y cambio de escala por tramo de magnitud, comprobando si el Índice Rand Ajustado (ARI) de recuperación de secuencias supera al obtenido con ventana rígida y $w$ constante.
  2. **Sobre la partición temporal 2016–2020 vs. 2021–2025 de SSN–ComCat en México:** medir si la tasa de acuerdo en roles (`mainshock`, `aftershock`, `background`) y el índice de Jaccard de eventos representantes aumentan respecto al 37.17 % y 0.41 actuales, verificando a la vez que secuencias grandes como Tehuantepec 2017 no absorban artificialmente eventos lejanos no relacionados.
