/* Check actual shipped pair rendering and honest missingness using pinned source-free data. */
"use strict";
const assert=require("node:assert/strict");
const fs=require("node:fs"),path=require("node:path");
const root=path.resolve(__dirname,"..");
const source=fs.readFileSync(path.join(root,"assets/pages-reader.js"),"utf8");
const data=JSON.parse(fs.readFileSync(path.join(root,"assets/evidence-snapshot.json"),"utf8"));
const begin=source.indexOf("  const pairedIds = [");
const end=source.indexOf("  // Source-free, edition-bound",begin);
assert(begin>=0&&end>begin,"Shipped pair helpers missing");
const lookup=(book,id)=>book.metrics.find(m=>m.id===id);
const isNumeric=n=>typeof n==="number"&&Number.isFinite(n);
const {pairedIds,sharedPairRows,pairCoverageRows}=new Function("lookup","isNumeric",
  source.slice(begin,end)+"\nreturn {pairedIds,sharedPairRows,pairCoverageRows};"
)(lookup,isNumeric);
const getBook=key=>data.books.find(b=>b.key===key&&b.text_status==="measured");
const anna=getBook("anna"),beketova=getBook("beketova"),karamazov=getBook("karamazov");
assert.equal(pairedIds.length,9);
const complete=pairCoverageRows(anna,karamazov);
assert.equal(complete.length,9);
assert.ok(complete.every(m=>isNumeric(m.left)&&isNumeric(m.right)));
assert.equal(sharedPairRows(anna,karamazov).length,9);
const partial=pairCoverageRows(anna,beketova);
assert.equal(partial.length,9);
assert.equal(sharedPairRows(anna,beketova).length,7);
const missing=partial.filter(m=>m.right===null);
assert.deepEqual(missing.map(m=>m.id),[
  "fantlab.dialogue.mean_dialogue_sentence_length_chars",
  "fantlab.dialogue.mean_narration_sentence_length_chars"
]);
assert.ok(missing.every(m=>isNumeric(m.left)));
assert.ok(sharedPairRows(anna,beketova).every(m=>isNumeric(m.left)&&isNumeric(m.right)));
const malformed={...beketova,metrics:beketova.metrics.map(m=>
  m.id==="fantlab.dialogue.share_percent"?{...m,actual:"0"}:m)};
assert.equal(pairCoverageRows(anna,malformed).find(m=>
  m.id==="fantlab.dialogue.share_percent").right,null);
const zero={...beketova,metrics:[...beketova.metrics,
  {id:"fantlab.dialogue.mean_dialogue_sentence_length_chars",actual:0,status:"measured"}]};
assert.equal(pairCoverageRows(anna,zero).find(m=>
  m.id==="fantlab.dialogue.mean_dialogue_sentence_length_chars").right,0,
  "A measured zero must remain distinct from unavailable");
class Node {
  constructor(tag){this.tag=tag;this.children=[];this.textContent="";this.style={};}
  appendChild(child){this.children.push(child);return child;}
  replaceChildren(...children){this.children=children;}
  setAttribute(key,value){this[key]=value;}
}
const document={
  createElement:tag=>new Node(tag),
  createDocumentFragment:()=>new Node("#fragment")
};
const slots=Object.fromEntries(["pair-rows","paired-graphic","pair-status","pair-caption","pair-only-shared"]
  .map(id=>[id,new Node(id)]));
const el=id=>{assert.ok(Object.hasOwn(slots,id));return slots[id];};
const insertText=(parent,tag,value,cls)=>{
  const n=new Node(tag);n.textContent=value;
  if(cls)n.className=cls;parent.appendChild(n);return n;
};
const unit=id=>id.endsWith("_percent")||id==="fantlab.dialogue.share_percent"?"%":
  id.includes("length_chars")?"символов / предложение":"на 1000 слов";
