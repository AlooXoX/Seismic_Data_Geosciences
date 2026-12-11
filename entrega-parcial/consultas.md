# Consultas en Álgebra Relacional, SQLite (`sql.js`) y RelaX — Proyecto Asignado (Sismos)

Las siguientes tres consultas se ejecutan directamente sobre la base de datos temporal en memoria que construye **`system/dist/sql-explorer.js` (`sql.js` 1.13.0 / SQLite en WebAssembly)** al cargar la vista combinada de los cuatro catálogos del observatorio (**287,936 registros** en `records` enlazados por llave foránea `catalogue_id` con las **4 tuplas** de `catalogs`).

Para su comprobación formal en **RelaX**, se extrajo desde los paquetes verificados en `system/dist/` el archivo [`Relax/grupo-sismos.txt`](./Relax/grupo-sismos.txt) con las 4 filas reales de `catalogs` y 27 tuplas reales de `records` (las primeras 3 filas de cada catálogo más la totalidad de eventos en México terrestre desde 2010 con $M \ge 7.0$). Entre las tres consultas se cubren **selección ($\sigma$)**, **proyección ($\pi$)**, **reunión natural ($\bowtie$)**, **agrupación ($\gamma$)** y **diferencia de conjuntos ($-$)**.

---

## Consulta 1: Grandes sismos terrestres en México a partir de 2010 ($\pi \circ \sigma$)

- **Pregunta:** ¿Cuáles son los registros sísmicos con magnitud reportada mayor o igual a 7.0 ocurridos dentro del polígono terrestre de México (`country_id = 'MEX'`) a partir de 2010, mostrando su clave compuesta, catálogo, año, magnitud y profundidad documentada?
- **Expresión en Álgebra Relacional:**

$$\pi_{\text{record\_key},\, \text{catalogue\_id},\, \text{year},\, \text{mag},\, \text{depth\_km}}\Big(\sigma_{\text{country\_id} = \text{'MEX'} \,\land\, \text{year} \ge 2010 \,\land\, \text{mag} \ge 7.0}(\text{records})\Big)$$

- **Sintaxis ejecutada en RelaX:**

```text
pi record_key, catalogue_id, year, mag, depth_km (
  sigma country_id = 'MEX' and year >= 2010 and mag >= 7.0 (records)
)
```

- **Árbol de operadores:**

```text
π (record_key, catalogue_id, year, mag, depth_km)
                        │
 σ (country_id = 'MEX' ∧ year >= 2010 ∧ mag >= 7.0)
                        │
                     records
```

- **Operador principal:** **Selección ($\sigma$)**. Evalúa las 287,936 tuplas de `records` (aprovechando el índice `records_year` sobre `year >= 2010`) y descarta casi la totalidad de filas —tanto magnitudes moderadas como grandes sismos marinos clasificados en `country_id = 'outside'`— antes de que la proyección $\pi$ recorte las cinco columnas solicitadas.
- **SQL equivalente ejecutado en la pestaña SQL del observatorio:**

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

- **Resultado verificado (15 filas idénticas en SQLite sobre 287,936 registros y en RelaX sobre `grupo-sismos.txt`):**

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

![Ejecución RelaX Consulta 1](./evidencias/relax-consulta-01.png)

- **Correspondencia entre el SQL y la expresión algebraica:** La cláusula `WHERE` evalúa la conjunción booleana de $\sigma$, mientras que `SELECT DISTINCT` garantiza la semántica conjuntista de $\pi$ sin filas repetidas. Los eventos `us6000ah9t`, `us7000f93v` y `us7000i9bw` aparecen tanto en `usgs-na-2020-2025` como en `usgs-mx-historical` porque el observatorio conserva ambos catálogos sin fusionarlos silenciosamente; asimismo, se recupera el registro terrestre del SSN `ssn-local-81c01bd323843b791355110b-1` (19 de septiembre de 2017, $M\ 7.1$).

---

## Consulta 2: Volumen y magnitud promedio por catálogo, etiqueta descriptiva y proveedor ($\gamma \circ \bowtie \circ \sigma$)

- **Pregunta:** En la ventana instrumental compartida de 1985 a 2025, ¿cuántos registros sísmicos con magnitud mayor o igual a 4.5 aporta cada catálogo registrado, cuál es su etiqueta descriptiva oficial, su agencia proveedora y su magnitud promedio reportada?
- **Expresión en Álgebra Relacional:**

$$R_{\text{filtrados}} \leftarrow \sigma_{\text{year} \ge 1985 \,\land\, \text{year} \le 2025 \,\land\, \text{mag} \ge 4.5}(\text{records})$$

$$R_{\text{reunidos}} \leftarrow R_{\text{filtrados}} \bowtie_{\text{catalogue\_id}} \text{catalogs}$$

$$\text{Resultado} = \gamma_{\text{catalogue\_id},\, \text{label},\, \text{provider};\, \text{count}(\text{record\_key}) \rightarrow \text{total\_sismos},\, \text{avg}(\text{mag}) \rightarrow \text{promedio\_mag}}(R_{\text{reunidos}})$$

- **Sintaxis ejecutada en RelaX:**

