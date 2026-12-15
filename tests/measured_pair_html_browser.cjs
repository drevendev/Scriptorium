/* Actual standalone measured-pair HTML acceptance; no publication claim. */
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
const cli = ["-c", "from scriptorium.measured_pair import main; raise SystemExit(main())"];
const fields = ["fantlab.general.mean_word_length_chars",
  "fantlab.general.mean_sentence_length_chars", "fantlab.dialogue.share_percent"];

async function inspect(page, url, label, expected, prefix = "") {
  const unexpected = [];
  page.on("request", r => {if (r.url() !== url) unexpected.push(r.url());});
  await page.goto(url, {waitUntil:"load"});
  assert.match(await page.title(), /Scriptorium/);
  const boundary = page.locator("#scientific-boundary");
  assert.equal(await boundary.count(), 1);
  assert.match(await boundary.innerText(), /DIAGNOSTIC_ONLY.*M2: 0\/5/);
  const counts = {both:0, left:0, right:0, neither:0, deltas:0};
  for (const row of expected.rows) {
    const left = row.left_status === "MEASURED";
    const right = row.right_status === "MEASURED";
    counts[left && right ? "both" : left ? "left" : right ? "right" : "neither"]++;
    if (row.delta_right_minus_left !== null) counts.deltas++;
  }
  const availability = page.locator("#metric-availability");
  assert.equal(await availability.count(), 1);
  assert.ok(await availability.isVisible());
  assert.equal(await availability.innerText(),
    `Из ${expected.rows.length} показателей: в обоих изданиях — ${counts.both}; ` +
    `только в левом — ${counts.left}; только в правом — ${counts.right}; ` +
    `ни в одном — ${counts.neither}. Числовых разностей — ${counts.deltas}.`);
  assert.equal(await page.locator("tbody tr").count(), 29);
  const rows = await page.locator("tbody tr").evaluateAll(ns => ns.map(n => ({
    field:n.dataset.field, cells:Array.from(n.querySelectorAll("td[data-side]"), c => ({
      side:c.dataset.side, exact:c.dataset.exact, status:c.dataset.status || null,
      visible:c.textContent
    }))
  })));
  assert.equal(new Set(rows.map(r => r.field)).size, 29);
  for (const [index, row] of rows.entries()) {
    const wanted = expected.rows[index];
    assert.equal(row.field, wanted.id);
    assert.deepEqual(row.cells.map(c=>c.side), ["left","right","delta"]);
    for (const c of row.cells) {
      if (c.side === "delta") {
        assert.equal(c.exact, wanted.delta_right_minus_left ?? "—");
        assert.ok(c.visible.includes(c.exact));
        if (wanted.delta_right_minus_left !== null)
          assert.ok(c.visible.includes(wanted.delta_unit));
      } else {
        const status = wanted[c.side+"_status"];
        const value = wanted[c.side+"_value"] ?? status;
        assert.equal(c.status, status);
        assert.equal(c.exact, value);
        assert.equal(c.visible, value);
      }
    }
  }
  assert.equal(await page.locator("meter").count(), 6);
  for (const [index, field] of fields.entries()) {
    const row = expected.rows.find(r => r.id === field);
    const max = row.unit === "percent" ? 100 :
      Math.max(1, Math.ceil(Number(row.left_value)), Math.ceil(Number(row.right_value)));
    for (const side of ["left","right"]) {
      const id = "meter-"+index+"-"+side;
      const meter = page.locator("#"+id);
      assert.equal(await meter.getAttribute("value"), row[side+"_value"]);
      assert.equal(await meter.getAttribute("min"), "0");
      assert.equal(await meter.getAttribute("max"), String(max));
      const book = expected[side];
      const sideName = side === "left" ? "Левое" : "Правое";
      const edition = book.translator === null ? "оригинал" : "перевод: " + book.translator.name;
      const caption = sideName + ": " + book.display_title + " (" + edition + ")";
      const name = row.label + " — " + caption;
      const unit = {"characters/word":"симв./слово","characters/sentence":"симв./предл.","percent":"%"}[row.unit];
      assert.equal(await page.locator('label[for="'+id+'"]').innerText(), caption);
      assert.equal(await page.getByRole("meter", {name, exact:true}).count(), 1);
      assert.equal(await meter.getAttribute("aria-valuetext"), row[side+"_value"] + " " + unit);
    }
  }
  assert.equal(await page.locator("script,link,img,iframe,object,embed,form").count(), 0);
  const current = expected.schema === "scriptorium-measured-pair-v3";
  const evidenceLinks = current ? [expected.profile_correction_evidence_url,
    expected.anna_current_receipt_url] : [];
  assert.deepEqual(await page.locator("a[href]").evaluateAll(ns=>ns.map(n=>n.getAttribute("href"))),
    [...evidenceLinks, expected.left.evidence_url, expected.right.evidence_url]);
  if (current) {
    assert.match(await page.locator("#profile-relation").innerText(), /SAME_PROFILE/);
    const provenance = page.locator("#current-anna-evidence");
    assert.ok(await provenance.isVisible());
    assert.match(await provenance.innerText(), /7a6c6fd90f90be42465638017ab4872a54029463/);
    assert.equal(await provenance.locator("a").getAttribute("href"), expected.anna_current_receipt_url);
    const dash = expected.rows.find(r=>r.id==="fantlab.punctuation.dash.per_1000_words");
    assert.equal(dash.left_value,"40.59281699448318");
  } else {
    assert.equal(await page.locator("#current-anna-evidence").count(),0);
  }
  const region = page.locator(".scroll");
  const dims = await region.evaluate(n => ({width:document.documentElement.scrollWidth,
    viewport:innerWidth, scroll:n.scrollWidth, client:n.clientWidth}));
  assert.ok(dims.width <= dims.viewport+2, label+": page overflow "+JSON.stringify(dims));
  if (label === "print") {
    assert.ok(dims.scroll <= dims.client+2, "A4 table must fit "+JSON.stringify(dims));
    await page.pdf({path:path.join(evidence,"standalone-measured-pair-"+prefix+"a4.pdf"),format:"A4",
      printBackground:true,margin:{top:"10mm",bottom:"10mm",left:"10mm",right:"10mm"}});
  } else {
    await page.screenshot({path:path.join(evidence,"standalone-measured-pair-"+prefix+label+".png"),fullPage:true});
    if (current) {
      for (const selector of ["#profile-relation a", "#current-anna-evidence a"]) {
        await page.keyboard.press("Tab");
        const link = page.locator(selector);
        assert.equal(await link.evaluate(n=>n===document.activeElement),true);
        assert.equal(await link.evaluate(n=>getComputedStyle(n).outlineStyle),"solid");
      }
    }
    await page.keyboard.press("Tab");
    assert.equal(await region.evaluate(n=>n===document.activeElement),true);
    assert.equal(await region.evaluate(n=>getComputedStyle(n).outlineStyle),"solid");
    if (label !== "desktop") {
      assert.ok(dims.scroll > dims.client,"narrow table must scroll");
      const before = await region.evaluate(n=>n.scrollLeft);
      assert.equal(before,0);
      await page.keyboard.press("ArrowRight");
      let after = before;
      for(let poll=0;poll<30;poll++){
        after=await region.evaluate(n=>n.scrollLeft);
        if(after>before)break;
        await new Promise(resolve=>setTimeout(resolve,80));
      }
      assert.ok(after>before,label+": native ArrowRight must scroll");
      assert.equal(await region.evaluate(n=>n===document.activeElement),true);
      await page.screenshot({path:path.join(evidence,"standalone-measured-pair-"+prefix+label+"-keyboard.png")});
    }
  }
  assert.deepEqual(unexpected,[],label+": no external requests");
}

