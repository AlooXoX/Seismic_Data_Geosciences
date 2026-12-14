# Consultas en Álgebra Relacional, SQLite (`Explorador SQL`) y RelaX — Proyecto Asignado (Sismos)

## Entorno de ejecución SQL identificado en el sistema

Al activar los **4 catálogos conservados (287,936 registros de origen)** en el *Observatorio de catálogos sísmicos* y abrir el módulo **Explorador SQL**, el archivo `system/dist/sql-explorer.js` construye en memoria RAM (dentro de un *Web Worker* con **SQLite vía `sql.js` 1.13.0 / WebAssembly**) una base relacional en modo de solo lectura (`PRAGMA foreign_keys = ON`, `PRAGMA query_only = ON`) con tres tablas e índices explícitos sobre `records(catalogue_id)` y `records(year)`:

- **`catalogs` (4 filas, 8 columnas, PK `catalogue_id`):** `catalogue_id`, `label`, `provider`, `snapshot`, `source_hash`, `manifest_hash`, `identifier_kind`, `depth_unit`.
- **`records` (287,936 filas, 21 columnas, PK `row_no`, FK `catalogue_id` → `catalogs`):** `row_no`, `record_key`, `catalogue_id`, `event_id`, `time`, `year`, `latitude`, `longitude`, `mag`, `mag_type`, `depth_km`, `country_id`, `admin1_id`, `provider`, `location_source`, `mag_source`, `place`, `identifier_kind`, `original_fields`, `exact_group_key`, `source_record_count`.
- **`exact_membership` (5 columnas, PK `member_key`, FK `catalogue_id` → `catalogs`):** membresía de grupos cuando se colapsan copias exactas.

Para la verificación en **RelaX**, se utiliza el archivo [`Relax/grupo-sismos.txt`](./Relax/grupo-sismos.txt), extraído de los paquetes de `system/dist/` con las 4 tuplas reales de `catalogs` (4 de sus 8 columnas) y 27 tuplas reales de `records` (8 de sus 21 columnas). Entre las tres consultas se cubren **selección ($\sigma$)**, **proyección ($\pi$)**, **reunión ($\bowtie$)**, **agrupación con agregación ($\gamma$)** y **diferencia de conjuntos ($-$)**.

---

## Consulta 1: Grandes sismos terrestres en México a partir de 2010 ($\pi \circ \sigma$)

- **Pregunta:** ¿Cuáles son los registros sísmicos con magnitud reportada mayor o igual a 7.0 ocurridos dentro del polígono terrestre de México (`country_id = 'MEX'`) a partir del año 2010, mostrando su clave de registro, catálogo, año, magnitud y profundidad en kilómetros?

- **Expresión en Álgebra Relacional:**

$$\pi_{\text{record\_key},\, \text{catalogue\_id},\, \text{year},\, \text{mag},\, \text{depth\_km}}\Big(\sigma_{\text{country\_id} = \text{'MEX'} \,\land\, \text{year} \ge 2010 \,\land\, \text{mag} \ge 7.0}(\text{records})\Big)$$

- **Árbol de operadores:**

```text
π (record_key, catalogue_id, year, mag, depth_km)
                        │
 σ (country_id = 'MEX' ∧ year >= 2010 ∧ mag >= 7.0)
                        │
                     records
```

- **Operador principal:** **Selección ($\sigma$)**, porque filtra las 287,936 filas cargadas en `records` (apoyándose en el índice `records_year` para `year >= 2010`) y descarta magnitudes menores a 7.0, otros países y epicentros marinos clasificados como `'outside'` antes de proyectar las cinco columnas finales.

### Ejecución en SQLite (`Explorador SQL`)

```sql
SELECT DISTINCT record_key,
                catalogue_id,
                year,
                mag,
                depth_km
FROM records
WHERE country_id = 'MEX'
  AND year >= 2010
  AND mag >= 7.0
ORDER BY year DESC, mag DESC, catalogue_id ASC;
```