const label=id=>id;
// Exercise the actual shipped helper when the isolated pair renderer is evaluated.
const metricLinkStart=source.indexOf("  function appendMetricDefinition(parent,id,shown=label(id)) {");
const metricLinkEnd=source.indexOf("  // Source-unmatched",metricLinkStart);
assert.ok(metricLinkStart>=0&&metricLinkEnd>metricLinkStart);
const appendMetricDefinition=new Function("document","label",
  source.slice(metricLinkStart,metricLinkEnd)+"\nreturn appendMetricDefinition;"
)(document,label);
const pretty=(n,places=2)=>n.toFixed(places);
const exact=String;
const deltaStart=source.indexOf("  function pairTableDeltaText(difference) {");
const deltaEnd=source.indexOf("  function updatePair() {",deltaStart);
assert(deltaStart>=0&&deltaEnd>deltaStart,"Shipped signed-delta function missing");
const {pairTableDeltaText,pairDeltaDescription}=new Function("pretty","unit",
  source.slice(deltaStart,deltaEnd)+"\nreturn {pairTableDeltaText,pairDeltaDescription};"
)(pretty,unit);
assert.match(pairDeltaDescription({id:"fantlab.dialogue.share_percent",left:3,right:3}),/0\.000 п\.п\./);
assert.match(pairDeltaDescription({id:"fantlab.dialogue.share_percent",left:3,right:3.00000001}),
  /положительная \(менее 0,001\) п\.п\./);
assert.match(pairDeltaDescription({id:"fantlab.dialogue.share_percent",left:3.00000001,right:3}),
  /отрицательная \(менее 0,001\) п\.п\./);
for (const [value, expected] of [
  [0,"0"],[-0,"0"],[0.00000001,"+<0,001"],[-0.00000001,"−<0,001"],
  [0.0009999,"+<0,001"],[-0.0009999,"−<0,001"],[0.001,"+0.001"]
]) assert.equal(pairTableDeltaText(value),expected,"No false zero in the reader table");
assert.throws(()=>pairTableDeltaText(NaN),/Неизвестная разница/);
const leftSelect={value:"anna"},rightSelect={value:"beketova"};
const pairMetric={value:"fantlab.dialogue.mean_dialogue_sentence_length_chars"};
const pairExportButton={disabled:true},pairCsvButton={disabled:true},pairMarkdownButton={disabled:true};
const viewStart=source.indexOf("  function updatePair() {");
const viewEnd=source.indexOf("  // Paired links carry only",viewStart);
assert(viewStart>=0&&viewEnd>viewStart,"Shipped comparison renderer missing");
const updatePair=new Function(
  "getBook","updatePairEditionContext","sharedPairRows","pairCoverageRows",
  "document","el","insertText","unit","label","pretty","exact","pairedIds",
  "pairMetric","pairOnlyShared","pairExportButton","pairCsvButton","pairMarkdownButton","leftSelect","rightSelect",
  "pairDeltaDescription","pairTableDeltaText","appendMetricDefinition","renderCompletePair",
  "const getSingleBook=getBook; const expandedCatalogDocument=null;\n"+source.slice(viewStart,viewEnd)+"\nreturn updatePair;"
)(getBook,()=>{},sharedPairRows,pairCoverageRows,document,el,insertText,
  unit,label,pretty,exact,pairedIds,pairMetric,slots["pair-only-shared"],pairExportButton,pairCsvButton,pairMarkdownButton,leftSelect,rightSelect,pairDeltaDescription,pairTableDeltaText,appendMetricDefinition,()=>{});
updatePair();
const rendered=slots["pair-rows"].children[0].children;
assert.equal(rendered.length,9);
assert.ok(rendered.every(row=>row.children[0].children[0]?.href===
  "./metrics.html#metric-"+encodeURIComponent(row.children[0].children[0].textContent)),
  "Every paired metric label must link to its matching definition");
assert.equal(rendered.filter(row=>row.children[2].textContent==="нет данных").length,2);
assert.equal(rendered.filter(row=>row.children[3].textContent==="— (нет совместного измерения)").length,2);
assert.match(slots["pair-status"].textContent,/7 из 9/);
assert.match(slots["pair-status"].textContent,/отсутствуют значения: слева 0, справа 2/);
assert.match(slots["paired-graphic"].children[0].children[0].textContent,/недоступна/);
assert.equal(slots["paired-graphic"].children[0].children.some(x=>x.className==="pair-delta"),false,
  "Unavailable metric must not create an invented delta");
assert.equal(pairExportButton.disabled,false);
assert.equal(pairCsvButton.disabled,false);
assert.equal(pairMarkdownButton.disabled,false);
// Actual checkbox filters only unavailable table rows; exports keep their measured data.
slots["pair-only-shared"].checked=true;
updatePair();
assert.equal(slots["pair-rows"].children[0].children.length,7);
assert.ok(slots["pair-rows"].children[0].children.every(row=>
  row.children[2].textContent!=="нет данных"));
