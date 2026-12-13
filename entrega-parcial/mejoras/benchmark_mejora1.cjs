'use strict';
const fs = require('node:fs');
const { performance } = require('node:perf_hooks');
const Q = require('../../system/dist/sql-explorer.js');
const init = require('../../system/dist/vendor/sqljs/sql-wasm.js');

function median(values) {
  const s = [...values].sort((a, b) => a - b);
  const m = Math.floor(s.length / 2);
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}

async function main() {
  const SQL = await init({ wasmBinary: fs.readFileSync('system/dist/vendor/sqljs/sql-wasm.wasm') });
  const registry = JSON.parse(fs.readFileSync('system/dist/data/catalogs.json', 'utf8'));
  const cidx = JSON.parse(fs.readFileSync('system/dist/data/country-index.json', 'utf8'));
  const aidx = JSON.parse(fs.readFileSync('system/dist/data/admin1-index.json', 'utf8'));
  const cand = JSON.parse(fs.readFileSync('system/dist/sequences/data/candidates_3_5.json', 'utf8'));

  const recordsBefore = [], recordsAfter = [];
  for (const c of registry.catalogs) {
    const pack = JSON.parse(fs.readFileSync('system/dist/' + c.events_url, 'utf8'));
    const cIds = cidx.catalogs[c.id].country_ids, aIds = aidx.catalogs[c.id].admin1_ids;
    for (let i = 0; i < pack.rows.length; i++) {
      const e = Object.fromEntries(pack.fields.map((k, j) => [k, pack.rows[i][j]]));
      const base = {
        record_key: c.id + '~' + e.id, catalogue_id: c.id,
        event_id: c.identifier_kind === 'derived_row_key' ? null : e.id,
        time: e.time, year: Number(e.time.slice(0, 4)),
        latitude: e.latitude, longitude: e.longitude, mag: e.mag,
        mag_type: e.magType ?? null, depth_km: c.provider === 'nrcan' ? null : e.depth,
        country_id: cIds[i], provider: c.provider
      };
      recordsBefore.push({ ...base, admin1_id: null });
      recordsAfter.push({ ...base, admin1_id: aIds[i] });
    }
  }

  const countries = cidx.regions.map(r => ({ country_id: r.id, name_es: r.label.es, name_en: r.label.en }));
  const admin1_regions = [
    ...aidx.regions.map(r => ({ admin1_id: r.id, country_id: r.country_id, region_name: r.label.es })),
    ...aidx.special_regions.map(r => ({ admin1_id: r.id, country_id: null, region_name: r.label.es }))
  ];

  // Base ANTES (sin dimensiones pobladas, admin1_id en NULL, sin indice compuesto)
  const beforeDb = await Q.createDatabase(SQL, {
    key: 'before', records: recordsBefore, catalogs: registry.catalogs, compositeIndex: false
  });
  // Base DESPUES (con dimensiones, 2989 candidate_pairs, admin1_id poblado e indice compuesto)
  const afterDb = await Q.createDatabase(SQL, {
    key: 'after', records: recordsAfter, catalogs: registry.catalogs,
    countries, admin1_regions, candidate_pairs: cand.pairs, compositeIndex: true
  });

  const q1 = "SELECT DISTINCT record_key, catalogue_id, year, mag, depth_km FROM records WHERE country_id = 'MEX' AND year >= 2010 AND mag >= 7.0 ORDER BY year DESC, mag DESC, catalogue_id ASC";
  const planBefore = beforeDb.db.exec('EXPLAIN QUERY PLAN ' + q1)[0].values.map(v => v[3]).join(' | ');
  const planAfter = afterDb.db.exec('EXPLAIN QUERY PLAN ' + q1)[0].values.map(v => v[3]).join(' | ');

  const timesBefore = [], timesAfter = [];
  for (let r = 0; r < 60; r++) {
    const t0 = performance.now(); Q.execute(beforeDb.db, q1); timesBefore.push(performance.now() - t0);
    const t1 = performance.now(); Q.execute(afterDb.db, q1); timesAfter.push(performance.now() - t1);
  }

  const fkViolations = afterDb.db.exec('PRAGMA foreign_key_check;').length;
  const adminNonNullBefore = Q.execute(beforeDb.db, 'SELECT COUNT(admin1_id) FROM records').rows[0][0];
  const adminNonNullAfter = Q.execute(afterDb.db, 'SELECT COUNT(admin1_id) FROM records').rows[0][0];
  const geoJoinCount = Q.execute(afterDb.db, 'SELECT COUNT(*) FROM records r JOIN admin1_regions a USING (admin1_id) JOIN countries c ON c.country_id = r.country_id').rows[0][0];
  const topStatesMex = Q.execute(afterDb.db, "SELECT a.region_name, COUNT(*) AS sismos FROM records r JOIN admin1_regions a USING (admin1_id) WHERE r.country_id='MEX' AND r.admin1_id NOT LIKE 'admin1-%' GROUP BY a.region_name ORDER BY sismos DESC LIMIT 5").rows;
  const pairStats = Q.execute(afterDb.db, 'SELECT COUNT(*), ROUND(AVG(p.delta_mag), 4), SUM(CASE WHEN s.mag >= 4.5 AND u.mag >= 4.5 THEN 1 ELSE 0 END) FROM candidate_pairs p JOIN records s ON s.record_key = p.ssn_record_key JOIN records u ON u.record_key = p.usgs_record_key').rows[0];

  const report = {
    dataset_records: 287936,
    before: {
      populated_tables: ['catalogs (4)', 'records (287936)', 'exact_membership (0)'],
      records_with_admin1_id: adminNonNullBefore,
      candidate_pairs_rows: 0,
      query_plan_consulta_1: planBefore,
      median_query_ms_60_runs: Number(median(timesBefore).toFixed(3))
    },
    after: {
      populated_tables: ['catalogs (4)', 'records (287936)', 'exact_membership (0)', 'countries (50)', 'admin1_regions (747)', 'candidate_pairs (2989)'],
      records_with_admin1_id: adminNonNullAfter,
      foreign_key_violations: fkViolations,
      geo_join_matched_records: geoJoinCount,
      top_5_mexican_states_by_records: topStatesMex,
      candidate_pairs_audit: {
        total_pairs: pairStats[0],
        mean_delta_mag_ssn_minus_comcat: pairStats[1],
        pairs_both_m_ge_4_5: pairStats[2]
      },
      query_plan_consulta_1: planAfter,
      median_query_ms_60_runs: Number(median(timesAfter).toFixed(3)),
      speedup_factor: Number((median(timesBefore) / Math.max(median(timesAfter), 0.001)).toFixed(2))
    }
  };
  fs.writeFileSync('entrega-parcial/mejoras/resultados_mejora1.json', JSON.stringify(report, null, 2) + '\n', 'utf8');
  console.log(JSON.stringify(report, null, 2));
  beforeDb.db.close();
  afterDb.db.close();
}
main().catch(e => { console.error(e); process.exitCode = 1; });