async function main() {
  const temp=fs.mkdtempSync(path.join(os.tmpdir(),"scriptorium-measured-pair-"));
  let browser;
  try {
    const receipt=path.join(root,"benchmarks","fantlab","work270306-current-profile-diagnostic.json");
    fs.mkdirSync(evidence,{recursive:true});
    browser=await chromium.launch({headless:true});
    for (const [prefix,keys] of [
      ["",["anna","beketova"]],
      ["current-",["anna","beketova","--current-anna-receipt",receipt]],
      ["current-expanded-",["anna","beketova","--expanded-beketova","--current-anna-receipt",receipt]]
    ]) {
      const report=path.join(temp,prefix+"pair.html");
      const expected=JSON.parse(execFileSync("python",[...cli,...keys,"--format","json"],
        {cwd:root,encoding:"utf8"}));
      execFileSync("python",[...cli,...keys,"--format","html","--output",report],
        {cwd:root,stdio:"inherit"});
      for (const [label,width,height] of [["desktop",1280,900],["mobile",390,844],
        ["narrow",320,700],["print",718,1047]]) {
        const page=await browser.newPage({viewport:{width,height},deviceScaleFactor:1,
          javaScriptEnabled:false,offline:true});
        try {
          if(label==="print") await page.emulateMedia({media:"print"});
          await inspect(page,pathToFileURL(report).href,label,expected,prefix);
        } finally {await page.close();}
      }
    }
    console.log("Standalone measured-pair Chromium PASS: historical and both current snapshots, 87 exact cells, numeric availability, six meters, native keyboard, desktop/mobile/320px/A4, no external requests.");
  } finally {
    if(browser) await browser.close();
    fs.rmSync(temp,{recursive:true,force:true});
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