assert.match(slots["pair-status"].textContent,/неполные строки скрыты только в таблице/);
assert.equal(pairExportButton.disabled,false);
assert.equal(pairCsvButton.disabled,false);
assert.equal(pairMarkdownButton.disabled,false);
// A real measured zero is still a shared observation and must remain visible.
const trueZero=lookup(beketova,"fantlab.dialogue.share_percent");
const savedZero=trueZero.actual;
try {
  trueZero.actual=0;
  updatePair();
  const zeroRow=slots["pair-rows"].children[0].children.find(row=>
    row.children[0].children[0].textContent==="fantlab.dialogue.share_percent");
  assert.equal(zeroRow.children[2].textContent,"0");
  assert.equal(zeroRow.children[3].textContent,"-34.975");
  assert.match(slots["pair-status"].textContent,/отсутствуют значения: слева 0, справа 2/,
    "Measured zero is not a missing observation");
} finally { trueZero.actual=savedZero; }
slots["pair-only-shared"].checked=false;
updatePair();
assert.equal(slots["pair-rows"].children[0].children.length,9);
assert.equal(slots["pair-rows"].children[0].children.filter(row=>
  row.children[2].textContent==="нет данных").length,2);
pairMetric.value="fantlab.general.mean_word_length_chars";
updatePair();
assert.equal(slots["paired-graphic"].children[0].children.filter(x=>x.className==="pair-row").length,2);
rightSelect.value="karamazov";
pairMetric.value="fantlab.dialogue.mean_dialogue_sentence_length_chars";
updatePair();
assert.equal(slots["pair-rows"].children[0].children.length,9);
assert.equal(slots["paired-graphic"].children[0].children.filter(x=>x.className==="pair-row").length,2);
assert.match(slots["pair-status"].textContent,/9 из 9/);
assert.match(slots["pair-status"].textContent,/отсутствуют значения: слева 0, справа 0/);
pairMetric.value="fantlab.dialogue.share_percent";
updatePair();
const delta=()=>slots["paired-graphic"].children[0].children.find(x=>x.className==="pair-delta")?.textContent;
assert.match(delta(),/^Δ \(правая − левая\): \+/);
assert.match(delta(),/п\.п\./);
assert.match(delta(),/не эффект автора или переводчика/);
leftSelect.value="karamazov";
rightSelect.value="anna";
updatePair();
assert.match(delta(),/^Δ \(правая − левая\): −/);
assert.match(delta(),/п\.п\./);
// Exercise the actual table renderer with source-free synthetic precision cases.
const id="fantlab.dialogue.share_percent";
const leftValue=lookup(anna,id).actual;
const rightMetric=lookup(karamazov,id);
const savedRightValue=rightMetric.actual;
const tableDelta=()=>slots["pair-rows"].children[0].children
  .find(row=>row.children[0].children[0].textContent===id).children[3].textContent;
