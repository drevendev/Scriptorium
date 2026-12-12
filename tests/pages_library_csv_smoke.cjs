/* Run shipped catalogue CSV serializer against the pinned eleven-book evidence, not fixtures. */
"use strict";
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const root=path.resolve(__dirname,"..");
const source=fs.readFileSync(path.join(root,"assets/pages-reader.js"),"utf8");
const catalog=JSON.parse(fs.readFileSync(path.join(root,"assets/evidence-snapshot.json"),"utf8"));
const html=fs.readFileSync(path.join(root,"index.html"),"utf8");
const cards=[...html.matchAll(/<article class="book(?: book-research)?" data-status="(measured|pending)" data-catalog-key="([a-z]+)">/g)]
  .map(match=>({dataset:{status:match[1],catalogKey:match[2]},hidden:false}));
const catalogGrid={children:[...cards]};
assert.equal(cards.length,13);
const section=(first,last)=>{
  const start=source.indexOf(first),end=source.indexOf(last,start);
  assert.ok(start>=0&&end>start,first);
  return source.slice(start,end);
};
const metricMap=new Function(section("  const metrics =","  const names =")+"return metrics;")();
let downloaded=null,filename="",clicks=0;
const browserUrl={createObjectURL(blob){downloaded=blob;return "blob:catalog";},revokeObjectURL(){}};
const doc={createElement(tag){assert.equal(tag,"a");return {
  set href(v){assert.equal(v,"blob:catalog");},
  set download(v){filename=v;},click(){clicks++;},remove(){}
};},body:{appendChild(){}}};
const run=new Function("metrics","catalogCards","catalogGrid","data","URL","document","setTimeout",
  section("  let expandedCatalogDocument=null;","  let currentBook =")+
  section("  function isNumeric(x) {","  function getBook(key) {")+
  section("  function unit(id) {","  function insertText(")+
  section("  function csvText(value) {","  function serializePairCsv(report) {")+
  section("  function serializeLibraryCsv(doc, orderedKeys=null) {","  function updatePair() {")+
  "return {verify,serializeLibraryCsv,exportLibraryCsv,exportCatalogCsv,csvText};"
)(metricMap,cards,catalogGrid,catalog,browserUrl,doc,()=>{});
const csv=run.serializeLibraryCsv(catalog);
assert.equal(fs.readFileSync(path.join(root,"assets/scriptorium-ru-measured-metrics.csv"),"utf8"),csv,
  "committed no-JavaScript CSV must exactly match the validated browser serializer");
assert.match(html, /<a id="library-static-csv" href="\.\/assets\/scriptorium-ru-measured-metrics\.csv" download="scriptorium-ru-measured-metrics\.csv">/);
assert.match(html, /<noscript>[\s\S]*?<a href="\.\/assets\/scriptorium-ru-measured-metrics\.csv"/);
assert.ok(csv.startsWith("\uFEFFexport_schema,scientific_claim,"));
const records=csv.slice(1).trimEnd().split("\r\n");
const headers=records[0].split(",");
assert.equal(records.length,299);
const parse=line=>[...line.matchAll(/"((?:[^"]|"")*)"(?:,|$)/g)]
  .map(m=>m[1].replaceAll('""','"'));
const rows=records.slice(1).map(parse);
for(const row of rows)assert.equal(row.length,headers.length);
const column=name=>headers.indexOf(name);
const index=Object.fromEntries(headers.map((name,i)=>[name,i]));
const selected=run.serializeLibraryCsv(catalog,["shishmareva","beketova"]);
const selectedRows=selected.slice(1).trimEnd().split("\r\n").slice(1).map(parse);
assert.equal(selectedRows.length,40,"29 Shishmareva rows and 11 Beketova rows, including unavailable metrics");
assert.deepEqual([...new Set(selectedRows.map(row=>row[index.book_key]))],
  ["shishmareva","beketova"],"Subset order follows the visible catalogue");
