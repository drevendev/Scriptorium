/* Actual standalone lexical-pairs HTML acceptance; not a public Pages route. */
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const {execFileSync} = require("node:child_process");
const {chromium} = require("playwright");
const root = path.resolve(__dirname, "..");
const evidence = path.join(root, "build", "reader-browser-acceptance");
const fields = ["type_jaccard_percent", "token_distribution_overlap_percent",
  "jensen_shannon_divergence_bits"];
const expected = JSON.parse(execFileSync("python", ["-c",
  "import csv,json; print(json.dumps([r for r in csv.DictReader(open('assets/lexical-pairs.csv',encoding='utf-8')) if r['section'] in ('aggregate','difference')]))"],
  {cwd:root, encoding:"utf8"}));
const lookup = new Map(expected.map(r=>[r.pair+":"+r.field,r.value]));

async function inspect(page, url, label) {
  const unexpected=[];
  page.on("request", r=>{if(r.url()!==url) unexpected.push(r.url());});
  await page.goto(url,{waitUntil:"load"});
  assert.match(await page.title(), /Scriptorium/);
  assert.match(await page.locator(".note").innerText(), /DIAGNOSTIC_ONLY.*M2: 0\/5/);
  assert.equal(await page.locator("tbody tr").count(),13);
  const cells=await page.locator("td[data-exact]").evaluateAll(ns=>ns.map(n=>[
    n.dataset.exportPair+":"+n.dataset.exportField,n.dataset.exact,n.textContent]));
  assert.equal(cells.length,29);
  assert.equal(new Set(cells.map(c=>c[0])).size,29);
  for (const [key,value,visible] of cells) {
    assert.equal(value,lookup.get(key),key);
    assert.ok(visible.includes(value),key+" visible value");
  }
  assert.equal(cells.filter(c=>c[1]==="NOT_RETAINED").length,2);
  assert.equal(await page.locator("meter").count(),6);
  for (const [index,field] of fields.entries()) {
    for (const pair of ["grin","cross"]) {
      const id="meter-"+index+"-"+pair;
      const meter=page.locator("#"+id);
      assert.equal(await meter.getAttribute("value"),lookup.get(pair+":"+field));
      assert.equal(await meter.getAttribute("min"),"0");
      assert.equal(await meter.getAttribute("max"),field.endsWith("_bits")?"1":"100");
      assert.equal(await page.locator('label[for="'+id+'"]').count(),1);
    }
  }
  assert.equal(await page.locator("script,link,img,iframe,object,embed,form").count(),0);
  assert.equal(await page.locator("a[href]").count(),2);
  const region=page.locator(".scroll");
  const dims=await region.evaluate(n=>({width:document.documentElement.scrollWidth,
    viewport:innerWidth,scroll:n.scrollWidth,client:n.clientWidth}));
  assert.ok(dims.width<=dims.viewport+2,label+": no page overflow "+JSON.stringify(dims));
  if(label==="print") {
    assert.ok(dims.scroll<=dims.client+2,"A4 table must fit: "+JSON.stringify(dims));
    await page.pdf({path:path.join(evidence,"standalone-lexical-pairs-a4.pdf"),format:"A4",
      printBackground:true,margin:{top:"10mm",bottom:"10mm",left:"10mm",right:"10mm"}});
  } else {
    await page.screenshot({path:path.join(evidence,"standalone-lexical-pairs-"+label+".png"),fullPage:true});
    await page.keyboard.press("Tab");
    assert.equal(await region.evaluate(n=>n===document.activeElement),true);
    assert.equal(await region.evaluate(n=>getComputedStyle(n).outlineStyle),"solid");
    if(label!=="desktop") {
      assert.ok(dims.scroll>dims.client,"narrow table must be scrollable");
      const before=await region.evaluate(n=>n.scrollLeft);
      assert.equal(before,0,label+": table starts at the first column");
      await page.keyboard.press("ArrowRight");
      // The established Grin no-JS browser check polls from Node: page-side
      // waitForFunction can stall when scripts are disabled, even during native scroll.
      let after=before;
      for(let poll=0;poll<30;poll++){
        after=await region.evaluate(n=>n.scrollLeft);
        if(after>before)break;
        await new Promise(resolve=>setTimeout(resolve,80));
      }
      assert.ok(after>before,label+": native ArrowRight must scroll "+JSON.stringify({before,after,...dims}));
      assert.equal(await region.evaluate(n=>n===document.activeElement),true);
      console.log(label+": native keyboard scroll "+before+" -> "+after);
      await page.screenshot({path:path.join(evidence,"standalone-lexical-pairs-"+label+"-keyboard.png")});
    }
  }
  assert.deepEqual(unexpected,[],label+": no external requests");
}

async function main() {
  const temp=fs.mkdtempSync(path.join(os.tmpdir(),"scriptorium-lexical-pairs-"));
  let browser;
  try {
    const report=path.join(temp,"pairs.html");
    execFileSync("python",["-m","scriptorium.lexical_pairs_csv","--root",".",
      "--format","html","--output",report],{cwd:root,stdio:"inherit"});
    fs.mkdirSync(evidence,{recursive:true});
    browser=await chromium.launch({headless:true});
    const url=pathToFileURL(report).href;
    for(const [label,width,height] of [["desktop",1280,900],["mobile",390,844],
      ["narrow",320,700],["print",718,1047]]) {
      const page=await browser.newPage({viewport:{width,height},deviceScaleFactor:1,
        javaScriptEnabled:false,offline:true});
      try {
        if(label==="print") await page.emulateMedia({media:"print"});
        await inspect(page,url,label);
      } finally {await page.close();}
    }
    console.log("Standalone lexical-pairs Chromium PASS: 29 exact cells, six meters, two missing values, desktop/mobile/320px/keyboard/A4, no external requests.");
  } finally {
    if(browser) await browser.close();
    fs.rmSync(temp,{recursive:true,force:true});
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