try {
  rightMetric.actual=leftValue+0.0001;
  leftSelect.value="anna";rightSelect.value="karamazov";updatePair();
  assert.equal(tableDelta(),"+<0,001");
  leftSelect.value="karamazov";rightSelect.value="anna";updatePair();
  assert.equal(tableDelta(),"−<0,001","Reversed pair must flip the tiny sign");
  rightMetric.actual=leftValue;
  leftSelect.value="anna";rightSelect.value="karamazov";updatePair();
  assert.equal(tableDelta(),"0","Measured equality is not missing");
} finally {
  rightMetric.actual=savedRightValue;
}
// Missing counts are per side, not the number of distinct absent metric IDs.
// The same field missing from both editions must contribute once to each count.
const missingId="fantlab.dialogue.share_percent";
const leftMissingRow=lookup(anna,missingId),rightMissingRow=lookup(karamazov,missingId);
const oldLeft=leftMissingRow.actual,oldRight=rightMissingRow.actual;
try {
  leftMissingRow.actual=null;
  rightMissingRow.actual=null;
  leftSelect.value="anna";rightSelect.value="karamazov";
  updatePair();
  assert.match(slots["pair-status"].textContent,/8 из 9/);
  assert.match(slots["pair-status"].textContent,/отсутствуют значения: слева 1, справа 1/);
  assert.equal(slots["pair-rows"].children[0].children.find(row=>
    row.children[0].children[0].textContent===missingId).children[3].textContent,
    "— (нет совместного измерения)");
} finally {
  leftMissingRow.actual=oldLeft;
  rightMissingRow.actual=oldRight;
}
// Exercise the actual overview renderer with every ordered measured pair.
const overviewIds=[
  "fantlab.general.mean_word_length_chars",
  "fantlab.general.mean_sentence_length_chars",
  "fantlab.dialogue.share_percent"
];
const books=data.books.filter(b=>b.text_status==="measured");
function assertChartDefinition(parent,headingTag,metricId) {
  const heading=parent.children.find(n=>n.tag===headingTag);
  assert.ok(heading,"Chart heading must exist for "+metricId);
  const links=heading.children.filter(n=>n.tag==="a");
  assert.equal(links.length,1,"Exactly one methodology link per chart");
  assert.equal(links[0].href,"./metrics.html#metric-"+encodeURIComponent(metricId));
  assert.equal(links[0].textContent,"Как считается ↗");
  assert.equal(links[0]["aria-label"],"Методика показателя: "+label(metricId));
}
let overviewChecks=0, orderedFlows=0, definitionChecks=0;
for (const left of books) for (const right of books) {
  if (left.key===right.key) continue;
  leftSelect.value=left.key;rightSelect.value=right.key;
  for (const selected of [overviewIds[2],"fantlab.punctuation.comma.per_1000_words"]) {
    pairMetric.value=selected;
    updatePair();
    orderedFlows++;
    const graph=slots["paired-graphic"].children[0];
    if ([lookup(left,selected)?.actual,lookup(right,selected)?.actual].every(isNumeric)) {
      assertChartDefinition(graph,"h3",selected);
      definitionChecks++;
    }
    const overview=graph.children.find(n=>n.className==="pair-overview");
    assert.ok(overview,"Overview rendered for a valid pair");
    const cards=overview.children.filter(n=>n.className==="pair-overview-metric");
    assert.deepEqual(cards.map(n=>n["data-pair-overview-metric"]),overviewIds.filter(id=>id!==selected));
    for (const card of cards) {
      const id=card["data-pair-overview-metric"];
      assertChartDefinition(card,"h4",id);
      definitionChecks++;
      const values=[lookup(left,id)?.actual,lookup(right,id)?.actual];
      const bars=card.children.filter(n=>n.className==="pair-row");
      if (!values.every(isNumeric)) {
        assert.equal(bars.length,0);
        assert.equal(card.children.some(n=>n.className==="pair-delta"),false);
      } else {
        assert.equal(bars.length,2);
        const max=Math.max(...values);
        bars.forEach((bar,i)=>{
          const book=[left,right][i];
          assert.equal(bar.children[0].textContent,book.display_title+
            (book.translator?" · перевод: "+book.translator.name:""));
          assert.equal(bar.children[1].children[0].style.width,
            (max>0?100*values[i]/max:0).toFixed(2)+"%");
          assert.equal(bar.children[2].textContent,pretty(values[i],2)+(unit(id)==="%"?"%":""));
          overviewChecks++;
        });
      }
    }
  }
}
assert.equal(orderedFlows,220);
// Missingness and zero are different, including when both are zero.
leftSelect.value="anna";rightSelect.value="karamazov";
pairMetric.value="fantlab.punctuation.comma.per_1000_words";
const overviewMetric=overviewIds[0], oa=lookup(anna,overviewMetric), ob=lookup(karamazov,overviewMetric);
const originalA=oa.actual,originalB=ob.actual;
try {
  oa.actual=0;ob.actual=0;updatePair();
  const card=()=>slots["paired-graphic"].children[0].children.find(n=>n.className==="pair-overview")
    .children.find(n=>n["data-pair-overview-metric"]===overviewMetric);
  assert.deepEqual(card().children.filter(n=>n.className==="pair-row").map(n=>n.children[1].children[0].style.width),["0.00%","0.00%"]);
  oa.actual=null;updatePair();
  assertChartDefinition(card(),"h4",overviewMetric);
  definitionChecks++;
  assert.equal(card().children.filter(n=>n.className==="pair-row").length,0);
  assert.equal(card().children.some(n=>n.className==="pair-delta"),false);
} finally {oa.actual=originalA;ob.actual=originalB;}
rightSelect.value=leftSelect.value;updatePair();
assert.equal(slots["paired-graphic"].children.length,0,"Same-edition rejection clears overview");
console.log("Reader pair overview: "+orderedFlows+" ordered flows; "+overviewChecks+" chart rows; "+definitionChecks+" exact chart definition links; zero/missing/same-edition PASS");
console.log("Reader pair coverage: complete/partial, per-side missingness, zero, DOM and chart PASS");

 // Complete table uses actual retained numeric lexemes and exact decimal subtraction.
