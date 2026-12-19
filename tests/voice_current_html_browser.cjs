/* Actual v4 author HTML acceptance on byte-identical staged branch-root projection; not live. */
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
const cli = ["-m", "scriptorium.voice_profile", "--current-anna-receipt",
  path.join(root, "benchmarks", "fantlab", "work270306-current-profile-diagnostic.json")];

function exactNumber(actual, expected) {
  assert.match(actual, /^\d+\.\d{6}$/);
  assert.ok(Math.abs(Number(actual) - expected) <= 0.0000005 + 1e-12,
    "incorrect displayed observation: " + actual + " vs " + expected);
}

async function inspect(page, url, expected, label) {
  const unexpected = [];
  page.on("request", r => { if (r.url() !== url) unexpected.push(r.url()); });
  await page.goto(url, {waitUntil:"load"});
  assert.match(await page.title(), /Scriptorium.*v4/);
  const notice = await page.locator(".notice").innerText();
  for (const fragment of ["Не авторский отпечаток", "NOT_RUN", "M2: 0/5", "M3: открыт", "не доверительный интервал"])
    assert.ok(notice.includes(fragment));
  assert.equal(await page.locator("script,link,img,iframe,object,embed,form,[href],[src]").count(), 0);
  assert.equal(await page.locator("table").count(), 4);
  const rows = table => table.locator("tbody tr").evaluateAll(rs =>
    rs.map(r => Array.from(r.children, c => c.textContent)));
  const comparison = page.locator("section[aria-labelledby=compare] table");
  assert.deepEqual(await comparison.locator("thead th[scope=col]").allTextContents(),
    ["Метрика","Единица",...expected.authors.map(a=>a.display_name)]);
  const shared = await rows(comparison);
  assert.equal(shared.length, 8);
  for (const [i,row] of shared.entries()) {
    assert.deepEqual(row.slice(0,2), [expected.authors[0].metrics[i].label,expected.authors[0].metrics[i].unit]);
    assert.equal(row.length,5);
    expected.authors.forEach((a,j)=>exactNumber(row[j+2],a.metrics[i].weighted_mean));
  }
  for (const author of expected.authors) {
    const section = page.locator('section[aria-labelledby="'+author.author_id+'"]');
    assert.equal(await section.locator("h2").textContent(),author.display_name);
    assert.deepEqual(await section.locator("li strong").allTextContents(),author.works.map(w=>w.title));
    assert.deepEqual(await section.locator("thead th[scope=col]").allTextContents(),
      ["Метрика","Единица","Книга 1","Книга 2","Среднее","Разброс"]);
    const data = await rows(section.locator("table"));
    assert.equal(data.length,8);
    for (const [i,row] of data.entries()) {
      const m = author.metrics[i];
      assert.deepEqual(row.slice(0,2),[m.label,m.unit]);
      assert.equal(row.length,6);
      [...m.per_work.map(o=>o.value),m.weighted_mean,m.weighted_population_stddev]
        .forEach((value,j)=>exactNumber(row[j+2],value));
    }
  }
  assert.equal(await page.locator("tbody th[scope=row]").count(),32);
  assert.equal(await page.locator("caption").count(),4);
  const allText = await page.locator("main").textContent();
  for (const field of ["source_snapshot_git_blob_sha1","current_snapshot_git_blob_sha1",
    "anna_current_receipt_git_blob_sha1","anna_current_receipt_url"])
    assert.ok(allText.includes(expected[field]), "missing provenance: "+field);
  const focusables = page.locator(".table-wrap,details summary");
  assert.equal(await focusables.count(),10);
  assert.equal(await page.locator("details[open]").count(),0);
  if (label !== "print")
    await page.screenshot({path:path.join(evidence,"voice-v4-"+label+".png"),fullPage:true});
  for (let i=0;i<10;i++) {
    await page.keyboard.press("Tab");
    const target = focusables.nth(i);
    assert.equal(await target.evaluate(n=>n===document.activeElement),true,label+": focus "+i);
    assert.equal(await target.evaluate(n=>getComputedStyle(n).outlineStyle),"solid");
    if (await target.evaluate(n=>n.tagName==="SUMMARY")) {
      await page.keyboard.press("Enter");
      assert.equal(await target.evaluate(n=>n.parentElement.open),true);
    } else if (label!=="print") {
      const size=await target.evaluate(n=>({client:n.clientWidth,scroll:n.scrollWidth,left:n.scrollLeft}));
      if(size.scroll>size.client+2) {
        assert.equal(size.left,0,label+": table "+i+" starts at the first column");
        await page.keyboard.press("ArrowRight");
        // Match the established no-JS lexical-pairs check: poll native scroll
        // from Node rather than waiting on a page-side script scheduler.
        let after=size.left;
        for(let poll=0;poll<30;poll++){
          after=await target.evaluate(n=>n.scrollLeft);
          if(after>size.left)break;
          await new Promise(resolve=>setTimeout(resolve,80));
        }
        assert.ok(after>size.left,label+": table "+i+" native ArrowRight must scroll "+JSON.stringify({...size,after}));
        assert.equal(await target.evaluate(n=>n===document.activeElement),true);
        console.log(label+": table "+i+" native keyboard scroll "+size.left+" -> "+after);
        // Keep the full-page evidence at the original left edge.
        await target.evaluate(n=>{n.scrollLeft=0;});
      }
    }
  }
  assert.equal(await page.locator("details[open]").count(),6);
  for (const author of expected.authors) {
    const details=page.locator('section[aria-labelledby="'+author.author_id+'"] details');
    for (const [i,work] of author.works.entries()) {
      const item=details.nth(i);
      assert.ok(await item.locator("code").isVisible());
      const text=await item.innerText();
      for (const fragment of [work.edition_id,work.source_sha256,work.evidence_url])
        assert.ok(text.includes(fragment),"missing visible work provenance");
    }
  }
  const dims=await page.evaluate(()=>({
    viewport:innerWidth,width:document.documentElement.scrollWidth,
    regions:Array.from(document.querySelectorAll(".table-wrap"),n=>({
      client:n.clientWidth,scroll:n.scrollWidth,overflow:getComputedStyle(n).overflowX
    }))
  }));
  assert.ok(dims.width<=dims.viewport+2,label+": page overflow "+JSON.stringify(dims));
  if(label==="print") {
    assert.ok(dims.regions.every(n=>n.scroll<=n.client+2),"A4 table overflow "+JSON.stringify(dims));
    await page.pdf({path:path.join(evidence,"voice-v4-a4.pdf"),format:"A4",
      printBackground:true,margin:{top:"10mm",bottom:"10mm",left:"10mm",right:"10mm"}});
  } else {
    assert.ok(dims.regions.every(n=>n.scroll<=n.client+2||["auto","scroll"].includes(n.overflow)));
    await page.screenshot({path:path.join(evidence,"voice-v4-"+label+"-expanded.png"),fullPage:true});
  }
  assert.deepEqual(unexpected,[],label+": no external requests");
}

