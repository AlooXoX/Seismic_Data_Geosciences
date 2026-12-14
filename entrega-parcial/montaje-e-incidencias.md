# Montaje del Sistema e Incidencias resueltas

**Versión publicada (GitHub Pages):** https://alooxox.github.io/Seismic_Data_Geosciences/
---
## 1. Funcionamiento del sistema 
  *Seismic Data Observatory* es una aplicación web estática (*buildbless*) que se ejecuta directamente en el navegador para explorar catálogos sísmicos hsitóricos preservados, auditar versiones de origen y comparar secuencias sísmicas en Norteamérica sin depender de Docker ni de un servidor de base de datos externo.

---

## 2. Base de datos identificada y datos cargados

* **Motor de base de datos:** La pestaña **SQL** utiliza **sql.js 1.13.0** (SQLite compilado a WebAssembly) dentro de un Web Worker en modo de solo lectura.
* **Tablas creadas en memoria:**
  * `records`: registros sísmicos activos (`row_no`, `record_key`, `catalogue_id`, `event_id`, `time`, `year`, `mag`, `mag_type`, `depth_km`, `country_id`, `admin1_id`, `source_record_count`, `original_fields`).
  * `catalogs`: metadatos de cada catálogo y agencia proveedora (`catalogue_id`, `provider`).
  * `exact_membership`: membresía de grupos cuando se activa la opción de agrupar copias exactas (`copies=1`).
* **Datos cargados por defecto (`all-catalogs`):** **287,936 registros sísmicos ($M \ge 3.5$)** verificados con hashes SHA-256:
  1. `usgs-na-2020-2025` (USGS Norteamérica, 2020–2025): **14,041** filas.
  2. `usgs-mx-historical` (USGS región México, 1900–2026): **24,994** filas.
  3. `nrcan-ca-historical` (NRCan Canadá, 1985–2019): **6,613** filas (`depth_km` en `NULL` por unidad no documentada).
  4. `ssn-mx-historical` (SSN-UNAM descarga directa, 1900–noviembre 2026): **242,288** filas (`mag_type` en `NULL` por no reportarse en el CSV fuente).
* **Módulo adicional:** Piloto independiente de revisiones ComCat con **36 eventos y 236 versiones**.

---

## 3. Instrucciones de montaje local y publicación

### Ejecución en entorno local
Desde una computadora con Git y Python 3.10+:

```bash
git clone [https://github.com/AlooXoX/Seismic_Data_Geosciences.git](https://github.com/AlooXoX/Seismic_Data_Geosciences.git)
cd Seismic_Data_Geosciences
python scripts/build_catalogs.py --verify-only
python -m http.server 8787 --bind 127.0.0.1 --directory system/dist
```

Y proceda abrir desde su navegador http://127.0.0.1:8787/

![Sistema corriendo en entorno local](./evidencias/levantamiento.png)
*Ejecución local del observatorio en [http://127.0.0.1:8787/](http://127.0.0.1:8787/)*

---

## 4. Incidencias encontradas durante el montaje y solución

### Incidencia 1: El sitio no se publicaba automáticamente al hacer `git push`
* **Qué ocurrió:** Al crear el fork y subir cambios a `main`, la dirección de GitHub Pages devolvía error `404` y no iniciaba ningún despliegue automático.
* **Causa:** El archivo `.github/workflows/pages.yml` utiliza únicamente el disparador manual `on: workflow_dispatch:` y publica solo el directorio `system/dist`.
* **Cómo se resolvió:** Se cambió la fuente de GitHub Pages a *GitHub Actions* y se lanzó manualmente el workflow `Publish seismic explorer` hasta completar los trabajos `validate` y `deploy`.
  
![Evidencia](./evidencias/incidencia-02.png)
*Despliegue manual del workflow Publish seismic explorer en GitHub Actions para habilitar GitHub Pages.*

### Incidencia 2: Error `ValueError` en Windows al verificar activos comprimidos
* **Qué intentó ejecutarse:** `python scripts/build_transport_assets.py --verify-only`.
* **Punto de fallo y mensaje:** Falló en la línea 37 dentro de `build()` con `ValueError` al recomprimir en memoria los activos `.gz` en Windows, debido a diferencias locales de saltos de línea (`CRLF`) / compresión `zlib`.
* **Cómo se diagnosticó y resolvió:** Se comprobó con `python scripts/build_catalogs.py --verify-only` que los 4 catálogos originales mantenían sus hashes SHA-256 intactos, se verificó el cargador con Node.js (`node tests/test_sql_explorer.cjs`) y se levantó `system/dist` sin sobrescribir los `.gz` para conservar intacta la validación en Ubuntu de GitHub Actions.

![Evidencia](./evidencias/incidencia-01.png)
*Error arrojado en la terminal al ejecutar los comandos para la auditoría y validación para la ejecución local*