const fullStart=source.indexOf("  // Full-table contract"),fullEnd=source.indexOf("  // Rounded presentation",fullStart);
assert.ok(fullStart>=0&&fullEnd>fullStart);
const raw=fs.readFileSync(path.join(root,"assets/evidence-snapshot.json"),"utf8");
const csvStart=source.indexOf("  function csvText(value) {"),csvEnd=source.indexOf("  function serializePairCsv(report)",csvStart);
const csvText=new Function(source.slice(csvStart,csvEnd)+"\nreturn csvText;")();
const markdownCellStart=source.indexOf("  function markdownCell(value) {");
const markdownCellEnd=source.indexOf("  function serializePairMarkdown(report, coverage)",markdownCellStart);
const markdownCell=new Function(source.slice(markdownCellStart,markdownCellEnd)+"\nreturn markdownCell;")();
const {parseCompleteSnapshot,completePairRows,completeDelta,completePairAvailability,renderCompletePair,buildCompletePairExport,serializeCompletePairCsv,serializeCompletePairMarkdown}=
  new Function("document","el","insertText","appendMetricDefinition","pairOnlyShared","raw","data","csvText","markdownCell",
    source.slice(fullStart,fullEnd)+"\nconst completeSnapshot=parseCompleteSnapshot(raw,data);\nreturn {parseCompleteSnapshot,completePairRows,completeDelta,completePairAvailability,renderCompletePair,buildCompletePairExport,serializeCompletePairCsv,serializeCompletePairMarkdown};"
  )(document,el,insertText,appendMetricDefinition,slots["pair-only-shared"],raw,data,csvText,markdownCell);
const snapshot=parseCompleteSnapshot(raw,data);
const declaredIds=new Set(books.flatMap(b=>b.metrics.map(m=>m.id)));
let completeCount=0;
for (const left of books) for (const right of books) {
  if(left.key===right.key)continue;
  const rows=completePairRows(snapshot,left.key,right.key);
  assert.equal(rows.length,29);
  assert.deepEqual(new Set(rows.map(m=>m.id)),declaredIds);
  const reverse=completePairRows(snapshot,right.key,left.key);
  const expected={both:0,leftOnly:0,rightOnly:0,neither:0,deltas:0};
  for(const id of declaredIds){
    const l=lookup(left,id)?.actual!=null,r=lookup(right,id)?.actual!=null;
    expected[l?(r?"both":"leftOnly"):(r?"rightOnly":"neither")]++;
    if(l&&r&&rows.find(m=>m.id===id).deltaUnit)expected.deltas++;
  }
  assert.deepEqual(completePairAvailability(rows),expected);
  assert.deepEqual(completePairAvailability(reverse),{
    ...expected,leftOnly:expected.rightOnly,rightOnly:expected.leftOnly
  });
  assert.equal(expected.both+expected.leftOnly+expected.rightOnly+expected.neither,29);
  rows.forEach((m,i)=>{
    for (const [side,book] of [["left",left],["right",right]]) {
      const row=lookup(book,m.id);
      assert.equal(m[side].status,row?.status.toUpperCase()||"ABSENT");
      assert.equal(m[side].value===null,row?.actual==null);
      if(m[side].value!==null)assert.equal(Number(m[side].value),row.actual);
    }
    assert.equal(m.left.value,reverse[i].right.value);
    if(m.delta!==null)assert.equal(Number(m.delta),-Number(reverse[i].delta)||0);
    if(!m.deltaUnit||m.left.value===null||m.right.value===null)assert.equal(m.delta,null);
    completeCount++;
  });
}
assert.equal(completeCount,3190);
assert.deepEqual(completePairAvailability([
  {left:{value:"0"},right:{value:"0"},delta:"0"},
  {left:{value:"0"},right:{value:null},delta:null},
  {left:{value:null},right:{value:"0"},delta:null},
  {left:{value:null},right:{value:null},delta:null},
  {left:{value:"5"},right:{value:"7"},delta:null},
]),{both:2,leftOnly:1,rightOnly:1,neither:1,deltas:1});
assert.equal(completeDelta("1.000000000000000001","1.000000000000000002"),"0.000000000000000001");
assert.equal(completeDelta("1e-3","0.0020"),"0.0010");
assert.equal(completeDelta("0.00","0"),"0.00");
assert.throws(()=>completeDelta("NaN","0"));
assert.throws(()=>completeDelta("1e9999","0"));
assert.throws(()=>completePairRows(snapshot,"anna","anna"));
assert.throws(()=>completePairRows(snapshot,"anna","petersburg"));
for(const id of ["complete-pair","complete-pair-rows","complete-pair-caption","complete-pair-status","complete-pair-json","complete-pair-csv","complete-pair-md","complete-pair-search"])slots[id]=new Node(id);
slots["complete-pair-search"].value="";
slots["pair-only-shared"].checked=false;
renderCompletePair(anna,beketova);
assert.equal(slots["complete-pair-rows"].children[0].children.length,29);
assert.ok(slots["complete-pair-rows"].children[0].children.some(row=>row.children[2].textContent==="ABSENT"));
slots["pair-only-shared"].checked=true;
renderCompletePair(anna,beketova);
assert.equal(slots["complete-pair-rows"].children[0].children.length,
  completePairRows(snapshot,"anna","beketova").filter(m=>m.left.value!==null&&m.right.value!==null).length);