- **Resultados obtenidos en SQLite (15 filas devueltas sobre los 287,936 registros):**

| `record_key` | `catalogue_id` | `year` | `mag` | `depth_km` |
| :--- | :--- | ---: | ---: | ---: |
| `usgs-mx-historical~us7000i9bw` | `usgs-mx-historical` | 2022 | 7.6 | 26.943 |
| `usgs-na-2020-2025~us7000i9bw` | `usgs-na-2020-2025` | 2022 | 7.6 | 26.943 |
| `usgs-mx-historical~us7000f93v` | `usgs-mx-historical` | 2021 | 7.0 | 20.0 |
| `usgs-na-2020-2025~us7000f93v` | `usgs-na-2020-2025` | 2021 | 7.0 | 20.0 |
| `ssn-mx-historical~ssn-local-a113439fb913d73c84aea6dd-1` | `ssn-mx-historical` | 2020 | 7.4 | 22.8 |
| `usgs-mx-historical~us6000ah9t` | `usgs-mx-historical` | 2020 | 7.4 | 20.0 |
| `usgs-na-2020-2025~us6000ah9t` | `usgs-na-2020-2025` | 2020 | 7.4 | 20.0 |
| `ssn-mx-historical~ssn-local-538bc0c7d398be96c9948bce-1` | `ssn-mx-historical` | 2018 | 7.2 | 16.0 |
| `usgs-mx-historical~us2000d3km` | `usgs-mx-historical` | 2018 | 7.2 | 22.0 |
| `ssn-mx-historical~ssn-local-81c01bd323843b791355110b-1` | `ssn-mx-historical` | 2017 | 7.1 | 51.2 |
| `usgs-mx-historical~us2000ar20` | `usgs-mx-historical` | 2017 | 7.1 | 48.0 |
| `usgs-mx-historical~usb000pq41` | `usgs-mx-historical` | 2014 | 7.2 | 24.0 |
| `usgs-mx-historical~usp000jghj` | `usgs-mx-historical` | 2012 | 7.4 | 20.0 |
| `ssn-mx-historical~ssn-local-64c62f18fb673157ae33698a-1` | `ssn-mx-historical` | 2010 | 7.2 | 10.0 |
| `usgs-mx-historical~ci14607652` | `usgs-mx-historical` | 2010 | 7.2 | 9.987 |

![Resultado SQL Consulta 1](./evidencias/sql-consulta-01.png)
*Ejecución en SQLite (Explorador SQL) de la Consulta 1 sobre los 287,936 registros.*

### Ejecución en RelaX

```text
pi record_key, catalogue_id, year, mag, depth_km (
  sigma country_id = 'MEX' and year >= 2010 and mag >= 7.0 (records)
)
```

![Ejecución RelaX Consulta 1](./evidencias/relax-consulta-01.png)
*Árbol de operadores y resultado en RelaX de la Consulta 1 sobre Relax/grupo-sismos.txt.*

### Correspondencia entre el SQL y la expresión algebraica

1. **`FROM records`:** Define la relación de entrada sobre la cual actúa el operador interno.
2. **`WHERE country_id = 'MEX' AND year >= 2010 AND mag >= 7.0`:** Traduce directamente la selección conjuntiva $\sigma_{\text{country\_id} = \text{'MEX'} \land \text{year} \ge 2010 \land \text{mag} \ge 7.0}$.
3. **`SELECT DISTINCT record_key, catalogue_id, year, mag, depth_km`:** Traduce la proyección $\pi$ preservando la semántica de conjuntos del álgebra relacional (sin tuplas duplicadas); `ORDER BY` únicamente ordena la visualización final de las 15 tuplas. Los eventos `us6000ah9t`, `us7000f93v` y `us7000i9bw` aparecen tanto en `usgs-na-2020-2025` como en `usgs-mx-historical` porque cada fila conserva su `catalogue_id` de origen sin fusionar catálogos distintos.

