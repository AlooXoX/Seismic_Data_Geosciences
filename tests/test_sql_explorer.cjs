'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs');
const Q=require('../system/dist/sql-explorer.js');
const init=require('../system/dist/vendor/sqljs/sql-wasm.js');
async function main(){
  let checks=0;const test=async(name,fn)=>{await fn();checks++;console.log('PASS '+name);};
  const SQL=await init({wasmBinary:fs.readFileSync('system/dist/vendor/sqljs/sql-wasm.wasm')});
  await test('one read-only statement preserves quoted semicolons, comments and escaped literals',()=>{
    for(const text of ["SELECT ';' AS value; -- end",'/* begin */ WITH x(v) AS (SELECT 1) SELECT v FROM x;',"SELECT 'it''s; safe'",'SELECT "name;part" FROM records',"SELECT REPLACE('DELETE','D','X')"])assert(Q.validateSQL(text));
    for(const text of ['DELETE FROM records','PRAGMA query_only=OFF','SELECT 1; DELETE FROM records','SELECT 1; SELECT 2','WITH x AS (SELECT 1) DELETE FROM records','SELECT 1 /* never closes',"SELECT 'unterminated"]){assert.throws(()=>Q.validateSQL(text));}
  });
  let handle;
  await test('SQLite import preserves multiplicity, source fields and unknown depth without mutating inputs',async()=>{
    const payload={key:'verified-selection',evidence:{sha256:'abc'},catalogs:[{id:'known',provider:'usgs'},{id:'unknown',provider:'nrcan'}],records:[
      {record_key:'same',catalogue_id:'known',event_id:'s',mag:0,mag_type:'mb',depth_km:-1,original_fields:{raw:'<unmodified>'}},
      {record_key:'same',catalogue_id:'known',event_id:'s',mag:0,mag_type:'mB',depth_km:0},
      {record_key:'local-key',catalogue_id:'unknown',event_id:'local-key',mag:3.5,mag_type:null,depth_km:null}
    ]};const before=JSON.stringify(payload);handle=await Q.createDatabase(SQL,payload);
    assert.equal(JSON.stringify(payload),before);assert.equal(handle.metadata.recordCount,3);
    assert.deepEqual(Q.execute(handle.db,'SELECT row_no,record_key,mag_type,depth_km FROM records ORDER BY row_no').rows,[[1,'same','mb',-1],[2,'same','mB',0],[3,'local-key',null,null]]);
    assert.equal(Q.execute(handle.db,"SELECT COUNT(*) FROM records r JOIN catalogs c USING(catalogue_id)").rows[0][0],3);
    assert.equal(Q.execute(handle.db,"SELECT original_fields FROM records WHERE row_no=1").rows[0][0],'{"raw":"<unmodified>"}');
    assert.throws(()=>handle.db.run('DELETE FROM records'),/readonly/);
    for(const query of ['INSERT INTO records(row_no) VALUES(4)','SELECT 1; UPDATE records SET mag=7','WITH x AS(SELECT 1) DELETE FROM records'])assert.throws(()=>Q.execute(handle.db,query));
    assert.equal(Q.execute(handle.db,'SELECT COUNT(*) FROM records').rows[0][0],3);
  });
  await test('result limit is explicit and zero-row queries retain column names',()=>{
    const result=Q.execute(handle.db,'SELECT record_key FROM records ORDER BY row_no',{limit:2});assert.equal(result.rowCount,2);assert(result.truncated);assert.equal(result.limit,2);
    assert.deepEqual(Q.execute(handle.db,'SELECT mag FROM records WHERE 0').columns,['mag']);assert.deepEqual(Q.execute(handle.db,'SELECT mag FROM records WHERE 0').rows,[]);
    handle.db.close();
  });
  await test('browser client is lazy, snapshots are reusable and timeouts dispose isolated workers',async()=>{
    let created=0,terminated=0;
    const factory=()=>{created++;return {postMessage(m){if(m.type==='load')setTimeout(()=>this.onmessage({data:{id:m.id,result:{recordCount:1,selectionKey:m.payload.key}}}),1);},terminate(){terminated++;}};};
    const client=Q.create({workerFactory:factory,timeoutMs:10});assert.equal(created,0);
    await client.setData({key:'a',records:[],catalogs:[]});assert.equal(created,1);assert.equal((await client.setData({key:'a'})).recordCount,1);
    await assert.rejects(client.query('SELECT 1'),e=>e.code==='SQL_TIMEOUT');assert.equal(terminated,1);assert.equal(client.isReady(),false);
    await assert.rejects(client.query('SELECT 1'),e=>e.code==='SQL_NOT_READY');client.dispose();
  });
  await test('a replacement snapshot survives rejection of the cancelled previous load',async()=>{
    let n=0;const client=Q.create({workerFactory:()=>{const instance=++n;return {postMessage(m){if(instance>1)setTimeout(()=>this.onmessage({data:{id:m.id,result:{selectionKey:m.payload.key}}}),1);},terminate(){}};}});
    const first=client.setData({key:'old',records:[],catalogs:[]}).catch(e=>e.code);
    const second=client.setData({key:'new',records:[],catalogs:[]});assert.equal(await first,'SQL_CANCELLED');assert.equal((await second).selectionKey,'new');assert(client.isReady());client.dispose();
  });
  await test('exact-copy SQL separates selected groups from represented source rows and keeps complete membership',async()=>{
    const payload={key:'exact',evidence:{count_unit:'exact_source_record_groups'},catalogs:[{id:'a'},{id:'b'}],records:[
      {record_key:'a~one',catalogue_id:'a',exact_group_key:'group-one',source_record_count:2},
      {record_key:'a~two',catalogue_id:'a',source_record_count:1}
    ],exact_membership:[
      {group_key:'group-one',representative_key:'a~one',member_key:'a~one',catalogue_id:'a',source_event_id:'one'},
      {group_key:'group-one',representative_key:'a~one',member_key:'b~one',catalogue_id:'b',source_event_id:'one'}
    ]};
    const grouped=await Q.createDatabase(SQL,payload);
    assert.equal(grouped.metadata.countUnit,'exact_source_record_groups');
    assert.deepEqual(Q.execute(grouped.db,'SELECT COUNT(*), SUM(source_record_count) FROM records').rows,[[2,3]]);
    assert.deepEqual(Q.execute(grouped.db,'SELECT member_key FROM exact_membership ORDER BY member_key').rows,[['a~one'],['b~one']]);
    assert.equal(Q.execute(grouped.db,'SELECT COUNT(*) FROM exact_membership m JOIN catalogs c USING(catalogue_id)').rows[0][0],2);
    grouped.db.close();
    for(const members of [[],payload.exact_membership.slice(0,1),[payload.exact_membership[0],{...payload.exact_membership[1],representative_key:'missing'}]])await assert.rejects(Q.createDatabase(SQL,{...payload,exact_membership:members}),e=>e.code==='SQL_DATA');
    await assert.rejects(Q.createDatabase(SQL,{...payload,records:[{...payload.records[0],source_record_count:0}]}),e=>e.code==='SQL_DATA');
  });
  await test('Mejora 1: dimensions (countries, admin1_regions), candidate_pairs and composite index work on all 287,936 records',async()=>{
    const registry=JSON.parse(fs.readFileSync('system/dist/data/catalogs.json','utf8'));
    const cidx=JSON.parse(fs.readFileSync('system/dist/data/country-index.json','utf8'));
    const aidx=JSON.parse(fs.readFileSync('system/dist/data/admin1-index.json','utf8'));
    const cand=JSON.parse(fs.readFileSync('system/dist/sequences/data/candidates_3_5.json','utf8'));
    const countries=cidx.regions.map(r=>({country_id:r.id,name_es:r.label.es,name_en:r.label.en}));
    const admin1_regions=[
      ...aidx.regions.map(r=>({admin1_id:r.id,country_id:r.country_id,region_name:r.label.es})),
      ...aidx.special_regions.map(r=>({admin1_id:r.id,country_id:null,region_name:r.label.es}))
    ];
    const records=[];
    for(const c of registry.catalogs){
      const pack=JSON.parse(fs.readFileSync('system/dist/'+c.events_url,'utf8'));
      const cIds=cidx.catalogs[c.id].country_ids,aIds=aidx.catalogs[c.id].admin1_ids;
      for(let i=0;i<pack.rows.length;i++){
        const e=Object.fromEntries(pack.fields.map((k,j)=>[k,pack.rows[i][j]]));
        records.push({record_key:c.id+'~'+e.id,catalogue_id:c.id,event_id:c.identifier_kind==='derived_row_key'?null:e.id,
          time:e.time,year:Number(e.time.slice(0,4)),latitude:e.latitude,longitude:e.longitude,mag:e.mag,
          mag_type:e.magType??null,depth_km:c.provider==='nrcan'?null:e.depth,country_id:cIds[i],admin1_id:aIds[i],provider:c.provider});
      }
    }
    const full=await Q.createDatabase(SQL,{key:'full-287936',records,catalogs:registry.catalogs,countries,admin1_regions,candidate_pairs:cand.pairs});
    assert.equal(full.metadata.recordCount,287936);
    assert.equal(full.metadata.countryCount,50);
    assert.equal(full.metadata.admin1Count,747);
    assert.equal(full.metadata.candidatePairCount,2989);
    // Verificacion 1: PRAGMA foreign_key_check y JOIN geografico sin claves huerfanas
    const fkCheck=full.db.exec('PRAGMA foreign_key_check;');
    assert.equal(fkCheck.length,0,'Zero foreign-key violations across 287,936 records and dimensions');
    const joined=Q.execute(full.db,"SELECT c.name_es, a.region_name, COUNT(*) AS n FROM records r JOIN admin1_regions a USING (admin1_id) JOIN countries c ON c.country_id = r.country_id WHERE r.country_id='MEX' GROUP BY c.name_es, a.region_name ORDER BY n DESC");
    assert(joined.rows.length>=30 && joined.rows[0][0]==='M\u00e9xico');
    assert.equal(Q.execute(full.db,'SELECT COUNT(*) FROM records r JOIN admin1_regions a USING (admin1_id) JOIN countries c ON c.country_id = r.country_id').rows[0][0],287936);
    // Verificacion 2: 2,989 pares candidatos, delta_mag medio ~ +0.130 y 889 con M >= 4.5 en ambas fuentes
    const pairsAgg=Q.execute(full.db,'SELECT COUNT(*), AVG(p.delta_mag), SUM(CASE WHEN s.mag>=4.5 AND u.mag>=4.5 THEN 1 ELSE 0 END) FROM candidate_pairs p JOIN records s ON s.record_key=p.ssn_record_key JOIN records u ON u.record_key=p.usgs_record_key').rows[0];
    assert.equal(pairsAgg[0],2989);
    assert(Math.abs(pairsAgg[1]-0.130)<0.002,'Mean SSN - ComCat delta_mag ~ +0.130');
    assert.equal(pairsAgg[2],889);
    // Verificacion 3: EXPLAIN QUERY PLAN confirma uso del indice compuesto records_country_year_mag
    const plan=full.db.exec("EXPLAIN QUERY PLAN SELECT record_key, catalogue_id, year, mag, depth_km FROM records WHERE country_id='MEX' AND year>=2010 AND mag>=7.0");
    const detail=JSON.stringify(plan);
    assert(detail.includes('records_country_year_mag'),'Query planner uses records_country_year_mag: '+detail);
    full.db.close();
  });
  console.log(JSON.stringify({passed:checks}));
}
main().catch(e=>{console.error(e);process.exitCode=1;});