const searchInput=slots["complete-pair-search"];
const beforeSearch=serializeCompletePairCsv(buildCompletePairExport(snapshot,anna,beketova));
for(const query of ["запятые 1000","1000 ЗАПЯТЫЕ","fantlab.punctuation.comma.per_1000_words"]) {
  searchInput.value=query; renderCompletePair(anna,beketova);
  assert.deepEqual(slots["complete-pair-rows"].children[0].children.map(row=>row["data-complete-metric"]),["fantlab.punctuation.comma.per_1000_words"]);
  assert.match(slots["complete-pair-status"].textContent,/Показано 1 из 29/);
}
searchInput.value="несуществующая метрика"; renderCompletePair(anna,beketova);
assert.match(slots["complete-pair-rows"].children[0].children[0].children[0].textContent,/Ничего не найдено/);
assert.match(slots["complete-pair-status"].textContent,/Показано 0 из 29/);
assert.equal(serializeCompletePairCsv(buildCompletePairExport(snapshot,anna,beketova)),beforeSearch);
searchInput.value="   "; renderCompletePair(anna,beketova);
assert.equal(slots["complete-pair-rows"].children[0].children.length,10);
searchInput.value="";
renderCompletePair(null,null);
assert.equal(slots["complete-pair"].hidden,true);
assert.equal(slots["complete-pair-rows"].children.length,0);
console.log("Full exact comparison: 3190 rows, all ordered pairs, filter and missing states PASS");