assert.ok(selectedRows.every(row=>row[index.scientific_claim]==="DIAGNOSTIC_ONLY" &&
  row[index.m2_source_matched]==="0" && /^[a-f0-9]{64}$/.test(row[index.source_sha256])));
assert.equal(selectedRows.filter(row=>row[index.actual]==="").length,5,"Preserve NOT_RUN as empty actual, not zero");
assert.throws(()=>run.serializeLibraryCsv(catalog,[]),/некорректный выбор/);
assert.throws(()=>run.serializeLibraryCsv(catalog,["shishmareva","shishmareva"]),/некорректный выбор/);
assert.throws(()=>run.serializeLibraryCsv(catalog,["darwin"]),/не измерена/);
assert.throws(()=>run.serializeLibraryCsv(catalog,["unknown"]),/не измерена/);


// Every vocabulary unit must match the installed Russian metric catalogue:
// word-form totals are not UASZ window measurements.
const vocabularyUnits=new Map([
  ["fantlab.vocabulary.unique_words","слова"],
  ["fantlab.vocabulary.active_dictionary","слова"],
  ["fantlab.vocabulary.active_nondictionary","слова"],
  ["fantlab.vocabulary.uasz_3000","уникальные словарные формы на окно"],
  ["fantlab.vocabulary.uasz_10000","уникальные словарные формы на окно"],
  ["fantlab.vocabulary.uasz_100000","уникальные словарные формы на окно"],
]);
let vocabularyRows=0;
for(const row of rows){
  if(vocabularyUnits.has(row[index.metric_id])){
    assert.equal(row[index.unit],vocabularyUnits.get(row[index.metric_id]),
      "Incorrect vocabulary unit: "+row[index.metric_id]);
    vocabularyRows++;
  }
}
const expectedVocabularyRows=catalog.books.filter(b=>b.text_status==="measured")
  .flatMap(b=>b.metrics).filter(m=>vocabularyUnits.has(m.id)).length;
assert.equal(vocabularyRows,expectedVocabularyRows);
assert.ok(!csv.includes('"словоформы / окно, по профилю"'));