```text
gamma catalogue_id, label, provider; count(record_key)->total_sismos, avg(mag)->promedio_mag (
  (sigma year >= 1985 and year <= 2025 and mag >= 4.5 (records)) join catalogs
)
```

- **Árbol de operadores:**

```text
γ (catalogue_id, label, provider; count(record_key)->total_sismos, avg(mag)->promedio_mag)
                                           │
                                   ⋈ (Natural Join)
                            ┌──────────────┴──────────────┐
          σ (year >= 1985 ∧ year <= 2025 ∧ mag >= 4.5)  catalogs
                            │
                         records
```

- **Operador principal:** **Reunión ($\bowtie$) combinada con Agrupación ($\gamma$)** tras el empuje de selección ($\sigma$). Primero $\sigma$ reduce `records` al intervalo 1985–2025 con $M \ge 4.5$; enseguida $\bowtie$ enlaza cada evento con `catalogs` mediante la llave foránea `catalogue_id` (indispensable para obtener `label`, atributo exclusivo de `catalogs`), y finalmente $\gamma$ agrupa en cuatro particiones calculando conteo y promedio.
- **SQL equivalente ejecutado en la pestaña SQL del observatorio:**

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

- **Resultado en SQLite del sistema y en RelaX:** En ambos entornos devuelve **4 filas** (una por cada catálogo de `catalogs.json`). En RelaX, sobre las 27 tuplas reales de muestra, agrupa los 17 registros que cumplen el filtro:

| `catalogue_id` | `label` | `provider` | `total_sismos` (muestra RelaX) | `promedio_mag` (muestra RelaX) |
| :--- | :--- | :--- | ---: | ---: |
| `usgs-mx-historical` | `Mexico region · paper snapshot` | `usgs` | 8 | 7.2625 |
| `usgs-na-2020-2025` | `North America · 2020–2025` | `usgs` | 4 | 6.65 |
| `ssn-mx-historical` | `Mexico · direct SSN · 1900–2026` | `ssn` | 4 | 7.225 |
| `nrcan-ca-historical` | `Canada and surroundings · 1985–2019` | `nrcan` | 1 | 5.1 |

![Resultado SQL Consulta 2](./evidencias/sql-consulta-02.png)

![Ejecución RelaX Consulta 2](./evidencias/relax-consulta-02.png)

- **Correspondencia entre el SQL y la expresión algebraica:** En `sql-explorer.js`, tanto `records` como `catalogs` incluyen las columnas `catalogue_id`, `provider` e `identifier_kind` (donde `identifier_kind` es `NULL` en los catálogos de USGS); usar `JOIN catalogs c USING (catalogue_id)` traduce exactamente la reunión equitativa sobre `catalogue_id` sin descartar filas por comparaciones con `NULL`, mientras que `WHERE` corresponde a $\sigma$ y `GROUP BY` con `COUNT`/`AVG` implementa $\gamma$.

---

## Consulta 3: Auditoría de catálogos sin cobertura sísmica desde 2020 ($- \circ \pi \circ \sigma$)

- **Pregunta:** ¿Qué catálogos dados de alta en la tabla `catalogs` del observatorio no registran ningún sismo a partir del año 2020 en la tabla `records`?
- **Expresión en Álgebra Relacional:**

$$C_{\text{todos}} \leftarrow \pi_{\text{catalogue\_id}}(\text{catalogs})$$

$$C_{\text{recientes}} \leftarrow \pi_{\text{catalogue\_id}}\Big(\sigma_{\text{year} \ge 2020}(\text{records})\Big)$$

$$\text{Resultado} = C_{\text{todos}} - C_{\text{recientes}}$$

- **Sintaxis ejecutada en RelaX:**

```text
(pi catalogue_id (catalogs)) - (pi catalogue_id (sigma year >= 2020 (records)))
```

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

- **Operador principal:** **Diferencia de Conjuntos ($-$)** apoyada en proyección con deduplicación ($\pi$). Filtra los eventos con `year >= 2020` usando el índice `records_year`, proyecta sus identificadores distintos de grado 1 y los resta del universo de `catalogs`.
- **SQL equivalente ejecutado en la pestaña SQL del observatorio:**

```sql
SELECT catalogue_id
FROM catalogs
EXCEPT
SELECT DISTINCT catalogue_id
FROM records
WHERE year >= 2020;
```

- **Resultado verificado (1 fila idéntica en SQLite sobre 287,936 registros y en RelaX sobre `grupo-sismos.txt`):**

| `catalogue_id` |
| :--- |
| `nrcan-ca-historical` |

![Resultado SQL Consulta 3](./evidencias/sql-consulta-03.png)

![Ejecución RelaX Consulta 3](./evidencias/relax-consulta-03.png)

- **Correspondencia entre el SQL y la expresión algebraica:** El operador `EXCEPT` exige que ambas proyecciones tengan grado 1 y dominio compatible (`TEXT`), eliminando duplicados igual que la resta conjuntista $-$. El resultado comprueba directamente en la base que el paquete abierto de NRCan Canadá (`1985–2019`) concluye antes del inicio de `usgs-na-2020-2025` (`2020–2025`).
