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


/* Exercise the new private contiguous-window report in the existing offline
 * browser lane. Only synthetic inputs are used; never archive input files. */
async function inspectPrivateWindows(browser, temp) {
  const cases = [
    {name:"observed", left:"А А А Б Б Б", right:"А Б А Б А Б",
      expected:[["11","11"],["6","6"],["2","2"],["5","5"],["6","10"],
        ["1","2"],["2","2"],["1.2","2.0"],["OBSERVED","OBSERVED"]],
      meters:[["Left text","1.2"],["Right text","2.0"]],delta:"+0.8 forms per window"},
    {name:"missing", left:"", right:"А Б",
      expected:[["0","3"],["0","2"],["0","2"],["0","1"],["0","2"],
        ["Not measured","2"],["Not measured","2"],["Not measured","2.0"],
        ["INSUFFICIENT_TOKENS","OBSERVED"]],
      meters:[["Right text","2.0"]],delta:"Not measured"},
    {name:"both-missing", left:"", right:"",
      expected:[["0","0"],["0","0"],["0","0"],["0","0"],["0","0"],
        ["Not measured","Not measured"],["Not measured","Not measured"],
        ["Not measured","Not measured"],["INSUFFICIENT_TOKENS","INSUFFICIENT_TOKENS"]],
      meters:[],delta:"Not measured"}
  ];
  const baselineRows = [
    [["1.6","1.6"],["-0.4","0.4"],["-25.0","25.0"]],
    [["Not measured","2.0"],["Not measured","0.0"],["Not measured","0.0"]],
    [["Not measured","Not measured"],["Not measured","Not measured"],["Not measured","Not measured"]]
  ];
  const fixtures = [...cases, ...cases.map((fixture,i)=>({...fixture,
    name:fixture.name+"-baseline", baseline:true, expected:[...fixture.expected,...baselineRows[i]]}))];
  const dispersionRows = [
    [["8","20"],["0.4","0.0"]],
    [["0","4"],["Not measured","0.0"]],
    [["0","0"],["Not measured","Not measured"]]
  ];
  fixtures.push(...cases.map((fixture,i)=>({...fixture,
    name:fixture.name+"-dispersion", dispersion:true, expected:[...fixture.expected,...dispersionRows[i]]})));
  fixtures.push({...cases[0],name:"observed-both",baseline:true,dispersion:true,
    expected:[...cases[0].expected,...dispersionRows[0],...baselineRows[0]]});
  for (const fixture of fixtures) {
    const left=path.join(temp,"synthetic-private-left.txt");
    const right=path.join(temp,"synthetic-private-right.txt");
    fs.writeFileSync(left,fixture.left,"utf8");
    fs.writeFileSync(right,fixture.right,"utf8");
    const report=path.join(temp,"windows-"+fixture.name+".html");
    const args=["-m","scriptorium","lexical-windows",left,right,"--window-size","2"];
    if(fixture.baseline) args.push("--random-baseline");
    if(fixture.dispersion) args.push("--dispersion");
    const json=JSON.parse(execFileSync("python",[...args,"--format","json"],
      {cwd:root,encoding:"utf8"}));
    execFileSync("python",[...args,"--format","html","--output",report],
      {cwd:root,stdio:"inherit"});
    const url=pathToFileURL(report).href;
    for (const [label,width,height] of [["desktop",1280,900],["mobile",390,844],
      ["narrow",320,700],["print",718,1047]]) {
      const page=await browser.newPage({viewport:{width,height},deviceScaleFactor:1,
        javaScriptEnabled:false,offline:true});
      const unexpected=[];
      page.on("request",r=>{if(r.url()!==url)unexpected.push(r.url());});
      try {
        if(label==="print") await page.emulateMedia({media:"print"});
        await page.goto(url,{waitUntil:"load"});
        assert.match(await page.title(),/Contiguous lexical richness/);
        assert.match(await page.locator(".note").innerText(),/Corpus admission NOT_VERIFIED/);
        assert.equal(await page.locator('tbody th[scope="row"]').count(),fixture.expected.length);
        const rows=await page.locator("tbody tr").evaluateAll(ns=>ns.map(n=>
          Array.from(n.querySelectorAll("td"),c=>c.textContent)));
        assert.deepEqual(rows,fixture.expected,fixture.name+": exact visible cells");
        assert.equal(await page.locator("meter").count(),fixture.meters.length);
        for (const [side,value] of fixture.meters) {
          const meter=page.getByRole("meter",{name:side+": mean distinct forms per window",exact:true});
          assert.equal(await meter.count(),1);
          assert.equal(await meter.getAttribute("value"),value);
          assert.equal(await meter.getAttribute("min"),"0");
          assert.equal(await meter.getAttribute("max"),"2");
          assert.equal(await meter.getAttribute("aria-valuetext"),value+" of 2 forms");
        }
        const body=await page.locator("body").innerText();
        assert.ok(body.includes("Right minus left: "+fixture.delta));
        assert.ok(body.includes("Overlapping windows are dependent"));
        assert.equal(body.includes("Random-position baseline"),Boolean(fixture.baseline));
        if(fixture.baseline) {
          assert.ok(body.includes("not a significance test"));
          assert.ok(body.includes(json.random_baseline.profile));
          assert.ok(body.includes(json.random_baseline.expectation_profile));
        }
        assert.equal(body.includes("Window dispersion"),Boolean(fixture.dispersion));
        if(fixture.dispersion) {
          assert.ok(body.includes("not a standard error"));
          assert.ok(body.includes(json.dispersion_profile));
        }
        assert.ok(body.includes("Below 300,000 characters"));
        for(const side of ["left","right"])assert.ok(body.includes(json[side].normalized_sha256));
        for(const key of ["profile","normalization_profile","vocabulary_profile"])assert.ok(body.includes(json[key]));
        assert.equal(await page.locator("script,link,img,iframe,object,embed,form,a[href]").count(),0);
        const html=fs.readFileSync(report,"utf8");
        assert.ok(!html.includes("synthetic-private-left.txt")&&!html.includes("synthetic-private-right.txt"));
        assert.ok(!html.includes("А А А Б Б Б")&&!html.includes("А Б А Б А Б"));
        const dims=await page.locator("table").evaluate(n=>({
          width:document.documentElement.scrollWidth, viewport:innerWidth,
          scroll:n.scrollWidth, client:n.clientWidth,
          clipped:Array.from(n.querySelectorAll("th,td")).some(c=>c.scrollWidth>c.clientWidth+2)
        }));
        assert.ok(dims.width<=dims.viewport+2&&dims.scroll<=dims.client+2&&!dims.clipped,
          fixture.name+" "+label+": no clipping "+JSON.stringify(dims));
        const stem=path.join(evidence,"private-windows-"+fixture.name+"-"+label);
        if(label==="print") await page.pdf({path:stem+".pdf",format:"A4",printBackground:true,
          margin:{top:"10mm",bottom:"10mm",left:"10mm",right:"10mm"}});
        else await page.screenshot({path:stem+".png",fullPage:true});
        assert.deepEqual(unexpected,[],fixture.name+" "+label+": no external requests");
      } finally {await page.close();}
    }
  }
  console.log("Private lexical-windows Chromium PASS: 10 synthetic states, 18–28 exact cells each, accessible common-scale meters, desktop/mobile/320px/A4, no external requests.");
}