async function main() {
  const temp=fs.mkdtempSync(path.join(os.tmpdir(),"scriptorium-voice-v4-"));
  let browser;
  try {
    fs.mkdirSync(evidence,{recursive:true});
    const expected=JSON.parse(execFileSync("python",[...cli,"--format","json"],{cwd:root,encoding:"utf8"}));
    assert.equal(expected.schema_version,"scriptorium-author-rhythm-preview-v4");
    assert.deepEqual(expected.authors.map(a=>a.author_id),["grin","tolstoy","dostoevsky"]);
    assert.equal(expected.anna_current_receipt_git_blob_sha1,"7a6c6fd90f90be42465638017ab4872a54029463");
    const report=path.join(temp,"voice-v4.html");
    execFileSync("python",[...cli,"--format","html","--output",report],{cwd:root});
    const published=path.join(root,"build","branch-root-preview","voice","current.html");
    assert.deepEqual(fs.readFileSync(published),fs.readFileSync(report),"published report must equal offline renderer bytes");
    browser=await chromium.launch({headless:true});
    for (const [label,width,height] of [["desktop",1280,900],["mobile",390,844],
      ["narrow",320,700],["print",718,1047]]) {
      const page=await browser.newPage({viewport:{width,height},deviceScaleFactor:1,
        javaScriptEnabled:false,offline:true,reducedMotion:"reduce"});
      try {
        if(label==="print")await page.emulateMedia({media:"print"});
        await inspect(page,pathToFileURL(published).href,expected,label);
      } finally {await page.close();}
    }
    console.log("Standalone current author Chromium PASS: 32 rows, 48 observations, 24 means and dispersion values, 24 shared means, six provenance panels, native keyboard, desktop/mobile/320px/A4, offline.");
  } finally {
    if(browser)await browser.close();
    fs.rmSync(temp,{recursive:true,force:true});
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
