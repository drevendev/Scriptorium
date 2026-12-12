/* Exercise shipped chart code, with the real pinned eleven-book evidence JSON. */
"use strict";
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const root=path.resolve(__dirname,"..");
const source=fs.readFileSync(path.join(root,"assets/pages-reader.js"),"utf8");
const catalog=JSON.parse(fs.readFileSync(path.join(root,"assets/evidence-snapshot.json"),"utf8"));
const selectStart=source.indexOf("  function chartCatalogSelection(");
const start=source.indexOf("  function updateChart() {");
const end=source.indexOf("  const pairedIds =",start);
assert.ok(selectStart>=0&&start>selectStart&&end>start,"Shipped chart selection and renderer not found");
const chartCatalogSelection=new Function(source.slice(selectStart,start)+"return chartCatalogSelection;")();
const metrics=new Function(source.slice(source.indexOf("  const metrics ="),source.indexOf("  const names ="))+"return metrics;")();
const ids=Object.keys(metrics);
assert.equal(ids.length,11);
const measured=catalog.books.filter(b=>b.text_status==="measured");
assert.equal(measured.length,11);
const node=tag=>({tag,children:[],style:{},attrs:{},className:"",textContent:"",appendChild(n){this.children.push(n);return n;},setAttribute(k,v){this.attrs[k]=v;},replaceChildren(f){this.children=f.children;}});
const elements={"chart-series":node("div"),"chart-unit":node("p"),"chart-summary":node("p"),"chart-selection-panel":node("section"),"chart-selection-summary":node("p"),"chart-table-rows":node("tbody"),"chart-table-caption":node("caption")};
const chartSortButton=node("button");
const chartSelectedCsvButton={hidden:true,disabled:true};
const document={createElement:node,createDocumentFragment:()=>node("fragment")};
const insertText=(parent,tag,v,cls)=>{const n=node(tag);n.textContent=v;if(cls)n.className=cls;parent.appendChild(n);return n;};
const buttons=ids.map(id=>({dataset:{chart:id},attrs:{},setAttribute(k,v){this.attrs[k]=v;}}));
const browser={location:{search:""}},catalogMetric={value:"all"},catalogCards=[];
const modeCode=source.slice(source.indexOf("  let expandedCatalogDocument=null;"),source.indexOf("  let currentBook ="));
assert.match(modeCode,/activeCatalogDocument/);
const action=new Function("data","metrics","currentChart","lookup","isNumeric","document","el","insertText","pretty","chartButtons","exact","sortChart","chartSortButton","chartSelectedCsvButton","chartCatalogSelection","window","catalogMetric","catalogCards",modeCode+source.slice(start,end)+"return updateChart();");
const render=(id,data=catalog,sorted=false)=>action(data,metrics,id,(book,key)=>book.metrics.find(row=>row.id===key),n=>typeof n==="number"&&Number.isFinite(n),document,key=>elements[key],insertText,(n,p)=>new Intl.NumberFormat("ru-RU",{maximumFractionDigits:p}).format(n),buttons,n=>n===null?"UNKNOWN":String(n),sorted,chartSortButton,chartSelectedCsvButton,chartCatalogSelection,browser,catalogMetric,catalogCards);
for(const id of ids){
  render(id);
  const rows=elements["chart-series"].children;
  assert.equal(rows.length,11,id);
  const tab=elements["chart-table-rows"].children;
  assert.equal(tab.length,11,id);
  assert.ok(elements["chart-table-caption"].textContent.includes("из 11"),id);
  for(let i=0;i<11;i++){
    assert.equal(tab[i].children[0].tag,"th",id);
    assert.equal(tab[i].children[0].children[0].tag,"a",id);
    assert.equal(tab[i].children[0].children[0].textContent,measured[i].display_title,id);
    assert.equal(tab[i].children[0].children[0].href,measured[i].evidence_url,id);
    assert.equal(tab[i].children[0].children[0].attrs["aria-label"],"Свидетельство: "+measured[i].display_title,id);
    assert.equal(tab[i].children[2].textContent,metrics[id][1],id);
    const field=measured[i].metrics.find(m=>m.id===id);
    assert.equal(tab[i].children[1].textContent,field&&Number.isFinite(field.actual)?String(field.actual):"нет данных",id);
  }
  const expected=measured.filter(book=>book.metrics.some(m=>m.id===id&&Number.isFinite(m.actual))).length;
  assert.equal(expected,["mean_dialogue_sentence","mean_narration_sentence",
    "punctuation.colon","punctuation.semicolon"].some(name=>id.includes(name))?10:11,id);
  assert.ok(elements["chart-unit"].textContent.includes(expected+" из 11"),id);
  const actualValues=measured.map(b=>b.metrics.find(m=>m.id===id)?.actual)
    .filter(v=>typeof v==="number"&&Number.isFinite(v)).sort((a,b)=>a-b);
  const midpoint=Math.floor(actualValues.length/2);
  const median=actualValues.length%2 ? actualValues[midpoint] :
    actualValues[midpoint-1]/2+actualValues[midpoint]/2;
  const rendered=n=>new Intl.NumberFormat("ru-RU",{maximumFractionDigits:metrics[id][2]}).format(n)+
    (metrics[id][1]==="%"?"%":" "+metrics[id][1]);
  const summary=elements["chart-summary"].textContent;
  assert.ok(summary.includes("По "+expected+" измеренным редакциям"),id);
  assert.ok(summary.includes("минимум "+rendered(actualValues[0])),id);
  assert.ok(summary.includes("медиана "+rendered(median)),id);
  assert.ok(summary.includes("максимум "+rendered(actualValues.at(-1))),id);
  assert.ok(summary.includes("не доказательство авторства"),id);
  assert.equal(elements["chart-selection-panel"].hidden,true,id);
  assert.equal(elements["chart-selection-summary"].textContent,"",id);
  assert.equal(buttons.filter(btn=>btn.attrs["aria-pressed"]==="true").length,1,id);
  const missing=rows.filter(row=>row.className.includes("chart-missing"));
  assert.equal(missing.length,11-expected,id);
  for(const row of missing){assert.equal(row.children[2].textContent,"нет данных");assert.equal(row.children[1].children.length,0);}
}
// The catalogue-to-chart route highlights the selected source-verified subset
// without narrowing or altering the all-edition chart and exact-value table.
const highlightedMetric="fantlab.dialogue.share_percent";
const highlightedUrl="?catalog=all&author="+encodeURIComponent("Лев Толстой")+
  "&available_metric="+encodeURIComponent(highlightedMetric)+
  "&metric="+encodeURIComponent(highlightedMetric);