---

## Consulta 2: Volumen de registros y magnitud promedio por catálogo, etiqueta oficial y proveedor ($\gamma \circ \bowtie \circ \sigma$)

- **Pregunta:** En la ventana instrumental compartida de 1985 a 2025, ¿cuántos registros sísmicos con magnitud mayor o igual a 4.5 aporta cada catálogo conservado, junto con su etiqueta descriptiva oficial, su agencia proveedora y su magnitud promedio?

- **Expresión en Álgebra Relacional:**

$$R_{\text{filtrados}} \leftarrow \sigma_{\text{year} \ge 1985 \,\land\, \text{year} \le 2025 \,\land\, \text{mag} \ge 4.5}(\text{records})$$

$$R_{\text{reunidos}} \leftarrow R_{\text{filtrados}} \bowtie_{\text{catalogue\_id}} \text{catalogs}$$

$$\text{Resultado} = \gamma_{\text{catalogue\_id},\, \text{label},\, \text{provider};\, \text{count}(\text{record\_key}) \rightarrow \text{total\_sismos},\, \text{avg}(\text{mag}) \rightarrow \text{promedio\_mag}}(R_{\text{reunidos}})$$

- **Árbol de operadores:**

```text
γ (catalogue_id, label, provider; count(record_key)->total_sismos, avg(mag)->promedio_mag)
                                           │
                                   ⋈ (catalogue_id)
                            ┌──────────────┴──────────────┐
          σ (year >= 1985 ∧ year <= 2025 ∧ mag >= 4.5)  catalogs
                            │
                         records
```

- **Operador principal:** **Reunión ($\bowtie$) combinada con Agrupación ($\gamma$)** tras aplicar selección ($\sigma$). Primero $\sigma$ acota `records` al periodo 1985–2025 con $M \ge 4.5$; después $\bowtie$ cruza cada sismo filtrado con `catalogs` mediante la clave foránea `catalogue_id` para incorporar el atributo descriptivo `label` (que solo existe en `catalogs`), y finalmente $\gamma$ particiona en cuatro grupos calculando conteo y promedio.

### Ejecución en SQLite (`Explorador SQL`)

```sql
SELECT c.catalogue_id,
       c.label,
       c.provider,
       COUNT(r.record_key) AS total_sismos,
       AVG(r.mag) AS promedio_mag
FROM records r
JOIN catalogs c USING (catalogue_id)
WHERE r.year BETWEEN 1985 AND 2025
  AND r.mag >= 4.5
GROUP BY c.catalogue_id, c.label, c.provider
ORDER BY total_sismos DESC;
```

- **Resultado en el Explorador SQL (4 filas, sobre los 287,936 registros):**

| `catalogue_id` | `label` | `provider` | `total_sismos` | `promedio_mag` |
| :--- | :--- | :--- | ---: | ---: |
| `ssn-mx-historical` | `Mexico · direct SSN · 1900–2026` | `ssn` | 6338 | 4.7970 |
| `usgs-mx-historical` | `Mexico region · paper snapshot` | `usgs` | 4269 | 4.8964 |
| `usgs-na-2020-2025` | `North America · 2020–2025` | `usgs` | 2114 | 4.9006 |
| `nrcan-ca-historical` | `Canada and surroundings · 1985–2019` | `nrcan` | 1081 | 4.9240 |

- **Resultado en RelaX (4 filas, sobre la muestra de 27 registros):** los valores difieren porque la muestra no es la base completa.

| `catalogue_id` | `total_sismos` | `promedio_mag` |
| :--- | ---: | ---: |
| `usgs-mx-historical` | 8 | 7.2625 |
| `usgs-na-2020-2025` | 4 | 6.65 |
| `ssn-mx-historical` | 4 | 7.225 |
| `nrcan-ca-historical` | 1 | 5.1 |

