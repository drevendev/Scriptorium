/* Exercise shipped one-edition Markdown export on all eleven pinned source-free books. */
"use strict";
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const root=path.resolve(__dirname,"..");
const source=fs.readFileSync(path.join(root,"assets/pages-reader.js"),"utf8");
const catalog=JSON.parse(fs.readFileSync(path.join(root,"assets/evidence-snapshot.json"),"utf8"));
function section(start,end) {
  const a=source.indexOf(start),b=source.indexOf(end,a+start.length);
  assert.ok(a>=0&&b>a,"Missing shipped code: "+start);
  return source.slice(a,b);
}
const shared=section("  function markdownCell(value) {","  function serializePairMarkdown(");
const deltas=section("  function diagnosticDelta(m) {","  function makeTableRow(m) {");
const feature=section("  function serializeBookMarkdown(book) {",
                      "  // Print the selected metric's exact, source-backed table");
const getBook=key=>catalog.books.find(b=>b.key===key&&b.text_status==="measured");
const isNumeric=n=>typeof n==="number"&&Number.isFinite(n);
const pretty=(n,places=2)=>new Intl.NumberFormat("ru-RU",{maximumFractionDigits:places}).format(n);
const unit=id=>id.endsWith("_percent")?"%":"измеренная единица";
const label=id=>id;
const button={disabled:false};
let clicked=0,filename="",downloadBlob,verified=0;
const browserUrl={createObjectURL(blob){downloadBlob=blob;return "blob:single"},revokeObjectURL(){}};
const browserDocument={
  createElement(tag){
    assert.equal(tag,"a");
    return {set href(v){assert.equal(v,"blob:single")},
            set download(v){filename=v},click(){clicked++},remove(){}};
  },
  body:{appendChild(){}}
};
const actions=new Function("data","getBook","getSingleBook","currentBook","singleMarkdownButton",
  "isNumeric","label","unit","pretty","verify","URL","document","setTimeout",
  deltas+shared+feature+"\nreturn {serializeBookMarkdown,exportSelectedMarkdown};"
)(catalog,getBook,getBook,"anna",button,isNumeric,label,unit,pretty,doc=>{
  assert.equal(doc,catalog); verified++;
},browserUrl,browserDocument,()=>{});
const measured=catalog.books.filter(book=>book.text_status==="measured");
assert.equal(measured.length,11);
let fields=0;
for(const book of measured) {
  const text=actions.serializeBookMarkdown(book);
  const rows=text.split("\n").filter(row=>/^\| (fantlab|scriptorium)\./.test(row));
  assert.equal(rows.length,book.metrics.length,book.key);
  assert.ok(text.includes(book.source_sha256),book.key);
  assert.match(text,/DIAGNOSTIC_ONLY[\s\S]*UNKNOWN[\s\S]*M2: 0\/5/);
  assert.ok(!text.includes("undefined"),book.key);
  assert.equal(actions.serializeBookMarkdown(book),text);
  fields+=rows.length;
}
assert.equal(fields,298);
const anna=getBook("anna"),beketova=getBook("beketova");
const translated=actions.serializeBookMarkdown(beketova);
assert.ok(translated.includes(beketova.translator.name));
assert.ok(translated.includes(beketova.translator.id));
assert.match(translated,/UNKNOWN/);
assert.match(translated,/^\| .* \| NOT_RUN \|/m.test(translated)
  ? /NOT_RUN/ : /DIAGNOSTIC_ONLY/);
const shishmareva=getBook("shishmareva");
assert.ok(actions.serializeBookMarkdown(shishmareva).includes("Мария Шишмарёва"));
assert.ok(actions.serializeBookMarkdown(shishmareva).includes("5634933"));
const injection=actions.serializeBookMarkdown({...anna,display_title:"Danger | *bold* <script> [link]"});
assert.ok(injection.includes("Danger \\| \\*bold\\* &lt;script&gt; \\[link\\]"));
assert.ok(!injection.includes("Danger | *bold* <script> [link]"));
const zero=actions.serializeBookMarkdown({...anna,metrics:anna.metrics.map((m,i)=>
  i===0?{...m,actual:0,status:"measured"}:m)});