browser.location.search=highlightedUrl;
catalogMetric.value=highlightedMetric;
catalogCards.push(...["anna","resurrection"].map(key=>({
  dataset:{catalogKey:key,status:"measured"},hidden:false
})));
render(highlightedMetric);
assert.equal(elements["chart-series"].children.length,11);
assert.equal(elements["chart-table-rows"].children.length,11);
assert.deepEqual(elements["chart-series"].children.filter(row=>row.className.includes("chart-selected"))
  .map(row=>row.children[0].textContent),["Анна Каренина · в выборке","Воскресение · в выборке"]);
assert.equal(elements["chart-table-rows"].children.filter(row=>row.className.includes("chart-selected")).length,2);
assert.equal(elements["chart-selection-panel"].hidden,false);
assert.equal(chartSelectedCsvButton.hidden,false);
assert.equal(chartSelectedCsvButton.disabled,false);
assert.doesNotMatch(elements["chart-summary"].textContent,/В текущем отборе выделено/);
assert.match(elements["chart-selection-summary"].textContent,/В текущем отборе выделено 2 из 11/);
const selectedData=measured.filter(book=>["anna","resurrection"].includes(book.key))
  .map(book=>book.metrics.find(m=>m.id===highlightedMetric).actual).sort((a,b)=>a-b);