assert.ok(Object.values(index).every(Number.isInteger));
assert.equal(rows.filter(r=>r[index.actual]!=="").length,249);
assert.equal(rows.filter(r=>r[index.actual]==="").length,49);
assert.equal(new Set(rows.map(r=>r[index.book_key])).size,11);
assert.equal(rows.filter(r=>r[index.book_key]==="darwin"||r[index.book_key]==="petersburg").length,0);
for(const row of rows){
  assert.equal(row[index.scientific_claim],"DIAGNOSTIC_ONLY");
  assert.equal(row[index.fantlab_input_identity],"UNKNOWN");
  assert.equal(row[index.m2_source_matched],"0");
  assert.match(row[index.source_sha256],/^[0-9a-f]{64}$/);
  assert.ok(row[index.metrics_profile].startsWith("scriptorium-metrics-v"));
  if(row[index.actual]==="")assert.notEqual(row[index.actual_status],"measured");
  else assert.equal(row[index.actual_status],"measured");
  if(row[index.fantlab_reference_display]==="")assert.notEqual(row[index.reference_status],"DISPLAY_REFERENCE_ONLY");
}
const road=rows.find(r=>r[index.book_key]==="road"&&r[index.metric_id]==="fantlab.general.characters");
assert.equal(road[index.actual],"442656");
assert.equal(road[index.fantlab_reference_display],"438439");
assert.equal(road[index.source_revision_id],"5585836");
const oblomov=rows.find(r=>r[index.book_key]==="oblomov"&&r[index.metric_id]==="fantlab.general.characters");
assert.equal(oblomov[index.actual],"930248");
assert.equal(oblomov[index.fantlab_reference_display],"");
assert.equal(oblomov[index.reference_status],"UNKNOWN");
assert.equal(oblomov[index.source_revision_id],"5724579");
assert.equal(oblomov[index.translator_name],"");
assert.equal(rows.filter(r=>r[index.book_key]==="oblomov"&&r[index.actual]==="").length,5);
const humiliated=rows.find(r=>r[index.book_key]==="humiliated"&&r[index.metric_id]==="fantlab.general.characters");
assert.equal(humiliated[index.actual],"713925");
assert.equal(humiliated[index.fantlab_reference_display],"");
assert.equal(humiliated[index.reference_status],"UNKNOWN");
assert.equal(humiliated[index.source_revision_id],"5611473");
assert.equal(humiliated[index.source_sha256],"ffc6825db7f442c7df93136e8ddf90ce44be8801cdbaa727d5fe642db3fad8fa");
assert.equal(rows.filter(r=>r[index.book_key]==="humiliated"&&r[index.actual]==="").length,5);
const shishmareva=rows.find(r=>r[index.book_key]==="shishmareva"&&r[index.metric_id]==="fantlab.general.characters");
assert.equal(shishmareva[index.actual],"572587");
assert.equal(shishmareva[index.source_revision_id],"5634933");
assert.equal(shishmareva[index.translator_id],"maria-shishmareva");
assert.equal(shishmareva[index.translator_name],"Мария Шишмарёва");
assert.equal(rows.filter(r=>r[index.book_key]==="shishmareva"&&r[index.actual]==="").length,5);
const beketova=rows.find(r=>r[index.book_key]==="beketova"&&r[index.metric_id]==="fantlab.general.characters");
assert.equal(beketova[index.translator_name],"Александра Андреевна Бекетова");
assert.equal(beketova[index.original_language],"fr");
const missing=rows.find(r=>r[index.actual]==="");
assert.equal(missing[index.actual],"");
const zero=structuredClone(catalog);
zero.books[0].metrics[0].actual=0;
assert.equal(parse(run.serializeLibraryCsv(zero).slice(1).split("\r\n")[1])[index.actual],"0");
const injected=structuredClone(catalog);
injected.books[0].display_title="\u200B=HYPERLINK(1,2)";
assert.match(run.serializeLibraryCsv(injected),/'\u200B=HYPERLINK\(1,2\)/);
const invalid=structuredClone(catalog);
invalid.books.find(b=>b.key==="road").source_sha256="0".repeat(64);
assert.throws(()=>run.serializeLibraryCsv(invalid),/подмена|Подмена|закрепл/);
const altered=structuredClone(catalog);
altered.scientific_claim="REPRODUCED";
assert.throws(()=>run.serializeLibraryCsv(altered),/научный статус/);
(async()=>{
  run.exportLibraryCsv();
  assert.equal(clicks,1);
  assert.equal(filename,"scriptorium-ru-measured-metrics.csv");
  assert.equal(await downloaded.text(),csv.replace(/^\uFEFF/,""));
  const bytes=new Uint8Array(await downloaded.arrayBuffer());
  assert.deepEqual([...bytes.slice(0,3)],[0xef,0xbb,0xbf]);
  catalogGrid.children=[cards.find(card=>card.dataset.catalogKey==="shishmareva"),
    cards.find(card=>card.dataset.catalogKey==="beketova")];
  run.exportCatalogCsv();
  assert.equal(clicks,2);
  assert.equal(filename,"scriptorium-ru-filtered-metrics.csv");
  assert.equal(await downloaded.text(),selected.replace(/^\uFEFF/,""));
  const filteredBytes=new Uint8Array(await downloaded.arrayBuffer());
  assert.deepEqual([...filteredBytes.slice(0,3)],[0xef,0xbb,0xbf]);
  catalogGrid.children=[cards.find(card=>card.dataset.catalogKey==="darwin")];
  assert.throws(()=>run.exportCatalogCsv(),/некорректный выбор/);
  assert.equal(clicks,2,"No download for a pending-only filter");
  console.log("Reader full and filtered catalogue CSV: source-verified rows, visible order, status-only and unsafe negatives PASS");
})().catch(error=>{console.error(error);process.exitCode=1;});