async function inspectPrivateFrequency(browser,temp) {
  const left=path.join(temp,"frequency-private-left.txt"),right=path.join(temp,"frequency-private-right.txt");
  fs.writeFileSync(left,"Редчайшееслово кот кот","utf8");
  fs.writeFileSync(right,"!!!","utf8");
  const args=["-m","scriptorium","lexical-frequency",left,right];
  const report=path.join(temp,"frequency.html");
  execFileSync("python",[...args,"--format","html","--output",report],{cwd:root,stdio:"inherit"});
  execFileSync("python",[...args,"--format","html","--check",report],{cwd:root,stdio:"inherit"});
  const url=pathToFileURL(report).href;
  const expected={type_share_percent:["50.000000","50.000000","0.000000","0.000000","0.000000"],
    token_share_percent:["33.333333","66.666667","0.000000","0.000000","0.000000"]};
  for(const [label,width,height] of [["desktop",1280,900],["mobile",390,844],["narrow",320,700],["print",718,1047]]) {
    const page=await browser.newPage({viewport:{width,height},deviceScaleFactor:1,javaScriptEnabled:false,offline:true});
    const unexpected=[];
    page.on("request",r=>{if(r.url()!==url)unexpected.push(r.url());});
    try {
      if(label==="print") await page.emulateMedia({media:"print"});
      await page.goto(url,{waitUntil:"load"});
      assert.match(await page.title(),/Lexical frequency bands/);
      assert.match(await page.locator(".note").innerText(),/Corpus admission NOT_VERIFIED/);
      for(const [field,values] of Object.entries(expected)) {
        const section=page.locator('[data-denominator="'+field+'"]');
        assert.equal(await section.locator("tbody tr").count(),5);
        assert.equal(await section.locator('td[data-side="right"] meter').count(),0);
        const rightCells=await section.locator('td[data-side="right"]').allTextContents();
        assert.deepEqual(rightCells,Array(5).fill("0 / Not measured"));
        const meters=section.locator('td[data-side="left"] meter');
        assert.equal(await meters.count(),5);
        for(const [i,value] of values.entries()) {
          const m=meters.nth(i);
          assert.equal(await m.getAttribute("value"),value);
          assert.equal(await m.getAttribute("min"),"0");
          assert.equal(await m.getAttribute("max"),"100");
          assert.equal(await m.getAttribute("aria-valuetext"),value+"%");
        }
      }
      assert.equal(await page.locator("script,link,img,iframe,object,embed,form,a[href]").count(),0);
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2 &&
        [...document.querySelectorAll("th,td")].every(c=>c.scrollWidth<=c.clientWidth+2)));
      const html=fs.readFileSync(report,"utf8");
      for(const forbidden of ["Редчайшееслово","кот","frequency-private-left.txt","frequency-private-right.txt"])
        assert.ok(!html.includes(forbidden));
      const stem=path.join(evidence,"private-frequency-"+label);
      if(label==="print") await page.pdf({path:stem+".pdf",format:"A4",printBackground:true});
      else await page.screenshot({path:stem+".png",fullPage:true});
      assert.deepEqual(unexpected,[]);
    } finally {await page.close();}
  }
  console.log("Private lexical-frequency Chromium PASS: 10 exact observed shares, 10 missing shares, desktop/mobile/320px/A4, no external requests.");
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
    await inspectPrivateWindows(browser,temp);
    await inspectPrivateFrequency(browser,temp);
    console.log("Standalone lexical-pairs Chromium PASS: 29 exact cells, six meters, two missing values, desktop/mobile/320px/keyboard/A4, no external requests.");
  } finally {
    if(browser) await browser.close();
    fs.rmSync(temp,{recursive:true,force:true});
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