const selectedMedian=selectedData[0]/2+selectedData[1]/2;
const selectedDisplay=n=>new Intl.NumberFormat("ru-RU",{maximumFractionDigits:metrics[highlightedMetric][2]}).format(n)+"%";
assert.match(elements["chart-selection-summary"].textContent,/Для выделенных редакций \(2 из 2 со значением\)/);
assert.ok(elements["chart-selection-summary"].textContent.includes("минимум "+selectedDisplay(selectedData[0])));
assert.ok(elements["chart-selection-summary"].textContent.includes("медиана "+selectedDisplay(selectedMedian)));
assert.ok(elements["chart-selection-summary"].textContent.includes("максимум "+selectedDisplay(selectedData[1])));
assert.ok(chartCatalogSelection(highlightedMetric,highlightedUrl,highlightedMetric,catalogCards).has("anna"));
assert.equal(chartCatalogSelection(highlightedMetric,highlightedUrl+"&metric="+
  encodeURIComponent(highlightedMetric),highlightedMetric,catalogCards),null,
  "duplicate metric URL cannot activate misleading highlighting");
// True zero is observed; missing partner is excluded from the subset median.
const oneSelected=structuredClone(catalog);
oneSelected.books.find(book=>book.key==="anna").metrics.find(m=>m.id===highlightedMetric).actual=0;
oneSelected.books.find(book=>book.key==="resurrection").metrics.find(m=>m.id===highlightedMetric).actual=null;
render(highlightedMetric,oneSelected);
assert.match(elements["chart-selection-summary"].textContent,/Для выделенных редакций \(1 из 2 со значением\): минимум 0%/);
assert.match(elements["chart-selection-summary"].textContent,/медиана 0%, максимум 0%/);
assert.equal(elements["chart-series"].children.length,11);
const noneSelected=structuredClone(oneSelected);
noneSelected.books.find(book=>book.key==="anna").metrics.find(m=>m.id===highlightedMetric).actual=null;
render(highlightedMetric,noneSelected);
assert.match(elements["chart-selection-summary"].textContent,/Для выделенных редакций нет измеренных значений/);
assert.equal(elements["chart-table-rows"].children.length,11);
render(highlightedMetric);
catalogMetric.value="all";
render(highlightedMetric);
assert.equal(elements["chart-series"].children.filter(row=>row.className.includes("chart-selected")).length,0,
  "resetting the facet clears the contextual highlight");
assert.equal(chartCatalogSelection(highlightedMetric,highlightedUrl,"all",catalogCards),null);
assert.equal(chartSelectedCsvButton.hidden,true);
assert.equal(chartSelectedCsvButton.disabled,true);
assert.equal(elements["chart-selection-panel"].hidden,true);
assert.equal(elements["chart-selection-summary"].textContent,"",
  "reset removes selected statistics, preserving the global chart");