![Resultado SQL Consulta 2](./evidencias/sql-consulta-02.png)
*Ejecución en SQLite (Explorador SQL) de la Consulta 2 sobre los 287,936 registros.*

### Ejecución en RelaX

```text
gamma catalogue_id, label, provider; count(record_key)->total_sismos, avg(mag)->promedio_mag (
  (sigma year >= 1985 and year <= 2025 and mag >= 4.5 (records)) join catalogs
)
```

![Ejecución RelaX Consulta 2](./evidencias/relax-consulta-02.png)
*Árbol de operadores y resultado en RelaX de la Consulta 2 sobre Relax/grupo-sismos.txt.*

### Correspondencia entre el SQL y la expresión algebraica

1. **`WHERE r.year BETWEEN 1985 AND 2025 AND r.mag >= 4.5`:** Corresponde a la selección $\sigma$ empujada hacia la hoja `records`.
2. **`FROM records r JOIN catalogs c USING (catalogue_id)`:** Traduce la reunión $\bowtie_{\text{catalogue\_id}}$. En el esquema completo, ambas tablas comparten además `provider` e `identifier_kind`, así que un `NATURAL JOIN` compararía las tres columnas; `USING (catalogue_id)` hace explícito que la reunión es por la llave foránea. En la muestra de RelaX la única columna común es `catalogue_id`, por lo que `join` natural es equivalente.
3. **`GROUP BY c.catalogue_id, c.label, c.provider` + `COUNT(...)`, `AVG(...)`:** Implementan los atributos de agrupación y las funciones agregadas con renombramiento (`AS`) del operador $\gamma$.

---

## Consulta 3: Catálogos registrados sin cobertura sísmica a partir de 2020 ($- \circ \pi \circ \sigma$)

- **Pregunta:** ¿Qué catálogos dados de alta en la tabla `catalogs` del observatorio no registran ningún evento sísmico a partir del año 2020 en la tabla `records`?

- **Expresión en Álgebra Relacional:**

$$C_{\text{todos}} \leftarrow \pi_{\text{catalogue\_id}}(\text{catalogs})$$

$$C_{\text{recientes}} \leftarrow \pi_{\text{catalogue\_id}}\Big(\sigma_{\text{year} \ge 2020}(\text{records})\Big)$$

$$\text{Resultado} = C_{\text{todos}} - C_{\text{recientes}}$$

- **Árbol de operadores:**

```text
                  - (Diferencia)
        ┌───────────────┴───────────────┐
π (catalogue_id)                π (catalogue_id)
        │                               │
    catalogs                    σ (year >= 2020)
                                        │
                                     records
```

- **Operador principal:** **Diferencia de Conjuntos ($-$)** apoyada en proyección con deduplicación ($\pi$), ya que exige construir dos relaciones unarias compatibles en grado y dominio (`catalogue_id`) para restar del catálogo maestro aquellos identificadores con registros en `year >= 2020`.

### Ejecución en SQLite (`Explorador SQL`)

```sql
SELECT catalogue_id
FROM catalogs
EXCEPT
SELECT DISTINCT catalogue_id
FROM records
WHERE year >= 2020;
```

- **Resultado obtenido en SQLite (1 fila devuelta):**

| `catalogue_id` |
| :--- |
| `nrcan-ca-historical` |

![Resultado SQL Consulta 3](./evidencias/sql-consulta-03.png)
*Ejecución en SQLite (Explorador SQL) de la Consulta 3 sobre los 287,936 registros.*

### Ejecución en RelaX

```text
(pi catalogue_id (catalogs)) - (pi catalogue_id (sigma year >= 2020 (records)))
```

![Ejecución RelaX Consulta 3](./evidencias/relax-consulta-03.png)
*Árbol de operadores y resultado en RelaX de la Consulta 3 sobre Relax/grupo-sismos.txt.*

### Correspondencia entre el SQL y la expresión algebraica

