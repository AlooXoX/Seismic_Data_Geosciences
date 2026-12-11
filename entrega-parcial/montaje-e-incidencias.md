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