let exported=0;
for(const a of books)for(const b of books){
  if(a.key===b.key)continue;
  const report=buildCompletePairExport(snapshot,a,b);
  assert.equal(report.schema,"scriptorium-ru-complete-pair-v1");
  assert.equal(report.selection_scope,"all_definitions");
  assert.equal(report.text_included,false);
  assert.equal(report.left.source_sha256,a.source_sha256);
  assert.equal(report.right.evidence_blob_sha1,b.blob_sha1);
  assert.deepEqual(report.right.translator,b.translator);
  assert.equal(report.metrics.length,29);
  const expected=completePairRows(snapshot,a.key,b.key);
  report.metrics.forEach((m,i)=>{
    const row=expected[i];
    assert.deepEqual([m.id,m.left_status,m.left_actual,m.right_status,m.right_actual,m.delta_right_minus_left],
      [row.id,row.left.status,row.left.value,row.right.status,row.right.value,row.delta]);
    assert.equal(m.delta_unit,row.deltaUnit?(row.unit==="percent"?"percentage_points":row.unit):null);
  });
  const csv=serializeCompletePairCsv(report),lines=csv.trimEnd().split("\r\n");
  assert.equal(lines.length,30);
  assert.ok(lines[0].startsWith("\uFEFFschema,"));
  report.metrics.forEach((m,i)=>assert.ok(lines[i+1].endsWith(","+
    [m.left_actual,m.right_actual,m.delta_right_minus_left].map(v=>v??"").join(","))));
  assert.equal(JSON.stringify(report),JSON.stringify(buildCompletePairExport(snapshot,a,b)));
  exported++;
}
assert.equal(exported,110);
assert.equal(buildCompletePairExport(snapshot,anna,anna),null);
assert.equal(buildCompletePairExport(snapshot,anna,{...beketova,profiles:{...beketova.profiles,metrics:"wrong"}}),null);
assert.equal(buildCompletePairExport(snapshot,anna,null),null);
const fullReport=buildCompletePairExport(snapshot,anna,beketova);
assert.ok(fullReport.metrics.some(m=>m.right_status==="ABSENT"&&m.right_actual===null));
assert.ok(fullReport.metrics.some(m=>m.left_status==="NOT_RUN"&&m.left_actual===null));
assert.ok(fullReport.metrics.some(m=>m.left_status==="UNAVAILABLE"&&m.left_actual===null));
assert.ok(fullReport.metrics.some(m=>m.left_actual==="4.9825511029930425"));
assert.throws(()=>serializeCompletePairCsv({...fullReport,metrics:[{...fullReport.metrics[0],left_actual:"=1+1"}]}));
assert.equal(slots["complete-pair-json"].disabled,true);
assert.equal(slots["complete-pair-csv"].disabled,true);
renderCompletePair(anna,beketova);
assert.equal(slots["complete-pair-json"].disabled,false);
assert.equal(slots["complete-pair-csv"].disabled,false);
console.log("Full exact JSON/CSV: 110 ordered pairs, 3190 rows, metadata, refusal and controls PASS");


// Portable Markdown must project the same exact, source-bound 29 rows for every ordered pair.
let markdownPairs=0,markdownRows=0;
for(const a of books)for(const b of books){
  if(a.key===b.key)continue;
  const report=buildCompletePairExport(snapshot,a,b);
  const md=serializeCompletePairMarkdown(report);
  const rows=md.split("| Метрика (ID) |")[1].trimEnd().split("\n").slice(2);
  assert.equal(rows.length,29);
  assert.ok(md.includes("**DIAGNOSTIC_ONLY**")&&md.includes("**M2: 0/5**"));
  for(const edition of [report.left,report.right]){
    assert.ok(md.includes(edition.source_sha256)&&md.includes(edition.evidence_blob_sha1));
    if(edition.translator)assert.ok(md.includes(markdownCell(edition.translator.name)));
  }
  report.metrics.forEach((m,i)=>{
    const cells=rows[i].slice(2,-2).split(" | ");
    assert.equal(cells.length,6);
    assert.equal(cells[0],markdownCell(m.label+" ("+m.id+")"));
    assert.equal(cells[1],markdownCell(m.left_actual??m.left_status));
    assert.equal(cells[2],markdownCell(m.right_actual??m.right_status));
    assert.equal(cells[3],m.delta_right_minus_left??(m.delta_unit?"— (нет совместного измерения)":"— (не предусмотрена)"));
    assert.equal(cells[5],m.kind);
    markdownRows++;
  });
  assert.equal(md,serializeCompletePairMarkdown(report));
  markdownPairs++;
}
assert.equal(markdownPairs,110);
assert.equal(markdownRows,3190);
const beforeMarkdown=serializeCompletePairMarkdown(fullReport);
searchInput.value="несуществующая метрика";slots["pair-only-shared"].checked=true;
renderCompletePair(anna,beketova);
assert.equal(serializeCompletePairMarkdown(buildCompletePairExport(snapshot,anna,beketova)),beforeMarkdown);
assert.equal(slots["complete-pair-md"].disabled,false);
renderCompletePair(null,null);
assert.equal(slots["complete-pair-md"].disabled,true);
assert.throws(()=>serializeCompletePairMarkdown({...fullReport,scientific_claim:"PARITY"}));
assert.throws(()=>serializeCompletePairMarkdown({...fullReport,metrics:fullReport.metrics.slice(1)}));
assert.throws(()=>serializeCompletePairMarkdown({...fullReport,metrics:[{...fullReport.metrics[0],left_status:"ABSENT",left_actual:"0"},...fullReport.metrics.slice(1)]}));
assert.throws(()=>serializeCompletePairMarkdown({...fullReport,metrics:[{...fullReport.metrics[0],delta_right_minus_left:"999999999"},...fullReport.metrics.slice(1)]}));
const escaped=serializeCompletePairMarkdown({...fullReport,left:{...fullReport.left,title:"<script>|[x]\ntext"}});
assert.ok(!escaped.includes("<script>")&&escaped.includes("&lt;script&gt;\\|\\[x\\] text"));
console.log("Full Markdown: 110 ordered pairs, 3190 exact rows, filter invariance, refusals and escaping PASS");