browser.location.search="";
render("fantlab.dialogue.mean_dialogue_sentence_length_chars");
assert.equal(elements["chart-series"].children[5].children[2].textContent,"нет данных");
assert.equal(elements["chart-table-rows"].children[5].children[1].textContent,"нет данных");
render("fantlab.dialogue.share_percent");
assert.equal(elements["chart-series"].children[5].children[2].textContent,"32,47%");
// The two extra punctuation rates are source-backed for 10 editions; Beketova is
// explicitly unavailable rather than silently zero or invented.
for (const id of ["fantlab.punctuation.colon.per_1000_words",
                  "fantlab.punctuation.semicolon.per_1000_words"]) {
  render(id);
  assert.equal(elements["chart-table-rows"].children.length,11);
  assert.match(elements["chart-unit"].textContent,/10 из 11/);
  assert.equal(elements["chart-table-rows"].children[5].children[1].textContent,"нет данных");
  assert.equal(elements["chart-series"].children[5].children[2].textContent,"нет данных");
  assert.ok(elements["chart-table-rows"].children[0].children[1].textContent.includes("."));
}
// Questions are a measured, language-dependent descriptive rate, not an author classifier.
const questionId="fantlab.punctuation.question.per_1000_words";
render(questionId);
assert.equal(elements["chart-series"].children[0].children[2].textContent,"8,47");
assert.equal(elements["chart-table-rows"].children[0].children[1].textContent,"8.471996376569473");
render(questionId,catalog,true);
assert.equal(elements["chart-series"].children[0].children[0].textContent,"Обломов");
const questionMissing=structuredClone(catalog);
questionMissing.books[0].metrics.find(m=>m.id===questionId).actual=null;
render(questionId,questionMissing,true);
assert.equal(elements["chart-series"].children.at(-1).children[0].textContent,"Анна Каренина");
assert.equal(elements["chart-series"].children.at(-1).children[2].textContent,"нет данных");
render("fantlab.dialogue.share_percent");
assert.throws(()=>render("fantlab.unregistered"),/Показатель диаграммы не разрешён/);
const changed=structuredClone(catalog);
changed.books.find(b=>b.key==="anna").metrics.find(m=>m.id==="fantlab.dialogue.share_percent").actual=0;
render("fantlab.dialogue.share_percent",changed);
assert.equal(elements["chart-series"].children[0].children[2].textContent,"0%");
assert.equal(elements["chart-table-rows"].children[0].children[1].textContent,"0");
assert.equal(elements["chart-series"].children[0].children[1].children[0].style.width,"0.00%");
assert.ok(!elements["chart-series"].children[0].className.includes("chart-missing"));
assert.ok(elements["chart-summary"].textContent.includes("минимум 0%"));
const allMissing=structuredClone(catalog);
for(const b of allMissing.books.filter(b=>b.text_status==="measured")){
  b.metrics.find(m=>m.id==="fantlab.dialogue.share_percent").actual=null;
}
render("fantlab.dialogue.share_percent",allMissing);
assert.match(elements["chart-summary"].textContent,/нет измеренных значений/);
assert.match(elements["chart-summary"].textContent,/«Нет данных» не равно нулю/);
render("fantlab.dialogue.share_percent",catalog,false);
// Regression: the rendered graph and accessible table must share stable order.
render("fantlab.dialogue.share_percent",catalog,true);
const ranked=measured.map((b,i)=>({title:b.display_title,value:b.metrics.find(m=>m.id==="fantlab.dialogue.share_percent").actual,i})).sort((a,b)=>b.value-a.value||a.i-b.i);
assert.deepEqual(elements["chart-series"].children.map(r=>r.children[0].textContent),ranked.map(r=>r.title));
assert.deepEqual(elements["chart-table-rows"].children.map(r=>r.children[0].children[0].textContent),ranked.map(r=>r.title));
assert.equal(chartSortButton.attrs["aria-pressed"],"true");
render("fantlab.dialogue.mean_dialogue_sentence_length_chars",catalog,true);
assert.equal(elements["chart-series"].children.at(-1).children[0].textContent,"Дети капитана Гранта");
assert.equal(elements["chart-series"].children.at(-1).children[2].textContent,"нет данных");
const zeroSorted=structuredClone(catalog);
zeroSorted.books.find(b=>b.key==="anna").metrics.find(m=>m.id==="fantlab.dialogue.share_percent").actual=0;
render("fantlab.dialogue.share_percent",zeroSorted,true);
assert.equal(elements["chart-series"].children.at(-1).children[0].textContent,"Анна Каренина");
assert.equal(elements["chart-series"].children.at(-1).children[2].textContent,"0%");
render("fantlab.dialogue.share_percent",catalog,false);
assert.deepEqual(elements["chart-series"].children.map(r=>r.children[0].textContent),measured.map(b=>b.display_title));
assert.equal(chartSortButton.attrs["aria-pressed"],"false");
console.log("Chart ranking: descending, missing-last, true-zero and reset PASS");
// Execute the shipped print lifecycle, not a separately rewritten algorithm.
const printStart=source.indexOf("  // Print the selected metric's exact, source-backed table");
const printEnd=source.indexOf("  async function initialize()",printStart);
assert.ok(printStart>=0&&printEnd>printStart,"Print lifecycle missing from shipped JS");
const printCode=source.slice(printStart,printEnd);
function printHarness(open,includeTable=true){
  const table=includeTable?{open}:null;
  const events={};
  new Function("document","window",printCode)(
    {querySelector:selector=>{assert.equal(selector,".chart-table");return table;}},
    {addEventListener:(type,callback)=>{events[type]=callback;}}
  );
  assert.equal(typeof events.beforeprint,"function");
  assert.equal(typeof events.afterprint,"function");
  return {table,events};
}
for(const initiallyOpen of [false,true]){
  const {table,events}=printHarness(initiallyOpen);
  events.afterprint(); // No prior preview must be harmless.
  assert.equal(table.open,initiallyOpen);
  events.beforeprint();
  assert.equal(table.open,true,"Exact data must be printable");
  events.beforeprint(); // Some browsers dispatch beforeprint more than once.
  events.afterprint();
  assert.equal(table.open,initiallyOpen,"Disclosure state must be restored");
  events.afterprint();
  assert.equal(table.open,initiallyOpen);
}
const absent=printHarness(false,false);
absent.events.beforeprint();
absent.events.afterprint(); // Missing table cannot break the rest of Reader.
const printCss=fs.readFileSync(path.join(root,"assets/pages-reader.css"),"utf8");
assert.match(printCss,/\.chart-table td:nth-child\(2\).*overflow-wrap:anywhere/);
assert.match(printCss,/@media print \{[\s\S]*\.chart-table summary \{ display:none; \}/);
console.log("Print preview opens the exact chart table and restores disclosure state: PASS");
console.log("Eleven-book real charts and exact-value accessible tables: measured/missing/zero PASS");

/* Exercise chart URL selection against shipped code and real Node URL handling. */
const linkStart=source.indexOf("  // Share an allow-listed chart");
const linkEnd=source.indexOf("  const pairedIds =",linkStart);
assert.ok(linkStart>0&&linkEnd>linkStart);
const chartLinkCode=source.slice(linkStart,linkEnd);
const fallbackChart="fantlab.dialogue.share_percent";
function chartLinkHarness(query){
  const anchor={href:"",textContent:""};
  const win={location:new URL("https://drevendev.github.io/Scriptorium/?book=beketova&left=anna&right=waves"+(query?"&metric="+encodeURIComponent(query):"")+"#books")};
  win.history={pushState(_a,_b,url){win.location=new URL(String(url));}};
  let renders=0;
  const ctl=new Function("window","metrics","el","updateChart",
    "let currentChart='fantlab.dialogue.share_percent',sortChart=false,chartCopyAttempt=0;\n"+modeCode+chartLinkCode+
    "return {chartFromUrl,chartOrderFromUrl,restoreChartFromUrl,selectChart,current:()=>currentChart,sorted:()=>sortChart,setSorted:v=>{sortChart=v;}};")(
      win,metrics,id=>{assert.equal(id,"share-chart");return anchor;},()=>renders++);
  return {win,anchor,ctl,renders:()=>renders};
}
for(const id of ids){
  const h=chartLinkHarness(id);
  assert.equal(h.ctl.chartFromUrl(),id);
  h.ctl.selectChart(h.ctl.chartFromUrl());
  assert.equal(h.ctl.current(),id);
  assert.equal(h.anchor.href,"?metric="+encodeURIComponent(id)+"#charts");
  assert.ok(h.anchor.textContent.includes(metrics[id][0]));
  assert.equal(h.renders(),1);
  h.ctl.selectChart(fallbackChart,true);
  assert.equal(h.win.location.searchParams.get("metric"),fallbackChart);
  assert.equal(h.win.location.searchParams.get("book"),"beketova");
  assert.equal(h.win.location.searchParams.get("left"),"anna");
  assert.equal(h.win.location.hash,"#charts");
  h.win.location=new URL("https://drevendev.github.io/Scriptorium/?metric="+encodeURIComponent(id)+"#charts");
  h.ctl.selectChart(h.ctl.chartFromUrl());
  assert.equal(h.ctl.current(),id,"Back/Forward metric restoration");
}
for(const invalid of [null,"does.not.exist","__proto__","constructor","toString"]){
  const h=chartLinkHarness(invalid);
  assert.equal(h.ctl.chartFromUrl(),fallbackChart);
  h.ctl.selectChart(h.ctl.chartFromUrl());
  assert.equal(h.anchor.href,"?metric="+fallbackChart+"#charts");
  const n=h.renders();
  h.ctl.selectChart(invalid);
  assert.equal(h.renders(),n,"invalid metric must not render");
}
/* Ranked chart order is explicit in URLs and history; invalid modes fail closed. */
for(const id of ids){
  const h=chartLinkHarness(id);
  h.ctl.setSorted(true);
  h.ctl.selectChart(id,true);
  assert.equal(h.anchor.href,"?metric="+encodeURIComponent(id)+"&chart_order=ranked#charts");
  assert.ok(h.anchor.textContent.includes("по убыванию"));
  assert.equal(h.win.location.searchParams.get("chart_order"),"ranked");
  assert.equal(h.win.location.searchParams.get("book"),"beketova");
  assert.equal(h.win.location.searchParams.get("right"),"waves");
  h.ctl.setSorted(false);
  h.ctl.selectChart(id,true);
  assert.equal(h.win.location.searchParams.has("chart_order"),false,"catalog order removes URL override");
  assert.equal(h.anchor.href,"?metric="+encodeURIComponent(id)+"#charts");
  h.win.location=new URL("https://drevendev.github.io/Scriptorium/?metric="+encodeURIComponent(id)+"&chart_order=ranked#charts");
  h.ctl.restoreChartFromUrl();
  assert.equal(h.ctl.sorted(),true,"Back/Forward ranked order restoration");
  assert.equal(h.ctl.current(),id);
  assert.equal(h.anchor.href,"?metric="+encodeURIComponent(id)+"&chart_order=ranked#charts");
  h.win.location=new URL("https://drevendev.github.io/Scriptorium/?metric="+encodeURIComponent(id)+"#charts");
  h.ctl.restoreChartFromUrl();
  assert.equal(h.ctl.sorted(),false,"Back/Forward catalogue order restoration");
}
for(const unsafe of ["no","ranked!","Ranked","__proto__","0","ranked%00"]){
  const h=chartLinkHarness(fallbackChart);
  h.win.location=new URL("https://drevendev.github.io/Scriptorium/?chart_order="+unsafe+"#charts");
  h.ctl.restoreChartFromUrl();
  assert.equal(h.ctl.sorted(),false,"unrecognised chart order must not sort: "+unsafe);
  assert.equal(h.anchor.href,"?metric="+fallbackChart+"#charts");
}
assert.match(source,/chartSortButton\.addEventListener\("click",\(\)=>\{sortChart=!sortChart;selectChart\(currentChart,true\);\}\)/);
assert.equal((source.match(/restoreChartFromUrl\(\);/g)||[]).length,2);
console.log("Nine chart ranking permalinks, reload/history, invalid order and source wiring: PASS");

const siteHtml=fs.readFileSync(path.join(root,"index.html"),"utf8");
assert.match(siteHtml,/id="charts" aria-labelledby="chart-title"/);
assert.match(siteHtml,/id="share-chart" href="\?metric=fantlab\.dialogue\.share_percent#charts"/);
assert.match(siteHtml,/id="chart-table-rows"/);
console.log("Nine source-backed chart permalinks, URL fallback and history: PASS");