1. **`SELECT catalogue_id FROM catalogs`:** Calcula la proyección izquierda $\pi_{\text{catalogue\_id}}(\text{catalogs})$.
2. **`SELECT DISTINCT catalogue_id FROM records WHERE year >= 2020`:** Evalúa $\sigma_{\text{year} \ge 2020}(\text{records})$ usando el índice `records_year` y proyecta $\pi_{\text{catalogue\_id}}$ sin repetidos.
3. **`EXCEPT`:** Ejecuta en SQLite la diferencia de conjuntos $-$ eliminando duplicados sobre esquemas compatibles de grado 1 (`TEXT`), aislando a `nrcan-ca-historical` (cuya cobertura empaquetada concluye el `2019-12-30`).

---

## Normalización del almacén

![Esquema relacional y formas normales](./evidencias/modelo-normalizacion.png)
*Esquema relacional en SQLite (records, catalogs, exact_membership) y dependencias funcionales.*

| Tabla | Llaves candidatas | Forma normal | Razón |
| :--- | :--- | :--- | :--- |
| `catalogs` | `catalogue_id` | 3FN / BCNF | Todo determinante es llave: cada atributo describe directamente al catálogo. |
| `exact_membership` | `member_key`; (`catalogue_id`, `source_event_id`) | 2FN | No hay dependencias parciales sobre atributos no primos, pero existe la transitiva `member_key → group_key → representative_key`. |
| `records` | `row_no`; `record_key` | 2FN (desnormalizada) | Las llaves son de un solo atributo, así que no hay dependencias parciales; hay dependencias transitivas vía `catalogue_id` y `time`. |

**Dependencias funcionales que se conservan**

- `catalogs`: $catalogue\_id \to label, provider, snapshot, source\_hash, manifest\_hash, identifier\_kind, depth\_unit$
- `records`: $row\_no \to$ todos los atributos; $record\_key \to$ todos los atributos
- `records` (transitivas): $catalogue\_id \to provider, identifier\_kind$; $time \to year$
- `exact_membership`: $member\_key \to group\_key, catalogue\_id, source\_event\_id$; $group\_key \to representative\_key$

**Por qué está desnormalizado**

- La base se reconstruye en memoria en cada sesión y queda en `PRAGMA query_only = ON`, por lo que no hay anomalías de actualización provocadas por el usuario.
- Repetir `provider` e `identifier_kind` en `records` permite consultar sin `JOIN` en WebAssembly.
- Cada fila conserva su origen (`original_fields`, `catalogue_id`), lo que facilita la trazabilidad.

**Qué se necesitaría para llegar a 3FN:** quitar `provider` e `identifier_kind` de `records` (se obtienen de `catalogs`), derivar `year` de `time` y separar `group_key → representative_key` en su propia tabla.

**Observaciones:** `original_fields` guarda JSON como texto (para el modelo relacional se trata como un valor atómico). Sin agrupar copias exactas, `exact_membership` tiene 0 filas. `admin1_id` está en `NULL` en la carga por defecto.

---

### Relación con las consultas de la práctica 6-8

| Consulta en la práctica 6-8 | Consulta actual | Qué cambió |
| :--- | :--- | :--- |
| Sismos de magnitud ≥ 6.0 en Oaxaca o Guerrero (σ, π, ⋈) | 1. Sismos de magnitud ≥ 7.0 en México desde 2010 (σ, π) | Se filtra por país, porque `admin1_id` (estado) está en `NULL` en la carga por defecto |
| Total y magnitud promedio por estado (γ, ⋈) | 2. Total y magnitud promedio por catálogo (σ, ⋈, γ) | Se agrupa por catálogo y se reúne `records` con `catalogs` |
| Estaciones sin sismos registrados (−) | 3. Catálogos sin sismos desde 2020 (−, π, σ) | El sistema actualizado no tiene tabla de estaciones |