assert.match(zero,/^\| fantlab\.[^|]+ \| fantlab\.[^|]+ \| 0 \|/m);
const failures=[
  {...anna,source_sha256:"invalid"},
  {...anna,metrics:[...anna.metrics,{...anna.metrics[0]}]},
  {...anna,metrics:anna.metrics.map((m,i)=>i?m:{...m,actual:null,status:"measured"})},
  {...beketova,translator:null},
  {...anna,text_status:"pending"},
  {...anna,metrics:anna.metrics.map((m,i)=>i?m:{...m,actual:Infinity})}
];
for(const bad of failures) assert.throws(()=>actions.serializeBookMarkdown(bad));

const projection=section("  const completeMetricDefinitions","  let expandedCompletePair=null")+
  section("  function projectExpandedCatalog","  async function initializeCatalogMode")+
  section("  function getSingleBook","  function updateSingle");
const snapshotRaw=fs.readFileSync(path.join(root,"assets/evidence-snapshot.json"),"utf8");
const receiptRaw=fs.readFileSync(path.join(root,"assets/beketova-complete-diagnostic.json"),"utf8");
const expandedActions=new Function("data","snapshotRaw","receiptRaw","getBook","isNumeric","label","unit","pretty",
  projection+deltas+shared+section("  function serializeBookMarkdown(book) {","  function exportSelectedMarkdown() {")+
  `const snapshot=parseCompleteSnapshot(snapshotRaw,data);
  let active=projectExpandedCatalog(data,expandedCompletePairProjection(receiptRaw,snapshot,getBook("beketova")));
  const activeCatalogDocument=()=>active;
  return {getSingleBook,serializeBookMarkdown,restore:()=>{active=data}};`
)(catalog,snapshotRaw,receiptRaw,getBook,isNumeric,label,unit,pretty);
const expandedBook=expandedActions.getSingleBook("beketova");
assert.equal(expandedBook.metrics.length,29);
assert.equal(expandedBook.measured,24);
assert.equal(expandedBook.unavailable,5);
for(const row of JSON.parse(receiptRaw).metrics){
  const m=expandedBook.metrics.find(x=>x.id===row.metric_id);
  assert.equal(m.actual,row.value);
  assert.equal(m.status,row.measurement_status.toLowerCase());
  assert.equal(m.exactActual===null?null:Number(m.exactActual),row.value);
}
const expandedMarkdown=expandedActions.serializeBookMarkdown(expandedBook);
assert.match(expandedMarkdown,/24 измерено; 5 недоступно/);
assert.ok(expandedMarkdown.includes(expandedBook.blob_sha1));
assert.ok(expandedMarkdown.includes("54.084061972695196"));
for(const book of measured.filter(b=>b.key!=="beketova"))
  assert.equal(expandedActions.serializeBookMarkdown(expandedActions.getSingleBook(book.key)),actions.serializeBookMarkdown(book));
assert.throws(()=>expandedActions.serializeBookMarkdown({...expandedBook,blob_sha1:"wrong"}));
assert.throws(()=>expandedActions.serializeBookMarkdown({...expandedBook,metrics:expandedBook.metrics.map((m,i)=>i?m:{...m,exactActual:"99999"})}));
assert.equal(expandedActions.getSingleBook("petersburg"),undefined);
expandedActions.restore();
assert.equal(expandedActions.serializeBookMarkdown(expandedActions.getSingleBook("beketova")),translated);

(async()=>{
  actions.exportSelectedMarkdown();
  assert.equal(verified,1);
  assert.equal(clicked,1);
  assert.equal(filename,"scriptorium-anna-derived.md");
  assert.equal(await downloadBlob.text(),actions.serializeBookMarkdown(anna));
  const pending=new Function("data","getBook","getSingleBook","currentBook","singleMarkdownButton",
    "isNumeric","label","unit","pretty","verify","URL","document","setTimeout",
    deltas+shared+feature+"\nreturn {exportSelectedMarkdown};"
  )(catalog,getBook,getBook,"petersburg",button,isNumeric,label,unit,pretty,doc=>assert.equal(doc,catalog),
    browserUrl,browserDocument,()=>{});
  pending.exportSelectedMarkdown();
  assert.equal(button.disabled,true);
  assert.equal(clicked,1);
  console.log("Root Pages book Markdown: 11 books / 298 fields, source identity, safe download, six negatives PASS");
})().catch(e=>{console.error(e);process.exitCode=1});