// Compare all ordered pairs in both retained scopes without mutating v1.
const pStart=source.indexOf("  const profilePairSourceBlob=");
const pEnd=source.indexOf("  function installProfilePairV2(",pStart);
assert.ok(pStart>=0&&pEnd>pStart);
const correctedPair=new Function("buildCompletePairExport",source.slice(pStart,pEnd)+"\nreturn buildProfilePairV2;")(buildCompletePairExport);
const projectionStart=source.indexOf("  function expandedCompletePairProjection(");
const projectionEnd=source.indexOf("  let expandedCompletePair=",projectionStart);
const defsStart=source.indexOf("  const completeMetricDefinitions = [");
const defsEnd=source.indexOf("  // The expanded receipt supports",defsStart);
const expand=new Function("isNumeric",source.slice(defsStart,defsEnd)+source.slice(projectionStart,projectionEnd)+"\nreturn expandedCompletePairProjection;")(isNumeric);
const correctedExpanded=expand(fs.readFileSync(path.join(root,"assets/beketova-complete-diagnostic.json"),"utf8"),snapshot,beketova);
let correctedCount=0,correctedRows=0,mixedCount=0;
for(const [observations,items,expandedFlag] of [[snapshot,books,false],
  [correctedExpanded.snapshot,books.map(b=>b.key==="beketova"?correctedExpanded.book:b),true]]) {
  for(const a of items)for(const b of items){
    if(a.key===b.key)continue;
    const historical=buildCompletePairExport(observations,a,b);
    const fresh=correctedPair(observations,a,b,expandedFlag);
    assert.equal(fresh.schema,"scriptorium-ru-complete-pair-v2");
    assert.equal(fresh.source_snapshot_git_blob_sha1,"a84986fd72ad616006b8ce179d1653e5ecf13729");
    assert.equal(fresh.expanded_beketova_receipt_sha256,expandedFlag?"c1d0a9905d34ecd27714ae2aa3d2c439714e80f8d33ce278ded3070505d2eb69":null);
    assert.equal(fresh.measurement_profiles,undefined);
    const mixed=a.key==="anna"||b.key==="anna";
    assert.equal(fresh.profile_relation,mixed?"MIXED_PROFILE":"SAME_PROFILE");
    assert.equal(fresh.left.profiles.metrics,a.key==="anna"?"scriptorium-metrics-v3":"scriptorium-metrics-v4");
    assert.equal(fresh.right.profiles.punctuation,b.key==="anna"?"scriptorium-punctuation-v1":"scriptorium-punctuation-v2");
    fresh.metrics.forEach((row,i)=>{
      assert.deepEqual(row,{...historical.metrics[i],delta_right_minus_left:mixed?null:historical.metrics[i].delta_right_minus_left});
      correctedRows++;
    });
    assert.equal(a.profiles.metrics,"scriptorium-metrics-v4");
    correctedCount++;if(mixed)mixedCount++;
  }
}
assert.equal(correctedCount,220);assert.equal(correctedRows,6380);assert.equal(mixedCount,40);
assert.equal(correctedPair(snapshot,anna,anna),null);
assert.throws(()=>correctedPair(snapshot,{...anna,source_sha256:"0".repeat(64)},beketova));
console.log("Corrected browser v2: 220 ordered pairs / 6380 rows, 40 mixed-profile pairs, exact data and historical nonmutation PASS");
